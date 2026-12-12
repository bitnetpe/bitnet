# Portun, fase 2: paleta, pantalla principal, icono de bandeja con estado y soporte rápido.
# Lo ejecuta bitnet_patch.py (exec) con sus funciones rd/wr/once ya definidas. Idempotente.

print('7. paleta de Portun en toda la app (flutter/lib/common.dart)')
# Cobre de botones con texto blanco: #A35722 (blanco 5,3:1; también legible sobre marfil, 4,7:1).
C = 'flutter/lib/common.dart'
for old, new in (
        ('static const Color accent = Color(0xFF0071FF);', 'static const Color accent = Color(0xFFA35722); // Portun: cobre'),
        ('static const Color accent50 = Color(0x770071FF);', 'static const Color accent50 = Color(0x77A35722);'),
        ('static const Color accent80 = Color(0xAA0071FF);', 'static const Color accent80 = Color(0xAAA35722);'),
        ('static const Color idColor = Color(0xFF00B6F0);', 'static const Color idColor = Color(0xFFB8652A);'),
        ('static const Color button = Color(0xFF2C8CFF);', 'static const Color button = Color(0xFFA35722);'),
        ('static const Color grayBg = Color(0xFFEFEFF2);', 'static const Color grayBg = Color(0xFFF4F1EA); // Portun: marfil'),
        ('static const Color cmIdColor = Color(0xFF21790B);', 'static const Color cmIdColor = Color(0xFF0F766E); // Portun: verde puerto'),
        ('    hoverColor: Color.fromARGB(255, 45, 46, 53),', '    hoverColor: Color(0xFF1F2630),'),
        ('        primary: Colors.blue, secondary: accent, background: grayBg),', '        primary: accent, secondary: accent, background: grayBg),'),
        ('    me: Colors.green,', '    me: Color(0xFF0F766E),'),
        ('    me: Colors.greenAccent,', '    me: Color(0xFF14B8A6),')):
    once(C, old, new, new)
s = rd(C)
if '0xFF18191E' in s or '0xFF24252B' in s:
    # Tema oscuro: fondo obsidiana y superficies #161B22 en lugar de los grises de RustDesk.
    s = s.replace('Color(0xFF18191E)', 'Color(0xFF0E1116)').replace('Color(0xFF24252B)', 'Color(0xFF161B22)')
    wr(C, s); print(f'  cambiado: {C} (tema oscuro)')
else: print(f'  ya aplicado: {C} (tema oscuro)')

print('8. pantalla principal: isotipo, tarjeta con ID y contraseña, QR, cifrado y lema')
H = 'flutter/lib/desktop/pages/desktop_home_page.dart'
once(H, "import 'package:flutter/services.dart';\n",
     "import 'package:flutter/services.dart';\nimport 'package:flutter_svg/flutter_svg.dart';\nimport 'package:qr_flutter/qr_flutter.dart';\n",
     "import 'package:qr_flutter/qr_flutter.dart';")
once(H, """      if (bind.isCustomClient())
        Align(
          alignment: Alignment.center,
          child: loadPowered(context),
        ),
      Align(
        alignment: Alignment.center,
        child: loadLogo(),
      ),
      buildTip(context),
      if (!isOutgoingOnly) buildIDBoard(context),
      if (!isOutgoingOnly) buildPasswordBoard(context),""",
     """      _portunHeader(context),
      buildTip(context),
      if (!isOutgoingOnly) _portunIdCard(context),""",
     '_portunIdCard(context),')
once(H, """                Expanded(child: Container())
              ],""",
     """                Expanded(child: Container()),
                _portunTagline(context, isOutgoingOnly),
              ],""",
     '_portunTagline(context, isOutgoingOnly)')
# El ID y la contraseña van dentro de la tarjeta: sin las barras de color de RustDesk y con márgenes nuevos.
once(H, """      margin: const EdgeInsets.only(left: 20, right: 11),
      height: 57,""",
     """      margin: const EdgeInsets.only(left: 14, right: 6, top: 6),
      height: 62,""",
     'left: 14, right: 6, top: 6')
once(H, """          Container(
            width: 2,
            decoration: const BoxDecoration(color: MyTheme.accent),
          ).marginOnly(top: 5),""",
     """          const SizedBox(width: 0), // Portun: sin barra lateral""",
     'Portun: sin barra lateral')
once(H, """                        buildPopupMenu(context)
                      ],""",
     """                        Row(mainAxisSize: MainAxisSize.min, children: [
                          _portunQrButton(context),
                          buildPopupMenu(context),
                        ]),
                      ],""",
     '_portunQrButton(context),')
