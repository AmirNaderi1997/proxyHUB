"""Isolated coexistence contracts. No external SSH or production mutation."""
import importlib.util
import json
import builtins
import hashlib
import sqlite3
from pathlib import Path
import subprocess
import sys
import time

import pytest
from fastapi.testclient import TestClient

from tunnel_app.app import create_app
from tunnel_app import coexist, coexist_remote as agent, deployment, remote
from tunnel_app.coexist import CoexistDeployer, allocate_ports, instance_configuration, isolated_rotation
from tunnel_app.security import DeploymentError, Pair
from rotate_vless import make_links

JOB = 'a' * 24
ROOT = '/opt/relaydesk-instances/' + JOB


def pair():
    return Pair(deployment_mode='alongside',
                iran={'address':'8.8.8.8','domain':'ir.example.com','auth':'password','password':'test-iran'},
                foreign={'address':'1.1.1.1','domain':'exit.example.com','auth':'password','password':'test-foreign'})


def pins():
    return {role: {'ip': ip, 'port': 22, 'algorithm': 'ssh-ed25519', 'key': 'test', 'fingerprint': 'SHA256:test'}
            for role, ip in [('iran','8.8.8.8'),('foreign','1.1.1.1')]}


def reports():
    return {role: {'eligible':True,'reasons':[], 'used_ports':[443,8443,9443,2053,2096,24443,11111,62789,20000,20004],
                   'certificate':{'method':'reuse','cert':'/existing/fullchain.pem','key':'/existing/privkey.pem'},
                   'protected':{'files':{'/existing/config.json':'unchanged'},'services':{'x-ui.service':'MainPID=1'}}}
            for role in ('iran','foreign')}


def test_allocator_skips_live_and_reserved_ports_and_exhaustion():
    selected = allocate_ports([20000,20004,20006,443,2053,62789])
    assert len(set(selected.values())) == 9
    assert not set(selected.values()).intersection({20000,20004,20006,443,2053,62789})
    assert all(20000 <= port < 30000 for port in selected.values())
    with pytest.raises(DeploymentError, match='Not enough'):
        allocate_ports(range(20000,30000))


def test_isolated_configuration_uses_only_allocated_ports_and_unique_paths():
    configs = instance_configuration(pair(), pins(), reports(), JOB)
    tokens = {'iran':{'token':'new-iran'},'foreign':{'token':'new-foreign','inbound_id':5}}
    rotation = isolated_rotation(configs, tokens)
    assert configs['iran']['root'] == ROOT
    assert rotation['germany']['base'].startswith('https://exit.example.com:20001/')
    assert rotation['xray_binary'] == ROOT + '/x-ui/bin/xray-linux-amd64'
    assert rotation['runtime_dir'] == ROOT + '/probe'
    assert rotation['interval_seconds'] == 259200 and rotation['grace_seconds'] == 7200
    for bundle in rotation['bundles']:
        assert ':20002/' in bundle['url']
        assert bundle['port'] in configs['iran']['ports']['iran'].values()
    links = make_links(rotation, configs['iran']['clients'])
    assert all(len(group)==5 for group in links.values())
    assert all('@ir.example.com:' in link for group in links.values() for link in group)
    with pytest.raises(DeploymentError,match='identifier'):
        instance_configuration(pair(),pins(),reports(),'../../x-ui')


class OccupiedSSH:
    all = []
    fail = None
    blocked = False

    def __init__(self, server, pin):
        self.role = 'iran' if pin['ip']=='8.8.8.8' else 'foreign'
        self.commands, self.files, self.closed = [], {}, False
        self.all.append(self)

    def run(self, command, data=None, timeout=None):
        self.commands.append(command)
        if command.startswith('python3 - inspect'):
            report=reports()[self.role]
            if self.blocked and self.role=='foreign':
                report.update(eligible=False,reasons=['Certificate preparation would interrupt an existing listener.'])
            return json.dumps(report)
        if '/coexist_remote.py ' not in command:
            assert '/etc/x-ui' not in command and 'ufw' not in command
            return ''
        parts=command.split();stage=parts[-2]
        if self.fail == stage and self.role=='foreign':
            raise DeploymentError('simulated failure')
        root=parts[-1]
        if stage=='activate':return json.dumps({'token':'new-'+self.role,'inbound_id':5 if self.role=='foreign' else None})
        if stage=='set_rotation':
            c=json.loads(self.files[root+'/deployment.json'])
            c['rotation']=json.loads(self.files[root+'/rotation-input.json'])
            self.files[root+'/deployment.json']=json.dumps(c)
        if stage=='subscriptions':
            c=json.loads(self.files[root+'/deployment.json'])
            return json.dumps([dict(bundle,count=5) for bundle in c['rotation']['bundles']])
        if stage=='rotation':return json.dumps({'next_rotation_utc':'2026-12-06T12:00:00+00:00','generation':0})
        if stage=='verify':return json.dumps({'existing_services_preserved':True})
        return 'null'

    def put(self,path,value,mode=0o600):
        assert path.startswith('/opt/relaydesk-instances/')
        self.files[path]=value

    def close(self):self.closed=True


