"""Rellena res/bitnet-client.json con el servidor de Bitnet (secretos del repositorio). Lo usa la compilación."""
import base64, json, os, re, sys
path = sys.argv[1]
env = {k: os.environ.get(k, '').strip() for k in ('BITNET_ID_SERVER', 'BITNET_RELAY_SERVER', 'BITNET_API_SERVER', 'BITNET_KEY')}
missing = [k for k, v in env.items() if not v]
if missing: sys.exit('Faltan secretos del repositorio: ' + ', '.join(missing))
host = re.compile(r'^[A-Za-z0-9.-]+(:\d{1,5})?$')
for k in ('BITNET_ID_SERVER', 'BITNET_RELAY_SERVER'):
    if not host.match(env[k]): sys.exit(f'{k} no parece un nombre o IP de servidor')
if not re.match(r'^https?://[A-Za-z0-9.-]+(:\d{1,5})?/?$', env['BITNET_API_SERVER']): sys.exit('BITNET_API_SERVER debe ser http(s)://servidor[:puerto]')
try: ok = len(base64.b64decode(env['BITNET_KEY'], validate=True)) == 32
except Exception: ok = False
if not ok: sys.exit('BITNET_KEY no es la clave pública de hbbs (base64 de 32 bytes)')
cfg = json.load(open(path, encoding='utf-8'))
o = cfg['override-settings']
o['custom-rendezvous-server'], o['relay-server'] = env['BITNET_ID_SERVER'], env['BITNET_RELAY_SERVER']
o['api-server'], o['key'] = env['BITNET_API_SERVER'].rstrip('/'), env['BITNET_KEY']
json.dump(cfg, open(path, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
print('configuración de Portun escrita (servidor', env['BITNET_ID_SERVER'] + ')')