once(H, """                        style: TextStyle(
                          fontSize: 22,
                        ),""",
     """                        style: TextStyle(
                          fontSize: 22,
                          fontWeight: FontWeight.w700,
                          letterSpacing: 0.2,
                          color: Theme.of(context).brightness == Brightness.dark
                              ? const Color(0xFFC8743A) // Portun: cobre claro (5,4:1 sobre obsidiana)
                              : MyTheme.accent,
                        ),""",
     'Portun: cobre claro')
once(H, """      margin: EdgeInsets.only(left: 20.0, right: 16, top: 13, bottom: 13),""",
     """      margin: EdgeInsets.only(left: 14.0, right: 8, top: 2, bottom: 6),""",
     'left: 14.0, right: 8, top: 2, bottom: 6')
once(H, """          Container(
            width: 2,
            height: 52,
            decoration: BoxDecoration(color: MyTheme.accent),
          ),""",
     """          const SizedBox(width: 0, height: 52), // Portun: sin barra lateral""",
     'SizedBox(width: 0, height: 52)')
once(H, """  buildRightPane(BuildContext context) {""",
     r"""  // Portun: textos de la pantalla principal (en español, o en inglés si la interfaz no está en español).
  String _pt(String es, String en) {
    var l = bind.mainGetLocalOption(key: 'lang');
    if (l.isEmpty || l == 'default') l = Platform.localeName;
    return l.toLowerCase().startsWith('es') ? es : en;
  }

  bool _isDark(BuildContext context) =>
      Theme.of(context).brightness == Brightness.dark;

  Widget _portunHeader(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(left: 20, right: 16, top: 18),
      child: Row(children: [
        SvgPicture.asset('assets/icon.svg', width: 30, height: 30),
        const SizedBox(width: 10),
        Text('Portun',
            style: TextStyle(
                fontSize: 20,
                fontWeight: FontWeight.w700,
                letterSpacing: 0.3,
                color: Theme.of(context).textTheme.titleLarge?.color)),
      ]),
    );
  }

  Widget _portunIdCard(BuildContext context) {
    final line = _isDark(context) ? const Color(0xFF262D37) : const Color(0xFFE2DCCF);
    return Container(
      margin: const EdgeInsets.only(left: 12, right: 10, top: 6, bottom: 4),
      decoration: BoxDecoration(
        color: _isDark(context) ? const Color(0xFF0E1116) : Colors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: line),
      ),
      child: Column(children: [
        buildIDBoard(context),
        Divider(height: 1, indent: 14, endIndent: 14, color: line),
        buildPasswordBoard(context),
        _portunE2E(context),
      ]),
    );
  }

  Widget _portunE2E(BuildContext context) {
    // Verde puerto: #14B8A6 sobre obsidiana (7,6:1), #0F766E sobre blanco.
    final c = _isDark(context) ? const Color(0xFF14B8A6) : const Color(0xFF0F766E);
    return Padding(
      padding: const EdgeInsets.only(left: 14, right: 10, bottom: 12),
      child: Row(children: [
        Icon(Icons.lock_outline, size: 14, color: c),
        const SizedBox(width: 6),
        Expanded(
            child: Text(_pt('Cifrado de extremo a extremo', 'End-to-end encrypted'),
                style: TextStyle(fontSize: 12, color: c))),
      ]),
    );
  }

  Widget _portunTagline(BuildContext context, bool isOutgoingOnly) {
    return Padding(
      padding: EdgeInsets.fromLTRB(20, 8, 16, isOutgoingOnly ? 38 : 14),
      child: Align(
        alignment: Alignment.centerLeft,
        child: Text(
            _pt('Tus llaves. Tus servidores. Tu control.',
                'Your keys. Your servers. Your control.'),
            style: TextStyle(
                fontSize: 11.5,
                height: 1.35,
                color: _isDark(context)
                    ? const Color(0xFFA3ABB6)
                    : const Color(0xFF5B6472))),
      ),
    );
  }

  Widget _portunQrButton(BuildContext context) {
    final textColor = Theme.of(context).textTheme.titleLarge?.color;
    return InkWell(
      borderRadius: BorderRadius.circular(15),
      onTap: _portunShowQr,
      child: Tooltip(
        message: _pt('Código QR para conectar', 'QR code to connect'),
        child: Padding(
          padding: const EdgeInsets.all(5),
          child: Icon(Icons.qr_code_2, size: 20, color: textColor?.withOpacity(0.5)),
        ),
      ),
    );
  }

  // QR con el enlace al cliente web de la consola (el técnico lo escanea con el móvil); sin
  // consola configurada, solo el ID.
  void _portunShowQr() async {
    final id = gFFI.serverModel.serverId.text.replaceAll(' ', '');
    if (id.isEmpty) return;
    var api = (await bind.mainGetApiServer()).trim();
    while (api.endsWith('/')) {
      api = api.substring(0, api.length - 1);
    }
    final web = api.startsWith('http');
    final data = web
        ? '$api/web/index.html?${Uri(queryParameters: {'id': id}).query}'
        : id;
    gFFI.dialogManager.show((setState, close, context) => CustomAlertDialog(
          title: Text(_pt('Escanea para conectar', 'Scan to connect')),
          content: Column(mainAxisSize: MainAxisSize.min, children: [
            Container(
              color: Colors.white,
              padding: const EdgeInsets.all(12),
              child: QrImageView(
                data: data,
                version: QrVersions.auto,
                size: 200,
                backgroundColor: Colors.white,
                eyeStyle: const QrEyeStyle(
                    eyeShape: QrEyeShape.square, color: Color(0xFF0E1116)),
                dataModuleStyle: const QrDataModuleStyle(
                    dataModuleShape: QrDataModuleShape.square,
                    color: Color(0xFF0E1116)),
              ),
            ),
            const SizedBox(height: 10),
            SelectableText('ID $id',
                style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
            if (web)
              SizedBox(
                width: 240,
                child: Text(
                    _pt('Abre el cliente web de Portun con este ID. Quien lo escanee debe tener sesión en la consola.',
                        'Opens the Portun web client with this ID. Whoever scans it must be signed in to the console.'),
                    textAlign: TextAlign.center,
                    style: const TextStyle(fontSize: 12)),
              ).marginOnly(top: 6),
          ]),
          actions: [dialogButton('Close', onPressed: close)],
          onCancel: close,
          onSubmit: close,
        ));
  }

  buildRightPane(BuildContext context) {""",
     '_portunShowQr() async')