@pytest.fixture(autouse=True)
def setup_ssh(monkeypatch):
    OccupiedSSH.all=[];OccupiedSSH.fail=None;OccupiedSSH.blocked=False
    monkeypatch.setattr(coexist,'resolve_server',lambda server:server.address)


def test_occupied_hosts_receive_new_instances_without_legacy_commands():
    events=[]
    result=CoexistDeployer(pair(),pins(),lambda stage,text:events.append((stage,text)),ssh_factory=OccupiedSSH).deploy(JOB)
    assert result['deployment_mode']=='alongside'
    assert result['checks']['existing_services_preserved'] is True
    assert len(result['subscriptions'])==2
    assert all(bundle['count']==5 for bundle in result['subscriptions'])
    assert len(OccupiedSSH.all)==2 and all(ssh.closed for ssh in OccupiedSSH.all)
    for ssh in OccupiedSSH.all:
        assert all(path.startswith(ROOT+'/') for path in ssh.files)
        assert not any('restart x-ui' in cmd or 'ufw' in cmd or '/etc/relaydesk' in cmd for cmd in ssh.commands)
    assert any('unused ports' in message for _,message in events)


def test_certificate_block_precedes_all_mutations():
    OccupiedSSH.blocked=True
    with pytest.raises(DeploymentError,match='Certificate'):
        CoexistDeployer(pair(),pins(),lambda *_:None,ssh_factory=OccupiedSSH).deploy(JOB)
    assert len(OccupiedSSH.all)==2
    assert all(len(ssh.commands)==1 and not ssh.files and ssh.closed for ssh in OccupiedSSH.all)


def test_failure_rolls_back_only_the_two_new_instance_roots():
    OccupiedSSH.fail='native'
    with pytest.raises(DeploymentError,match='native failed'):
        CoexistDeployer(pair(),pins(),lambda *_:None,ssh_factory=OccupiedSSH).deploy(JOB)
    for ssh in OccupiedSSH.all:
        assert any(cmd.endswith('rollback '+ROOT) for cmd in ssh.commands)
        assert not any('stop x-ui' in cmd or '/etc/x-ui' in cmd for cmd in ssh.commands)
        assert ssh.closed


def bare_instance(role='iran'):
    obj=object.__new__(agent.Instance)
    obj.c=instance_configuration(pair(),pins(),reports(),JOB)[role]
    obj.root=Path(ROOT);obj.id=JOB;obj.role=role;obj.p=obj.c['ports'][role]
    obj.prefix='relaydesk-'+JOB;obj.chain='RD'+JOB[:16];obj.user='rd-'+JOB[:16]
    obj.calls=[]
    obj.run=lambda *args,**kwargs:obj.calls.append(args) or subprocess.CompletedProcess(args,1 if '-S' in args else 0)
    obj.write=lambda *_args,**_kwargs:None
    return obj


@pytest.mark.parametrize('role',['iran','foreign'])
def test_firewall_only_matches_new_ports_and_cleanup_only_its_chain(role):
    obj=bare_instance(role);obj.firewall_apply()
    insert=next(call for call in obj.calls if '-I' in call)
    selected=set(map(int,insert[insert.index('--dports')+1].split(',')))
    expected=set(obj.public_ports())
    if role=='iran':expected.update([obj.p['carrier'],obj.p['backpack_carrier']])
    assert selected==expected
    assert not selected.intersection({443,8443,9443,2053,2096,11111,62789,24443})
    assert not any('-P' in call or 'ufw' in call for call in obj.calls)
    if role=='iran':assert any('-s' in call and '1.1.1.1' in call for call in obj.calls)
    obj.calls.clear();obj.firewall_remove()
    assert all(call[-1]==obj.chain for call in obj.calls)
    assert not any(call[-1]=='INPUT' for call in obj.calls)


def test_no_stopping_old_service_during_rollback(monkeypatch):
    obj=bare_instance();obj.assert_preserved=lambda:None
    obj.rollback()
    for call in obj.calls:
        if call[0]=='systemctl':assert call[-1].startswith('relaydesk-'+JOB+'-')
    assert not any(call[-1] in ('x-ui','x-ui.service','backpack-second','vless-rotation.timer') for call in obj.calls)


