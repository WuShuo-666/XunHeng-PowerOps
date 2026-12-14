"""Create a local Docker .env without overwriting an existing file or printing secrets."""
import argparse
import secrets
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--demo', action='store_true', help='Allow the seed_demo management command')
args = parser.parse_args()
target = Path(__file__).resolve().parents[1] / '.env'
values = {'POWER_SECRET_KEY': secrets.token_urlsafe(48),
          'POWER_DB_PASSWORD': secrets.token_urlsafe(32),
          'POWER_MYSQL_ROOT_PASSWORD': secrets.token_urlsafe(32),
          'POWER_ALLOWED_HOSTS': 'localhost,127.0.0.1',
          'POWER_HTTP_BIND': '127.0.0.1', 'POWER_HTTP_PORT': '8080',
          'POWER_DEMO': '1' if args.demo else '0'}
try:
    with target.open('x', encoding='utf-8') as output:
        output.write('\n'.join(f'{key}={value}' for key, value in values.items()) + '\n')
except FileExistsError:
    raise SystemExit('Existing .env preserved. Edit it explicitly if a configuration change is needed.')
try:
    target.chmod(0o600)
except OSError:
    pass
print('Created .env with independent random secrets. Values were not printed.')
