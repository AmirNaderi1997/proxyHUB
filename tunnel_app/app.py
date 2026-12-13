"""Authenticated local-first web API; SSH credentials live only in RAM."""
import asyncio
from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import fcntl
import hashlib
import hmac
import io
import json
import os
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
import qrcode
import qrcode.image.svg

from .deployment import Deployer, STAGES
from .security import DeploymentError, Pair, inspect_key, resolve_server

HERE = Path(__file__).parent


def now():
    return datetime.now(timezone.utc).isoformat()


class State:
    def __init__(self, directory, password=None):
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.directory.chmod(0o700)
        self.process_lock = (self.directory / 'process.lock').open('a')
        try:
            fcntl.flock(self.process_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('Relaydesk requires exactly one worker per data directory.') from None
        key_path = self.directory / 'encryption.key'
        if not key_path.exists():
            key_path.write_bytes(Fernet.generate_key())
        key_path.chmod(0o600)
        self.cipher = Fernet(key_path.read_bytes())
        access = self.directory / 'operator-access.txt'
        if not password:
            if access.exists():
                password = access.read_text().strip()
            else:
                password = secrets.token_urlsafe(24)
                access.write_text(password + '\n')
        if len(password) < 16:
            raise RuntimeError('RELAYDESK_PASSWORD must contain at least 16 characters.')
        if access.exists():
            access.chmod(0o600)
        self.salt = os.urandom(16)
        self.password_hash = hashlib.scrypt(password.encode(), salt=self.salt, n=16384, r=8, p=1)
        self.lock = threading.RLock()
        self.jobs, self.pending, self.sessions = {}, {}, {}
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='relaydesk')
        self.login_attempts = []
        for path in self.directory.glob('job-*.enc'):
            job = json.loads(self.cipher.decrypt(path.read_bytes()))
            if job['status'] in ('running', 'queued'):
                job['status'] = 'interrupted'
                job['error'] = 'The app restarted during deployment. Inspect both VPSs before starting again; credentials were discarded.'
            self.jobs[job['id']] = job

    def save(self, job):
        target = self.directory / ('job-' + job['id'] + '.enc')
        temporary = target.with_suffix('.tmp')
        fd = os.open(temporary, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(self.cipher.encrypt(json.dumps(job).encode()))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)

    def prune(self):
        with self.lock:
            t = time.monotonic()
            for key in list(self.pending):
                if self.pending[key]['expires'] < t:
                    del self.pending[key]
            self.sessions = {key: value for key, value in self.sessions.items() if value['expires'] > t}

    def active(self):
        return any(j['status'] in ('queued', 'running') for j in self.jobs.values())

    def worker(self, job_id, pair, pins):
        job = self.jobs[job_id]

        def emit(stage, message):
            with self.lock:
                job.update(stage=stage, status='running', updated_at=now())
                job['events'].append({'at': now(), 'message': message})
                self.save(job)

        try:
            result = Deployer(pair, pins, emit, lambda: job.get('cancel_requested', False)).deploy(job_id)
            with self.lock:
                job.update(status='complete', stage=len(STAGES), result=result)
        except DeploymentError as error:
            with self.lock:
                job.update(status='cancelled' if job.get('cancel_requested') else 'failed', error=str(error))
        except Exception:
            with self.lock:
                job.update(status='failed', error='Deployment stopped unexpectedly. Inspect the VPS installation logs. Completed changes were retained.')
        finally:
            # Remove our references to credentials; never serialize them. Python
            # does not promise secure erasure of immutable strings from RAM.
            pair = pins = None
            with self.lock:
                job['updated_at'] = now()
                self.save(job)

    def close(self):
        self.executor.shutdown(wait=True)
        self.pending.clear()
        self.sessions.clear()
        self.process_lock.close()