def test_restored_firewall_is_checked_without_flushing_or_reinserting():
    obj=bare_instance()
    obj.run=lambda *args,**kwargs:obj.calls.append(args) or subprocess.CompletedProcess(args,0)
    obj.firewall_apply()
    assert any('-C' in args for args in obj.calls)
    assert not any(any(flag in args for flag in ['-N','-I','-A','-F','-X']) for args in obj.calls)


def test_protected_snapshot_change_aborts(monkeypatch):
    obj=bare_instance()
    monkeypatch.setattr(agent,'snapshot',lambda before:{'files':{},'services':{}})
    with pytest.raises(RuntimeError,match='Existing tunnel'):
        obj.assert_preserved()


@pytest.mark.parametrize('role',['iran','foreign'])
def test_native_payload_has_dynamic_api_metrics_and_carrier_ports(monkeypatch,role):
    obj=bare_instance(role)
    monkeypatch.setattr(sys,'path',[str(Path('tunnel_app').resolve())]+sys.path)
    obj.base_template=lambda: json.loads(Path('tunnel_app/templates/xray.json').read_text())
    original_template=obj.base_template
    def template():
        value=original_template();value['inbounds'][0]['port']=obj.p['api'];value['metrics']['listen']='127.0.0.1:'+str(obj.p['metrics']);return value
    obj.base_template=template
    captured=[]
    def api(path,data=None,form=False):
        captured.append((path,data))
        if path=='inbounds/list':return []
        if path=='inbounds/add':return {'id':7}
    obj.api=api
    monkeypatch.setattr(agent.time,'sleep',lambda *_:None)
    obj.native()
    template=json.loads(next(data for path,data in captured if path=='xray/update')['xraySetting'])
    assert template['inbounds'][0]['port']==obj.p['api']
    assert template['metrics']['listen']=='127.0.0.1:'+str(obj.p['metrics'])
    rows=[data for path,data in captured if path=='inbounds/add']
    if role=='foreign':
        assert rows[0]['listen']=='127.0.0.1'
        assert rows[0]['port']==obj.p['vless_local']
        assert len(json.loads(rows[0]['settings'])['clients'])==5
        carrier=next(out for out in template['outbounds'] if out['tag']=='reverse-connect')
        assert carrier['settings']['port']==obj.c['ports']['iran']['carrier']
    else:
        assert {row['port'] for row in rows}=={obj.p['carrier'],obj.p['native_entry']}
        entry=next(row for row in rows if row['protocol']=='tunnel')
        assert json.loads(entry['settings'])['rewritePort']==obj.c['ports']['foreign']['vless_local']


def test_existing_certificate_block_does_not_stop_listener(monkeypatch):
    monkeypatch.setattr(Path,'exists',lambda _path:False)
    monkeypatch.setattr(Path,'glob',lambda *_:[])
    cert,problem=agent.certificate_plan('ir.example.com',[80,443])
    assert cert is None and 'No existing web server will be stopped' in problem


def test_rotation_update_preserves_isolated_certificate_metadata(tmp_path):
    obj=bare_instance();obj.root=tmp_path
    obj.c['certificate']={'method':'issue','cert':'/new/own/cert','key':'/new/own/key'}
    (tmp_path/'rotation-input.json').write_text(json.dumps({'bundles':[]}))
    saved=[];obj.write=lambda name,value:saved.append((name,value))
    obj.set_rotation()
    assert saved[0][1]['certificate']['cert']=='/new/own/cert'
    assert not (tmp_path/'rotation-input.json').exists()


def test_rotation_probe_loads_script_from_traversal_only_directory(monkeypatch, tmp_path):
    obj = bare_instance()
    obj.root = tmp_path / 'instance'
    obj.root.mkdir()
    obj.c['rotation'] = {'test_config': True}
    (obj.root / 'rotate_vless.py').write_text(
        'class XrayProbe:\n'
        '    def __init__(self, config):\n'
        '        assert config == {"test_config": True}\n'
        '    def __call__(self, clients):\n'
        '        assert len(clients) == 5\n'
        '        print("Probe reached")\n'
    )
    obj.write = lambda name, value: agent.Instance.write(obj, name, value)
    probe_runs = []

    def run(*args, **kwargs):
        if args[:6] != ('runuser', '-u', obj.user, '--', 'python3', '-c'):
            return
        # Match the access seen by the production service account, which may
        # open a known filename but may not enumerate the instance directory.
        obj.root.chmod(0o111)
        try:
            result = subprocess.run([sys.executable, '-I', '-c', *args[6:]], capture_output=True, text=True)
        finally:
            obj.root.chmod(0o700)
        assert result.returncode == 0, result.stderr
        probe_runs.append(result.stdout.strip())

    obj.run = run
    obj.unit = lambda *_args, **_kwargs: None
    monkeypatch.setattr(agent, 'command', lambda *args: subprocess.CompletedProcess(args, 0, stdout=b'{"generation": 0}'))
    assert obj.rotation() == {'generation': 0}
    assert probe_runs == ['Probe reached']