print('9. icono de bandeja con punto verde mientras hay alguien conectado (src/tray.rs)')
T = 'src/tray.rs'
once(T, """    let mut event_loop = EventLoopBuilder::new().build();
""",
     """    // Portun: icono con el punto verde (#14B8A6) mientras hay alguien conectado a este equipo.
    #[cfg(windows)]
    let portun_icon_connected = image::load_from_memory(include_bytes!("../res/tray-conectado.ico"))
        .ok()
        .and_then(|i| {
            let i = i.into_rgba8();
            let (w, h) = i.dimensions();
            tray_icon::Icon::from_rgba(i.into_raw(), w, h).ok()
        });

    let mut event_loop = EventLoopBuilder::new().build();
""",
     'portun_icon_connected = image::load_from_memory')
once(T, """                Data::ControlledSessionCount(count) => {
                    _tray_icon
                        .lock()
                        .unwrap()
                        .as_mut()
                        .map(|t| t.set_tooltip(Some(tooltip(count))));
                }""",
     """                Data::ControlledSessionCount(count) => {
                    if let Some(t) = _tray_icon.lock().unwrap().as_mut() {
                        let _ = t.set_tooltip(Some(tooltip(count)));
                        let next = if count > 0 {
                            portun_icon_connected.clone()
                        } else {
                            Some(icon.clone())
                        };
                        if next.is_some() {
                            let _ = t.set_icon(next);
                        }
                    }
                }""",
     'portun_icon_connected.clone()')

print('10. soporte rápido: el ejecutable «portun-qs-…» sin instalar solo recibe conexiones (src/core_main.rs)')
once('src/core_main.rs', """        crate::portable_service::client::set_quick_support(_is_quick_support);
    }""",
     """        crate::portable_service::client::set_quick_support(_is_quick_support);
        // Portun: el ejecutable de soporte rápido («-qs» en el nombre, sin instalar) muestra solo el ID
        // y la contraseña para recibir ayuda, sin la parte de conectarse a otros equipos.
        if !crate::platform::is_installed()
            && (std::env::args().any(|a| a == "--quick_support")
                || (args.is_empty() && is_quick_support_exe(&arg_exe)))
        {
            config::HARD_SETTINGS
                .write()
                .unwrap()
                .insert("conn-type".to_owned(), "incoming".to_owned());
        }
    }""",
     'Portun: el ejecutable de soporte rápido')