def create_app(directory=None, password=None, origins=None):
    state = State(directory or os.getenv('RELAYDESK_DATA', str(HERE.parent / '.private/relaydesk')),
                  password or os.getenv('RELAYDESK_PASSWORD'))
    allowed = origins or set(os.getenv('RELAYDESK_ORIGIN', 'http://127.0.0.1:8787,http://localhost:8787').split(','))
    allowed = {origin.rstrip('/') for origin in allowed}
    if any(urlsplit(origin).scheme != 'https' and urlsplit(origin).hostname not in ('127.0.0.1', 'localhost') for origin in allowed):
        raise RuntimeError('A public RELAYDESK_ORIGIN must use HTTPS.')
    secure_cookie = all(origin.startswith('https://') for origin in allowed)

    @asynccontextmanager
    async def lifespan(app):
        async def housekeeping():
            while True:
                await asyncio.sleep(30)
                state.prune()
        task = asyncio.create_task(housekeeping())
        yield
        task.cancel()
        state.close()

    app = FastAPI(title='Relaydesk', docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.manager = state

    @app.middleware('http')
    async def protection(request, call_next):
        request_origin = request.headers.get('origin')
        # Host check also blocks browser DNS rebinding to the loopback service.
        host = request.headers.get('host', '')
        if host not in {urlsplit(origin).netloc for origin in allowed}:
            return JSONResponse({'detail': 'Host is not allowed.'}, status_code=403)
        if request.method not in ('GET', 'HEAD'):
            if request_origin not in allowed:
                return JSONResponse({'detail': 'Use the app from its configured origin.'}, status_code=403)
            length = request.headers.get('content-length', '')
            if not length.isdecimal() or int(length) > 160000:
                return JSONResponse({'detail': 'Request exceeds the allowed size.'}, status_code=413)
        response = await call_next(request)
        response.headers.update({'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
                                 'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'DENY',
                                 'Content-Security-Policy': "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
        if secure_cookie:
            response.headers['Strict-Transport-Security'] = 'max-age=604800'
        return response

    def session(request, mutation=False):
        state.prune()
        token = request.cookies.get('relaydesk_session', '')
        value = state.sessions.get(token)
        if not value:
            raise HTTPException(401, 'Sign in to continue.')
        if mutation and not hmac.compare_digest(request.headers.get('x-csrf-token', ''), value['csrf']):
            raise HTTPException(403, 'Your session changed. Refresh the page and try again.')
        return token, value

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, error):
        return JSONResponse({'detail': 'Invalid request. Check the submitted fields.'}, status_code=422)

    @app.get('/api/session')
    def get_session(request: Request):
        try:
            _, value = session(request)
            return {'authenticated': True, 'csrf': value['csrf']}
        except HTTPException:
            return {'authenticated': False}

    @app.post('/api/login')
    async def login(request: Request):
        with state.lock:
            state.login_attempts = [at for at in state.login_attempts if at > time.monotonic() - 300]
            if len(state.login_attempts) >= 5:
                raise HTTPException(429, 'Too many sign-in attempts. Try again in five minutes.')
            state.login_attempts.append(time.monotonic())
        try:
            payload = await request.json()
            if not isinstance(payload, dict):
                raise ValueError()
            supplied = payload.get('password', '')
            if not isinstance(supplied, str) or len(supplied) > 256:
                raise ValueError()
        except (ValueError, AttributeError):
            raise HTTPException(400, 'Enter the operator password.') from None
        candidate = await asyncio.to_thread(hashlib.scrypt, supplied.encode(), salt=state.salt, n=16384, r=8, p=1)
        if not hmac.compare_digest(candidate, state.password_hash):
            raise HTTPException(401, 'The operator password is incorrect.')
        token = secrets.token_urlsafe(32)
        value = {'csrf': secrets.token_urlsafe(32), 'expires': time.monotonic() + 8 * 3600}
        with state.lock:
            state.login_attempts.clear()
            state.sessions.pop(request.cookies.get('relaydesk_session', ''), None)
            if len(state.sessions) >= 32:
                state.sessions.pop(next(iter(state.sessions)))
            state.sessions[token] = value
        response = JSONResponse({'authenticated': True, 'csrf': value['csrf']})
        response.set_cookie('relaydesk_session', token, httponly=True, secure=secure_cookie,
                            samesite='strict', max_age=8 * 3600)
        return response

    @app.post('/api/logout')
    def logout(request: Request):
        token, _ = session(request, True)
        state.sessions.pop(token, None)
        # Staged SSH secrets belong to this session and expire immediately.
        with state.lock:
            state.pending = {key: p for key, p in state.pending.items() if p['owner'] != token}
        response = JSONResponse({'ok': True})
        response.delete_cookie('relaydesk_session')
        return response

    @app.post('/api/preflight')
    async def preflight(request: Request):
        token, _ = session(request, True)
        try:
            pair = Pair.model_validate(await request.json())
        except (ValidationError, ValueError):
            raise HTTPException(422, 'Check the VPS addresses, domains, SSH ports, and selected credentials.') from None
        if secure_cookie and pair.deployment_mode != 'alongside':
            raise HTTPException(422, 'Use an isolated deployment on the hosted Hub.')
        binary = {'rakhsh': 'rakhsh', 'ctunnel': 'ctunnel-engine'}.get(pair.method)
        if binary and not (HERE / 'assets' / binary).is_file():
            raise HTTPException(422, 'This transport is unavailable. Ask the operator to install its binary.')
        with state.lock:
            if state.active() or len(state.pending) >= 3:
                raise HTTPException(409, 'A deployment or connection review is already active. Finish or discard it first.')
            # Reserve before network I/O; no parallel scan flood or unbounded keys.
            pending_id = secrets.token_urlsafe(24)
            state.pending[pending_id] = {'owner': token, 'expires': time.monotonic() + 900, 'pair': pair, 'pins': None}
        try:
            pins = {}
            for role in ('iran', 'foreign'):
                server = getattr(pair, role)
                ip = await asyncio.to_thread(resolve_server, server)
                if any(pin['ip'] == ip for pin in pins.values()):
                    raise DeploymentError('Iran and foreign VPSs must be different servers.')
                pins[role] = await asyncio.to_thread(inspect_key, ip, server.port)
            with state.lock:
                if pending_id not in state.pending:
                    raise DeploymentError('The connection review expired. Enter the credentials again.')
                state.pending[pending_id]['pins'] = pins
            return {'review_id': pending_id, 'expires_in': 900, 'servers': {
                role: {'address': pin['ip'], 'domain': getattr(pair, role).domain,
                       'port': pin['port'], 'fingerprint': pin['fingerprint'], 'algorithm': pin['algorithm']}
                for role, pin in pins.items()}}
        except Exception as error:
            with state.lock:
                state.pending.pop(pending_id, None)
            raise HTTPException(400, str(error) if isinstance(error, DeploymentError)
                                else 'Connection review failed. Check your network and server details.') from None

    @app.delete('/api/reviews/{review_id}')
    def discard(review_id: str, request: Request):
        token, _ = session(request, True)
        with state.lock:
            review = state.pending.get(review_id)
            if review and review['owner'] == token:
                del state.pending[review_id]
        return {'ok': True}

    @app.post('/api/reviews/{review_id}/deploy')
    def deploy(review_id: str, request: Request):
        token, _ = session(request, True)
        with state.lock:
            review = state.pending.get(review_id)
            if not review or review['owner'] != token or not review['pins']:
                raise HTTPException(410, 'The connection review expired. Enter the credentials again.')
            if state.active():
                raise HTTPException(409, 'Wait for the current deployment to finish.')
            job_id = secrets.token_hex(12)
            job = {'id': job_id, 'status': 'queued', 'stage': 0, 'events': [], 'created_at': now(),
                   'updated_at': now(), 'method':review['pair'].method, 'deployment_mode': review['pair'].deployment_mode,
                   'domains': {role: getattr(review['pair'], role).domain for role in ('iran', 'foreign')}}
            state.jobs[job_id] = job
            state.save(job)
            del state.pending[review_id]
            state.executor.submit(state.worker, job_id, review['pair'], review['pins'])
        return {'job_id': job_id}

    @app.get('/api/jobs')
    def list_jobs(request: Request):
        session(request)
        with state.lock:
            return {'jobs': [{k: j.get(k) for k in ('id', 'status', 'created_at', 'domains','method')}
                             for j in sorted(state.jobs.values(), key=lambda j: j['created_at'], reverse=True)]}

    def get_job(job_id):
        job = state.jobs.get(job_id)
        if not job:
            raise HTTPException(404, 'Deployment not found.')
        return job

    @app.get('/api/jobs/{job_id}')
    def job_status(job_id: str, request: Request):
        session(request)
        with state.lock:
            return json.loads(json.dumps(get_job(job_id)))

    @app.post('/api/jobs/{job_id}/cancel')
    def cancel(job_id: str, request: Request):
        session(request, True)
        with state.lock:
            job = get_job(job_id)
            if job['status'] in ('running', 'queued'):
                job['cancel_requested'] = True
                state.save(job)
        return {'ok': True}

    @app.get('/api/jobs/{job_id}/qr/{name}')
    def qr(job_id: str, name: str, request: Request):
        session(request)
        job = get_job(job_id)
        bundle = next((b for b in job.get('result', {}).get('subscriptions', []) if b['name'] == name), None)
        if not bundle:
            raise HTTPException(404, 'Subscription not found.')
        image = qrcode.make(bundle['url'], image_factory=qrcode.image.svg.SvgPathImage, border=4)
        buffer = io.BytesIO()
        image.save(buffer)
        return Response(buffer.getvalue(), media_type='image/svg+xml')

    @app.get('/api/jobs/{job_id}/download')
    def download(job_id: str, request: Request):
        session(request)
        job = get_job(job_id)
        result = job.get('result')
        if not result:
            raise HTTPException(409, 'This deployment has no completed access details yet.')
        if 'profile' in result:
            profile = result['profile']
            return Response(profile['content'], media_type='application/octet-stream',
                            headers={'Content-Disposition': 'attachment; filename="'+profile['filename']+'"'})
        lines = ['Relaydesk access details', 'Keep this file private.', '']
        for bundle in result['subscriptions']:
            lines.extend([bundle['label'] + ' — 5 profiles', bundle['url'], ''])
        for panel in result['panels']:
            lines.extend([panel['role'].title() + ' Sanaei panel', panel['url'],
                          'Username: ' + panel['username'], 'Password: ' + panel['password'], ''])
        lines.extend(['Rotation: every 72 hours; previous profiles overlap for 2 hours.',
                      'Enable hourly subscription refresh in your client. Subscription URLs stay unchanged.'])
        if result.get('deployment_mode') == 'alongside':
            lines.extend(['', 'Deployment: isolated instance alongside existing tunnels.',
                          'Instance files on both VPSs: ' + result['instance_root'],
                          'Existing panel credentials and tunnel configurations were not replaced.'])
        return Response('\n'.join(lines), media_type='text/plain',
                        headers={'Content-Disposition': 'attachment; filename="relaydesk-access.txt"'})

    @app.get('/')
    def index():
        return FileResponse(HERE / 'static/index.html')

    app.mount('/static', StaticFiles(directory=HERE / 'static'), name='static')
    return app
