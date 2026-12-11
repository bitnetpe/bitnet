"""Aplica los cambios de «Bitnet Soporte» a una copia del código de RustDesk (probado con la etiqueta 1.5.5).

Uso:  py -3.11 bitnet_patch.py <carpeta-de-rustdesk>

Qué cambia (y nada más):
  1. src/common.rs: el programa aplica al arrancar una configuración compilada dentro
     (res/bitnet-client.json): nombre «BitnetSoporte», servidor de Bitnet fijo y opciones.
     El mecanismo es el mismo que el de los clientes personalizados de RustDesk; solo se
     separa la parte que aplica la configuración de la que comprueba su firma.
  2. res/bitnet-client.json: plantilla SIN datos del servidor. En la compilación la rellena
     res/bitnet_config.py con los secretos del repositorio (no quedan en el código público).
  3. Iconos con la marca Bitnet (provisionales, mismos colores que la consola).
  4. Nombre y descripción del producto en los metadatos de Windows.
  5. .github/workflows/bitnet-windows.yml: compilación solo de Windows x64, a mano, que publica
     el instalador como «bitnet-soporte-<versión>-x86_64.exe». Se quitan los demás flujos
     para que el fork no gaste minutos de Actions.

Es idempotente: ejecutarlo dos veces no duplica nada. Falla con un mensaje claro si el código
de RustDesk cambió y algún punto ya no coincide (revisar a mano en ese caso).
"""
import json, re, sys
from pathlib import Path

APP_NAME = 'BitnetSoporte'
PRODUCT = 'Bitnet Soporte'
COMPANY = 'Bitnet'
BG, ACCENT = (6, 17, 29), (61, 220, 132)          # --bt-color-bg, --bt-color-accent de la consola

root = Path(sys.argv[1]).resolve()
def rd(p): return (root / p).read_text(encoding='utf-8')
def wr(p, s): (root / p).write_text(s, encoding='utf-8', newline='\n')
def once(path, old, new, marker):
    s = rd(path)
    if marker in s: return print(f'  ya aplicado: {path}')
    if s.count(old) != 1: sys.exit(f'ERROR: {path}: el fragmento a cambiar no aparece una sola vez. Revisar a mano.')
    wr(path, s.replace(old, new, 1)); print(f'  cambiado: {path}')

print('1. configuración interna (src/common.rs)')
once('src/common.rs',
"""    let Ok(mut data) =
        serde_json::from_slice::<std::collections::HashMap<String, serde_json::Value>>(&data)
    else {
        log::error!("Failed to parse custom client config");
        return;
    };

    if let Some(app_name) = data.remove("app-name") {""",
"""    let Ok(data) =
        serde_json::from_slice::<std::collections::HashMap<String, serde_json::Value>>(&data)
    else {
        log::error!("Failed to parse custom client config");
        return;
    };
    apply_custom_client(data);
}

/// Bitnet: aplica una configuración de cliente personalizado ya comprobada
/// (la firmada de custom.txt o la compilada dentro del programa).
pub fn apply_custom_client(mut data: std::collections::HashMap<String, serde_json::Value>) {
    if let Some(app_name) = data.remove("app-name") {""", 'pub fn apply_custom_client(')
once('src/common.rs',
"""pub fn load_custom_client() {
""",
"""pub fn load_custom_client() {
    // Bitnet: configuración compilada dentro del programa (res/bitnet-client.json, rellenada
    // en la compilación con el servidor de Bitnet). Va primero: un custom.txt firmado la ampliaría.
    match serde_json::from_str::<std::collections::HashMap<String, serde_json::Value>>(include_str!(
        "../res/bitnet-client.json"
    )) {
        Ok(data) => apply_custom_client(data),
        Err(e) => log::error!("Bitnet: configuración interna no válida: {}", e),
    }
""", 'res/bitnet-client.json')