def test_lease_refuses_a_port_that_became_busy_before_claim(monkeypatch,tmp_path):
    obj=bare_instance();obj.root=tmp_path;obj.assert_preserved=lambda:None
    original_open=builtins.open
    monkeypatch.setattr(agent,'open',lambda path,*args,**kwargs:original_open(tmp_path/'allocation.lock' if path=='/run/relaydesk-port-allocation.lock' else path,*args,**kwargs),raising=False)
    monkeypatch.setattr(agent,'used_ports',lambda:[obj.p['panel']])
    with pytest.raises(RuntimeError,match='reserved by another'):
        obj.claim()
    assert not obj.calls and not (tmp_path/'lease.json').exists()


def test_read_only_inventory_includes_disabled_inbounds_udp_and_leases(monkeypatch,tmp_path):
    proc=tmp_path/'net';proc.mkdir()
    for kind in ['tcp','tcp6','udp','udp6']:
        (proc/kind).write_text('header\n' + ('0: 00000000:4E20 00000000:0000 07\n' if kind=='udp' else ''))
    db_path=tmp_path/'existing.db'
    with sqlite3.connect(db_path) as db:
        db.execute('CREATE TABLE inbounds (port INTEGER,enable INTEGER)')
        db.execute('INSERT INTO inbounds VALUES (20001,0)')
        db.execute('CREATE TABLE settings (key TEXT,value TEXT)')
        db.execute("INSERT INTO settings VALUES ('webPort','2053')")
    config=tmp_path/'config.json';config.write_text(json.dumps({'metrics':{'listen':'127.0.0.1:20002'}}))
    backpack=tmp_path/'backpack';backpack.mkdir();(backpack/'second.toml').write_text('bind_addr = "0.0.0.0:20003"')
    instances=tmp_path/'instances';(instances/'other').mkdir(parents=True)
    (instances/'other'/'lease.json').write_text(json.dumps({'ports':[20004]}))
    original_path=Path
    mapping={'/proc/net':proc,'/etc/x-ui/x-ui.db':db_path,'/usr/local/x-ui/bin/config.json':config,'/etc/backpack':backpack}
    monkeypatch.setattr(agent,'Path',lambda path: mapping.get(str(path),original_path(path)))
    monkeypatch.setattr(agent,'INSTANCE_PARENT',instances)
    before=hashlib.sha256(db_path.read_bytes()).hexdigest()
    found=agent.used_ports()
    assert {20000,20001,20002,20003,20004,2053}.issubset(found)
    assert hashlib.sha256(db_path.read_bytes()).hexdigest()==before


def test_certificate_reuse_checks_name_and_expiry_separately(monkeypatch,tmp_path):
    live=tmp_path/'live';folder=live/'ir.example.com';folder.mkdir(parents=True)
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','7',
                    '-subj','/CN=ir.example.com','-addext','subjectAltName=DNS:ir.example.com',
                    '-keyout',str(folder/'privkey.pem'),'-out',str(folder/'fullchain.pem')],
                   check=True,capture_output=True)
    original_path=Path
    monkeypatch.setattr(agent,'Path',lambda path:live if str(path)=='/etc/letsencrypt/live' else original_path(path))
    matching,problem=agent.certificate_plan('ir.example.com',[80])
    assert problem is None and matching['method']=='reuse'
    wrong,problem=agent.certificate_plan('other.example.com',[80])
    assert wrong is None and 'No existing web server will be stopped' in problem