print('11. ajustes de la tarjeta y del soporte rápido')
# Los campos del ID y la contraseña heredaban el relleno de los cuadros de texto: dentro de la tarjeta, sin fondo.
once(H, """                        decoration: InputDecoration(
                          border: InputBorder.none,
                          contentPadding: EdgeInsets.only(top: 10, bottom: 10),
                        ),""",
     """                        decoration: InputDecoration(
                          border: InputBorder.none,
                          filled: false, // Portun: sin fondo dentro de la tarjeta
                          contentPadding: EdgeInsets.only(top: 10, bottom: 10),
                        ),""",
     'filled: false, // Portun: sin fondo dentro de la tarjeta\n                          contentPadding: EdgeInsets.only(top: 10')
once(H, """                            decoration: InputDecoration(
                              border: InputBorder.none,
                              contentPadding:
                                  EdgeInsets.only(top: 14, bottom: 10),
                            ),""",
     """                            decoration: InputDecoration(
                              border: InputBorder.none,
                              filled: false, // Portun: sin fondo dentro de la tarjeta
                              contentPadding:
                                  EdgeInsets.only(top: 14, bottom: 10),
                            ),""",
     'filled: false, // Portun: sin fondo dentro de la tarjeta\n                              contentPadding:\n')
# Con Portun instalado, el servicio no atiende a otro ejecutable y la ventana del soporte rápido se quedaría en
# «Generando…»: en ese caso abre el Portun instalado y termina.
once('src/core_main.rs', """        // Portun: el ejecutable de soporte rápido («-qs» en el nombre, sin instalar) muestra solo el ID""",
     """        // Portun: con Portun instalado, el soporte rápido abre el programa instalado (su servicio no atiende
        // a otro ejecutable).
        if crate::platform::is_installed()
            && args.is_empty()
            && (std::env::args().any(|a| a == "--quick_support") || is_quick_support_exe(&arg_exe))
        {
            let exe = crate::platform::windows::get_install_info().3;
            if std::path::Path::new(&exe).exists()
                && std::process::Command::new(&exe).spawn().is_ok()
            {
                return None;
            }
        }
        // Portun: el ejecutable de soporte rápido («-qs» en el nombre, sin instalar) muestra solo el ID""",
     'el soporte rápido abre el programa instalado')

print('12. ejecutable portable y de soporte rápido: ventanita de carga, datos del archivo y carpeta (libs/portable)')
# Imágenes de marca/portun/empaquetador.py (generadas desde la paleta; rótulo en Inter, licencia OFL).
for src, dst in (('portable-label.png', 'libs/portable/src/res/label.png'), ('portable-spin.gif', 'libs/portable/src/res/spin.gif')):
    shutil.copyfile(ASSETS / src, root / dst)
print('  copiados: label.png, spin.gif')
PU = 'libs/portable/src/ui.rs'
once(PU, 'const BG_COLOR: [u8; 3] = [90, 90, 120];', 'const BG_COLOR: [u8; 3] = [14, 17, 22]; // Portun: obsidiana', 'Portun: obsidiana')
once(PU, 'const BORDER_COLOR: [u8; 3] = [40, 40, 40];', 'const BORDER_COLOR: [u8; 3] = [38, 45, 55];', '[38, 45, 55]')
PC = 'libs/portable/Cargo.toml'
for old, new in (('description = "RustDesk Remote Desktop"', 'description = "Portun"'),
                 ('LegalCopyright = "Copyright © 2026 Purslane Tech Pte. Ltd. All rights reserved."',
                  'LegalCopyright = "Copyright (c) BITNET S.A.C. Originally forked from RustDesk (c) Purslane Tech Pte. Ltd. AGPL-3.0"'),
                 ('ProductName = "RustDesk"', 'ProductName = "Portun"'),
                 ('OriginalFilename = "rustdesk.exe"', 'OriginalFilename = "portun.exe"'),
                 ('FileDescription = "RustDesk Remote Desktop"', 'FileDescription = "Portun"')):
    once(PC, old, new, new)
# Carpeta donde se descomprime (%LOCALAPPDATA%\<nombre>): «portun» en lugar de «rustdesk», sin chocar con un RustDesk.
once('libs/portable/src/main.rs', """        .map(|stem| stem.trim().to_lowercase())
        .filter(|stem| !stem.is_empty())""",
     """        .map(|stem| stem.trim().to_lowercase())
        .map(|stem| if stem == "rustdesk" { "portun".to_owned() } else { stem }) // Portun
        .filter(|stem| !stem.is_empty())""",
     '"portun".to_owned() } else { stem }) // Portun')