print('1b. instalador de Windows (src/platform/windows.rs)')
# El paquete trae «rustdesk.exe», pero con otro nombre de aplicación la instalación busca
# «BitnetSoporte.exe». update_me ya renombra (rename_exe_cmd); install_me no lo hacía.
once('src/platform/windows.rs',
"""md \\"{path}\\"
{copy_exe}
reg add {subkey} /f
""",
"""md \\"{path}\\"
{copy_exe}
{rename_exe}
reg add {subkey} /f
""", '{copy_exe}\n{rename_exe}\nreg add {subkey} /f')
once('src/platform/windows.rs',
"""        copy_exe = copy_exe_cmd(&src_exe, &exe, &path)?,
        import_config = get_import_config(&exe),""",
"""        copy_exe = copy_exe_cmd(&src_exe, &exe, &path)?,
        rename_exe = rename_exe_cmd(&src_exe, &path)?,
        import_config = get_import_config(&exe),""", 'rename_exe = rename_exe_cmd(&src_exe, &path)?,\n        import_config')
once('src/platform/windows.rs',
"""    let caption = "RustDesk Output"
        .encode_utf16()""",
"""    let caption = format!("{} - mensaje", crate::get_app_name())
        .encode_utf16()""", '{} - mensaje')

print('1c. nombre del programa en sysinfo (src/hbbs_http/sync.rs)')
# La consola distingue el cliente Bitnet del RustDesk oficial por este campo.
once('src/hbbs_http/sync.rs',
"""                    v["version"] = json!(crate::VERSION);
""",
"""                    v["version"] = json!(crate::VERSION);
                    v["app_name"] = json!(crate::get_app_name());
""", 'v["app_name"] = json!(crate::get_app_name());')

print('1d. Acerca de e instalador: enlaces de Bitnet y copyright (flutter)')
# El aviso de RustDesk y la licencia se mantienen: la AGPL-3.0 (sección 5.d) pide conservar los avisos legales.
BITNET_PRIVACY = 'https://bitnet.pe/privacidad.html'
BITNET_WEB = 'https://bitnet.pe/'
DSP = 'flutter/lib/desktop/pages/desktop_setting_page.dart'
once(DSP, "launchUrlString('https://rustdesk.com/privacy.html');", f"launchUrlString('{BITNET_PRIVACY}');", BITNET_PRIVACY)
once(DSP, "launchUrlString('https://rustdesk.com');", f"launchUrlString('{BITNET_WEB}');", f"launchUrlString('{BITNET_WEB}');")
once(DSP, "decoration: const BoxDecoration(color: Color(0xFF2c8cff)),", "decoration: const BoxDecoration(color: Color(0xFF06111D)),", "Color(0xFF06111D)")
once(DSP,
"""                            'Copyright © ${DateTime.now().toString().substring(0, 4)} Purslane Tech Pte. Ltd.\\n$license',
                            style: const TextStyle(color: Colors.white),
                          ),
                          Text(
                            translate('Slogan_tip'),
                            style: TextStyle(
                                fontWeight: FontWeight.w800,
                                color: Colors.white),
                          )""",
"""                            'Copyright © ${DateTime.now().toString().substring(0, 4)} Bitnet S.A.C.\\n$license',
                            style: const TextStyle(color: Colors.white),
                          ),
                          InkWell(
                            onTap: () => launchUrlString('https://github.com/bitnetpe/bitnet/blob/HEAD/BITNET.md'),
                            child: Text(
                              'Software libre bajo la licencia GNU AGPL-3.0.',
                              style: const TextStyle(color: Color(0xFF3DDC84), decoration: TextDecoration.underline, decorationColor: Color(0xFF3DDC84)),
                            ),
                          ).marginOnly(top: 8)""", 'Bitnet S.A.C.')
