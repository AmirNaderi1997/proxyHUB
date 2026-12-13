import os
from pathlib import Path
import uvicorn

from .app import create_app

if __name__ == '__main__':
    app = create_app()
    data = Path(os.getenv('RELAYDESK_DATA', str(Path(__file__).parent.parent / '.private/relaydesk')))
    print('Relaydesk: http://127.0.0.1:8787')
    print('Operator password supplied by RELAYDESK_PASSWORD' if os.getenv('RELAYDESK_PASSWORD')
          else 'Operator password file: ' + str(data / 'operator-access.txt'))
    uvicorn.run(app, host=os.getenv('RELAYDESK_BIND', '127.0.0.1'), port=8787,
                access_log=False, proxy_headers=False)