def test_api_keeps_selected_mode_and_runs_isolated_worker(monkeypatch,tmp_path):
    import tunnel_app.app as api
    monkeypatch.setattr(api,'resolve_server',lambda server:server.address)
    monkeypatch.setattr(api,'inspect_key',lambda ip,port:next(p for p in pins().values() if p['ip']==ip))
    monkeypatch.setattr(api,'Deployer',lambda pair,pins,emit,cancelled:deployment.Deployer(pair,pins,emit,cancelled,OccupiedSSH))
    app=create_app(tmp_path,'test-operator-password-only',{'http://localhost:8787'})
    with TestClient(app,base_url='http://localhost:8787') as client:
        client.headers['Origin']='http://localhost:8787'
        auth=client.post('/api/operator/login',json={'password':'test-operator-password-only'}).json()
        client.headers['X-CSRF-Token']=auth['csrf']
        request=pair().model_dump(mode='json')
        for role in ['iran','foreign']:request[role]['password']='test-fixture-password'
        review=client.post('/api/preflight',json=request)
        assert review.status_code==200
        job_id=client.post('/api/reviews/'+review.json()['review_id']+'/deploy',json={}).json()['job_id']
        for _ in range(100):
            job=client.get('/api/jobs/'+job_id).json()
            if job['status'] not in ['queued','running']:break
            time.sleep(.02)
        assert job['status']=='complete',job
        assert job['deployment_mode']=='alongside'
        assert job['result']['checks']['existing_services_preserved'] is True
        assert job['result']['ports']['iran']['panel']!=2053
        assert len(job['result']['subscriptions'])==2
        assert 'test-fixture-password' not in json.dumps(job)
        assert client.get('/api/jobs/'+job_id+'/qr/native').status_code==200


def test_panel_binary_execution_always_drops_privileges(monkeypatch,tmp_path):
    obj=bare_instance();obj.root=tmp_path;obj.env={'XUI_DB_FOLDER':str(tmp_path/'db'),'XUI_PORT':'20001'}
    (tmp_path/'x-ui').mkdir()
    captured=[]
    monkeypatch.setattr(subprocess,'run',lambda args,**kwargs:captured.append((args,kwargs)) or subprocess.CompletedProcess(args,0))
    agent.Instance.run(obj,str(tmp_path/'x-ui/x-ui'),'setting',panel=True)
    assert captured[0][0][:4]==('runuser','-u',obj.user,'--')
    assert captured[0][1]['env']['XUI_DB_FOLDER']==str(tmp_path/'db')


def test_panel_units_and_initial_templates_are_isolated(monkeypatch,tmp_path):
    obj=bare_instance();obj.root=tmp_path;obj.env={
        'XUI_DB_FOLDER':str(tmp_path/'db'),'XUI_DB_TYPE':'sqlite','XUI_BIN_FOLDER':str(tmp_path/'x-ui/bin'),
        'XUI_LOG_FOLDER':str(tmp_path/'logs'),'XUI_MAIN_FOLDER':str(tmp_path/'x-ui'),
        'XUI_PORT':str(obj.p['panel']),'XUI_NODE_TOKEN_KEY_FILE':str(tmp_path/'db/key'),'NODE_TOKEN_ENCRYPTION':''}
    monkeypatch.setattr(sys,'path',[str(Path('tunnel_app').resolve())]+sys.path)
    obj.download=lambda *_:None
    def run(*args,**kwargs):
        if args[0]=='tar':(tmp_path/'x-ui/bin').mkdir(parents=True)
        if 'setting' in args:
            with sqlite3.connect(tmp_path/'db/x-ui.db') as db:db.execute('CREATE TABLE settings (key TEXT,value TEXT)')
        return subprocess.CompletedProcess(args,0)
    obj.run=run
    obj.write=lambda *_:None
    template=json.loads(Path('tunnel_app/templates/xray.json').read_text())
    (tmp_path/'xray.json').write_text(json.dumps(template))
    obj.base_template=lambda:agent.Instance.base_template(obj)
    units=[];obj.unit=lambda suffix,body:units.append((suffix,body))
    obj.api=lambda *_:[]
    captured=[]
    def command(*args,**kwargs):
        captured.append((args,kwargs));return subprocess.CompletedProcess(args,0,stdout=b'apiToken: test-only-token\n')
    monkeypatch.setattr(agent,'command',command)
    obj.panel()
    body=units[0][1]
    assert 'User='+obj.user in body and 'User=root' not in body
    assert 'Environment=XUI_PORT='+str(obj.p['panel']) in body
    assert 'ReadWritePaths='+str(tmp_path)+'/db' in body
    assert '/etc/x-ui' not in body and '/usr/local/x-ui' not in body
    assert captured[0][0][:4]==('runuser','-u',obj.user,'--')
    with sqlite3.connect(tmp_path/'db/x-ui.db') as db:settings=dict(db.execute('SELECT key,value FROM settings'))
    seeded=json.loads(settings['xrayTemplateConfig'])
    assert seeded['inbounds'][0]['port']==obj.p['api']
    assert seeded['metrics']['listen']=='127.0.0.1:'+str(obj.p['metrics'])