# Versiones anteriores de este parche mostraban «Basado en RustDesk…»: pasar al enlace a los avisos legales
# (la AGPL-3.0, sección 5.d, pide que el programa muestre el aviso de copyright y cómo ver la licencia).
s_dsp = rd(DSP)
OLD_NOTICE = """                          Text(
                            'Basado en RustDesk, Copyright © Purslane Tech Pte. Ltd.\\nSoftware libre bajo la licencia GNU AGPL-3.0.',
                            style: const TextStyle(color: Color(0xFF3DDC84)),
                          ).marginOnly(top: 8)"""
if OLD_NOTICE in s_dsp:
    wr(DSP, s_dsp.replace(OLD_NOTICE, """                          InkWell(
                            onTap: () => launchUrlString('https://github.com/bitnetpe/bitnet/blob/HEAD/BITNET.md'),
                            child: Text(
                              'Software libre bajo la licencia GNU AGPL-3.0.',
                              style: const TextStyle(color: Color(0xFF3DDC84), decoration: TextDecoration.underline, decorationColor: Color(0xFF3DDC84)),
                            ),
                          ).marginOnly(top: 8)""")); print(f'  cambiado: {DSP} (aviso legal como enlace)')
IP = 'flutter/lib/desktop/pages/install_page.dart'
s_ip = rd(IP)
if BITNET_PRIVACY in s_ip: print(f'  ya aplicado: {IP}')
else:
    if s_ip.count("'https://rustdesk.com/privacy.html'") != 2: sys.exit(f'ERROR: {IP}: enlace de privacidad inesperado. Revisar a mano.')
    wr(IP, s_ip.replace("'https://rustdesk.com/privacy.html'", f"'{BITNET_PRIVACY}'")); print(f'  cambiado: {IP}')

print('1e. aviso «Instalar» de la ventana principal con los colores de Bitnet (flutter)')
# Degradado de RustDesk (fucsia a coral) → azul noche a verde de Bitnet; el texto blanco mantiene contraste.
once('flutter/lib/desktop/pages/desktop_home_page.dart',
     """                colors: [
                  Color.fromARGB(255, 226, 66, 188),
                  Color.fromARGB(255, 244, 114, 124),
                ],""",
     """                colors: [
                  Color(0xFF06111D), // Bitnet: azul noche
                  Color(0xFF1F7A4A), // Bitnet: verde
                ],""",
     'Color(0xFF1F7A4A), // Bitnet')

print('1f. reconexión automática tras iniciar sesión en Windows (src/client.rs)')
# Conectado a la pantalla de inicio de sesión (sin usuario), al entrar con la contraseña de Windows el
# servicio reinicia el proceso que comparte la pantalla y la conexión directa se corta (10054).
# RustDesk lo trata como un problema de cortafuegos y muestra «Conectar a través de relay» sin reintentar.
# Si la sesión ya funcionaba y el equipo estaba sin usuario, se reintenta solo (1, 2, 4, 8, 16 s).
once('src/client.rs',
     """        let (is_restarting, direct, received) = {
            let lc = lch.read().unwrap();
            (lc.is_restarting_remote_device(), lc.direct, lc.received)
        };""",
     """        let (is_restarting, direct, received, peer_logged_out) = {
            let lc = lch.read().unwrap();
            let peer_logged_out = lc.peer_info.as_ref().map(|p| p.username.is_empty()).unwrap_or(false);
            (lc.is_restarting_remote_device(), lc.direct, lc.received, peer_logged_out)
        };""",
     'peer_logged_out')
once('src/client.rs',
     """        if direct == Some(true)
            && ((cfg!(windows) && (errno == 10054 || err.contains("10054")))""",
     """        // Bitnet: tras iniciar sesión en Windows el equipo remoto reinicia su proceso; reintentar solo.
        if direct == Some(true) && received && peer_logged_out {
            log::info!("Bitnet: el equipo estaba sin usuario; se reintenta la conexión");
            self.msgbox("error", title, &text, "");
            return;
        }
        if direct == Some(true)
            && ((cfg!(windows) && (errno == 10054 || err.contains("10054")))""",
     'Bitnet: tras iniciar sesión')

print('2. plantilla de configuración y generador')
template = {
    'app-name': APP_NAME,
    'override-settings': {
        'custom-rendezvous-server': '', 'relay-server': '', 'api-server': '', 'key': '',
        'enable-check-update': 'N', 'allow-auto-update': 'N',   # actualiza Bitnet, no el programa solo
        'hide-server-settings': 'Y', 'hide-proxy-settings': 'Y',  # el servidor no se cambia desde el programa
        'hide-powered-by-me': 'Y',  # sin el enlace «Con tecnología de RustDesk» (los avisos legales siguen en Acerca de)
    },
}
wr('res/bitnet-client.json', json.dumps(template, indent=2, ensure_ascii=False) + '\n')
wr('res/bitnet_config.py', '''"""Rellena res/bitnet-client.json con el servidor de Bitnet (secretos del repositorio). Lo usa la compilación."""
import base64, json, os, re, sys
path = sys.argv[1]
env = {k: os.environ.get(k, '').strip() for k in ('BITNET_ID_SERVER', 'BITNET_RELAY_SERVER', 'BITNET_API_SERVER', 'BITNET_KEY')}
missing = [k for k, v in env.items() if not v]
if missing: sys.exit('Faltan secretos del repositorio: ' + ', '.join(missing))
host = re.compile(r'^[A-Za-z0-9.-]+(:\\d{1,5})?$')
for k in ('BITNET_ID_SERVER', 'BITNET_RELAY_SERVER'):
    if not host.match(env[k]): sys.exit(f'{k} no parece un nombre o IP de servidor')
if not re.match(r'^https?://[A-Za-z0-9.-]+(:\\d{1,5})?/?$', env['BITNET_API_SERVER']): sys.exit('BITNET_API_SERVER debe ser http(s)://servidor[:puerto]')
try: ok = len(base64.b64decode(env['BITNET_KEY'], validate=True)) == 32
except Exception: ok = False
if not ok: sys.exit('BITNET_KEY no es la clave pública de hbbs (base64 de 32 bytes)')
cfg = json.load(open(path, encoding='utf-8'))
o = cfg['override-settings']
o['custom-rendezvous-server'], o['relay-server'] = env['BITNET_ID_SERVER'], env['BITNET_RELAY_SERVER']
o['api-server'], o['key'] = env['BITNET_API_SERVER'].rstrip('/'), env['BITNET_KEY']
json.dump(cfg, open(path, 'w', encoding='utf-8'), indent=2, ensure_ascii=False)
print('configuración de Bitnet escrita (servidor', env['BITNET_ID_SERVER'] + ')')
''')
print('  escrito: res/bitnet-client.json, res/bitnet_config.py')

print('3. iconos')
from PIL import Image, ImageDraw
def icon(size):
    S = 1024; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 7 / 32), fill=BG + (255,))
    c, r, w = S / 2, S * 10.5 / 32, int(S * 3 / 32)
    d.ellipse([c - r - w / 2, c - r - w / 2, c + r + w / 2, c + r + w / 2], outline=ACCENT + (255,), width=w)
    d.ellipse([c - S * 3.6 / 32, c - S * 3.6 / 32, c + S * 3.6 / 32, c + S * 3.6 / 32], fill=ACCENT + (255,))
    return im.resize((size, size), Image.LANCZOS)
ICO = [(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (96, 96), (128, 128), (256, 256)]
for p in ('res/icon.ico', 'flutter/windows/runner/resources/app_icon.ico'): icon(256).save(root / p, sizes=ICO)
icon(32).save(root / 'res/tray-icon.ico', sizes=[(32, 32)])
for p, n in (('res/icon.png', 1024), ('res/mac-icon.png', 1024), ('res/32x32.png', 32), ('res/64x64.png', 64), ('res/128x128.png', 128), ('res/128x128@2x.png', 256)):
    icon(n).save(root / p)
wr('flutter/assets/icon.svg', '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="7" fill="#06111D"/><circle cx="16" cy="16" r="10.5" fill="none" stroke="#3DDC84" stroke-width="3"/><circle cx="16" cy="16" r="3.6" fill="#3DDC84"/></svg>\n')
print('  escritos: .ico, .png e icon.svg')

print('4. metadatos de Windows')
copy = f'{PRODUCT}, basado en RustDesk (AGPL-3.0). RustDesk (c) Purslane Tech Pte. Ltd.'
s = rd('flutter/windows/runner/Runner.rc')
for k, v in (('CompanyName', COMPANY), ('FileDescription', f'{PRODUCT} (escritorio remoto)'), ('ProductName', PRODUCT), ('LegalCopyright', copy)):
    s, n = re.subn(rf'VALUE "{k}", ".*?" "\\0"', f'VALUE "{k}", "{v}" "\\\\0"', s)
    if n != 1: sys.exit(f'ERROR: Runner.rc: no encuentro {k}')
wr('flutter/windows/runner/Runner.rc', s)
s = rd('Cargo.toml')
for k, v in (('LegalCopyright', copy), ('ProductName', PRODUCT), ('FileDescription', f'{PRODUCT} (escritorio remoto)')):
    s, n = re.subn(rf'^{k} = ".*"$', f'{k} = "{v}"', s, flags=re.M)
    if n != 1: sys.exit(f'ERROR: Cargo.toml: no encuentro {k}')
wr('Cargo.toml', s)
print('  cambiados: Runner.rc, Cargo.toml')

print('5. flujo de compilación')
src = rd('.github/workflows/flutter-build.yml')
head, jobs = src.split('\njobs:\n', 1)
head = head.replace('name: Build the flutter version of the RustDesk', f'name: {PRODUCT} - Windows x64', 1)
if '  workflow_call:' not in head: sys.exit('ERROR: flutter-build.yml ya no es workflow_call')
head = head.replace('  workflow_call:', '  workflow_dispatch:', 1)
head = re.sub(r'(upload-tag:\n\s+type: string\n\s+default: )"nightly"', r'\1"bitnet"', head)
blocks = re.split(r'\n(?=  [A-Za-z0-9_-]+:\n)', jobs)
named = {re.match(r'\s*([A-Za-z0-9_-]+):', b).group(1): b for b in blocks if re.match(r'\s*[A-Za-z0-9_-]+:', b)}
keep = ['validate-update-metadata-keys', 'generate-bridge', 'build-RustDeskTempTopMostWindow', 'build-for-windows-flutter']
for k in keep:
    if k not in named: sys.exit(f'ERROR: no encuentro el trabajo {k}')
def drop_arm(b):   # quita las entradas ARM de la matriz (bloques «- { ... }»)
    return re.sub(r'\n {10}- \{[^{}]*?(?:ARM64|aarch64)[^{}]*?\}', '', b, flags=re.S)
def steps(b):
    parts = re.split(r'\n(?=      - name: )', b); return parts[0], parts[1:]
def step_name(p): return re.match(r'\s*- name: (.*)', p).group(1).strip()
pre, st = steps(drop_arm(named['build-for-windows-flutter']))
DROP = {'Build msi', 'Build pre-built MSI template', 'Upload unsigned msi template', 'Upload signed Windows Flutter MSI', 'Publish Release',
        'Upload signed Windows Flutter EXE', 'Verify Windows Flutter version'}
out = []
for p in st:
    n = step_name(p)
    if n in DROP: continue
    if n == 'Install flutter':
        # La imagen windows-2022 de GitHub dejó de traer unzip (diciembre 2026): sin él,
        # subosito/flutter-action no descomprime Flutter y «flutter» no existe después.
        out.append('''      - name: Bitnet - asegurar unzip
        shell: bash
        run: |
          command -v unzip || choco install unzip -y --no-progress
          unzip -v > /dev/null && echo "unzip disponible"
''')
    if n == 'Build rustdesk':
        out.append('''      - name: Bitnet - configuración interna (servidor desde los secretos)
        shell: bash
        env:
          BITNET_ID_SERVER: ${{ secrets.BITNET_ID_SERVER }}
          BITNET_RELAY_SERVER: ${{ secrets.BITNET_RELAY_SERVER }}
          BITNET_API_SERVER: ${{ secrets.BITNET_API_SERVER }}
          BITNET_KEY: ${{ secrets.BITNET_KEY }}
        run: python3 res/bitnet_config.py res/bitnet-client.json
''')
    out.append(p)
if not any(step_name(p) == 'Build rustdesk' for p in st): sys.exit('ERROR: no encuentro el paso «Build rustdesk»')
out.append(f'''      - name: Bitnet - nombre final y huella
        shell: bash
        run: |
          mv ./SignOutput/rustdesk-${{{{ env.VERSION }}}}-${{{{ matrix.job.arch }}}}.exe ./SignOutput/bitnet-soporte-${{{{ env.VERSION }}}}-${{{{ matrix.job.arch }}}}.exe
          cd SignOutput && sha256sum bitnet-soporte-*.exe | tee SHA256SUMS.txt

      - name: Bitnet - subir instalador
        uses: actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a # v7.0.1
        with:
          name: bitnet-soporte-windows-${{{{ matrix.job.arch }}}}
          path: |
            ./SignOutput/bitnet-soporte-*.exe
            ./SignOutput/SHA256SUMS.txt
          if-no-files-found: error
''')
named['build-for-windows-flutter'] = pre + '\n' + '\n'.join(x.rstrip('\n') + '\n' for x in out)
named['build-RustDeskTempTopMostWindow'] = drop_arm(named['build-RustDeskTempTopMostWindow'])
wf = head + '\njobs:\n' + '\n'.join(named[k].rstrip('\n') + '\n' for k in keep)
wf = '# Generado por bitnet_patch.py a partir de flutter-build.yml de RustDesk. No editar a mano.\n' + wf
wr('.github/workflows/bitnet-windows.yml', wf)
RELEASE_WF = '''name: Bitnet Soporte - publicar versión

# Publica como Release el instalador de una compilación terminada de «Bitnet Soporte - Windows x64».
# La consola de Bitnet descarga de aquí la última versión y comprueba su huella SHA-256.
on:
  workflow_dispatch:
    inputs:
      run_id:
        description: "ID de la ejecución de «Bitnet Soporte - Windows x64» (el número de su URL)"
        required: true
        type: string

permissions:
  contents: write
  actions: read

jobs:
  publish:
    runs-on: ubuntu-latest
    env:
      GH_TOKEN: ${{ github.token }}
      RUN_ID: ${{ inputs.run_id }}
    steps:
      - name: Comprobar la compilación
        id: run
        run: |
          set -euo pipefail
          [[ "$RUN_ID" =~ ^[0-9]+$ ]] || { echo "run_id no es un número"; exit 1; }
          gh run view "$RUN_ID" -R "$GITHUB_REPOSITORY" --json workflowName,conclusion,headSha,headBranch > run.json
          cat run.json
          [ "$(jq -r .workflowName run.json)" = "Bitnet Soporte - Windows x64" ] || { echo "No es una compilación de Bitnet Soporte"; exit 1; }
          [ "$(jq -r .conclusion run.json)" = "success" ] || { echo "La compilación no terminó bien"; exit 1; }
          echo "sha=$(jq -r .headSha run.json)" >> "$GITHUB_OUTPUT"
          echo "branch=$(jq -r .headBranch run.json)" >> "$GITHUB_OUTPUT"

      - name: Descargar el instalador y comprobar su huella
        id: files
        run: |
          set -euo pipefail
          gh run download "$RUN_ID" -R "$GITHUB_REPOSITORY" -n bitnet-soporte-windows-x86_64 -D out
          cd out && sha256sum -c SHA256SUMS.txt
          exe=$(ls bitnet-soporte-*-x86_64.exe)
          ver=${exe#bitnet-soporte-}; ver=${ver%-x86_64.exe}
          [[ "$ver" =~ ^[0-9]+[.][0-9]+[.][0-9]+$ ]] || { echo "Nombre inesperado: $exe"; exit 1; }
          echo "ver=$ver" >> "$GITHUB_OUTPUT"
          echo "tag=bitnet-$ver-r$RUN_ID" >> "$GITHUB_OUTPUT"

      - name: Publicar
        run: |
          set -euo pipefail
          notes="Bitnet Soporte ${{ steps.files.outputs.ver }} para Windows x64, compilado en la ejecución $GITHUB_SERVER_URL/$GITHUB_REPOSITORY/actions/runs/$RUN_ID desde la rama ${{ steps.run.outputs.branch }} (commit ${{ steps.run.outputs.sha }}).

          Basado en RustDesk (AGPL-3.0). El código fuente de esta versión es el de ese commit. Ver BITNET.md."
          gh release create "${{ steps.files.outputs.tag }}" out/bitnet-soporte-*-x86_64.exe out/SHA256SUMS.txt -R "$GITHUB_REPOSITORY" --target "${{ steps.run.outputs.sha }}" --title "Bitnet Soporte ${{ steps.files.outputs.ver }} (ejecución $RUN_ID)" --notes "$notes" --latest
'''
wr('.github/workflows/bitnet-release.yml', RELEASE_WF)
KEEP_WF = {'bitnet-windows.yml', 'bitnet-release.yml', 'flutter-build.yml', 'bridge.yml', 'third-party-RustDeskTempTopMostWindow.yml'}
for f in (root / '.github/workflows').iterdir():
    if f.name not in KEEP_WF: f.unlink(); print(f'  quitado: {f.name}')
print('  escritos: .github/workflows/bitnet-windows.yml, bitnet-release.yml')

print('6. aviso de licencia')
wr('BITNET.md', f'''# {PRODUCT}

Programa de soporte remoto de Bitnet. Es **RustDesk {re.search(r'^version = "([0-9.]+)"', rd('Cargo.toml'), re.M).group(1)}** con estos cambios, todos generados por `bitnet_patch.py`:

- configuración compilada dentro (`res/bitnet-client.json`): nombre «{APP_NAME}», servidor de Bitnet fijo,
  sin comprobación de actualizaciones y sin ajustes de servidor visibles;
- iconos y metadatos de Windows con la marca Bitnet;
- compilación solo de Windows x64 (`.github/workflows/bitnet-windows.yml`).

## Avisos legales

Copyright © Bitnet S.A.C., por sus cambios.
Basado en RustDesk, Copyright © Purslane Tech Pte. Ltd. y colaboradores.

Este programa es software libre: puede redistribuirlo y modificarlo bajo los términos de la
**GNU Affero General Public License, versión 3** (AGPL-3.0), publicada por la Free Software Foundation.
Se distribuye **sin ninguna garantía**, ni siquiera la implícita de comerciabilidad o idoneidad para un
propósito particular. El texto completo de la licencia está en el archivo `LICENCE` de este repositorio
y en https://www.gnu.org/licenses/agpl-3.0.html.
El código fuente completo de cada versión distribuida está en este repositorio.
RustDesk es una marca de Purslane Tech Pte. Ltd.; {PRODUCT} no es un producto de RustDesk ni está respaldado por ellos.

El servidor no está en el código: se pone en la compilación con los secretos del repositorio
`BITNET_ID_SERVER`, `BITNET_RELAY_SERVER`, `BITNET_API_SERVER` y `BITNET_KEY`.
''')
print('listo')
