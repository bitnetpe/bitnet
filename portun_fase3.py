# Portun, fase 3: funciones nuevas sobre RustDesk 1.5.5.
# Lo ejecuta bitnet_patch.py (exec) con sus funciones rd/wr/once ya definidas. Idempotente.

print('13. texto en español o inglés para lo nuevo de Portun (flutter/lib/common.dart)')
once('flutter/lib/common.dart', """class MyTheme {
  MyTheme._();""",
     """/// Portun: textos propios (en español, o en inglés si la interfaz no está en español).
String portunT(String es, String en) {
  var l = bind.mainGetLocalOption(key: 'lang');
  if (l.isEmpty || l == 'default') {
    l = WidgetsBinding.instance.platformDispatcher.locale.languageCode; // también en web
  }
  return l.toLowerCase().startsWith('es') ? es : en;
}

class MyTheme {
  MyTheme._();""",
     'String portunT(String es, String en)')

print('14. arrastrar archivos a la pantalla remota (remote_page.dart, file_manager_page.dart)')
# Al soltar archivos sobre la sesión se abre (o se reutiliza) la ventana de transferencia de ese equipo con el
# token de la sesión, sin volver a pedir la contraseña, y esa ventana los sube a la carpeta remota abierta.
# El encargo pasa entre ventanas por una opción local con hora: si no se recoge en 2 minutos, se descarta.
RP = 'flutter/lib/desktop/pages/remote_page.dart'
once(RP, "import 'dart:async';\n", "import 'dart:async';\nimport 'dart:convert';\nimport 'package:desktop_drop/desktop_drop.dart';\n",
     "import 'package:desktop_drop/desktop_drop.dart';")
once(RP, "                  child: getBodyForDesktop(context))),",
     "                  child: _portunDropTarget(getBodyForDesktop(context)))),",
     '_portunDropTarget(getBodyForDesktop(context))')
once(RP, """  Widget buildBody(BuildContext context) {
    remoteToolbar(BuildContext context) => RemoteToolbar(""",
     """  // Portun: arrastrar archivos a la pantalla remota.
  final RxBool _portunDropping = false.obs;

  Widget _portunDropTarget(Widget child) {
    return DropTarget(
      onDragEntered: (_) => _portunDropping.value = true,
      onDragExited: (_) => _portunDropping.value = false,
      onDragDone: (detail) {
        _portunDropping.value = false;
        _portunSendDropped(detail.files
            .map((f) => f.path)
            .where((p) => p.isNotEmpty)
            .toList());
      },
      child: Stack(fit: StackFit.passthrough, children: [
        child,
        Positioned.fill(
          child: Obx(() => _portunDropping.value
              ? IgnorePointer(
                  child: Container(
                    color: const Color(0x990E1116),
                    alignment: Alignment.center,
                    child: Container(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 22, vertical: 14),
                      decoration: BoxDecoration(
                        color: const Color(0xFF161B22),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(
                            color: const Color(0xFFC8743A), width: 2),
                      ),
                      child: Row(mainAxisSize: MainAxisSize.min, children: [
                        const Icon(Icons.upload_file,
                            color: Color(0xFFC8743A), size: 22),
                        const SizedBox(width: 10),
                        Text(
                            portunT('Suelta para enviar al equipo remoto',
                                'Drop to send to the remote computer'),
                            style: const TextStyle(
                                color: Color(0xFFF4F1EA), fontSize: 15)),
                      ]),
                    ),
                  ),
                )
              : const SizedBox.shrink()),
        ),
      ]),
    );
  }

  void _portunSendDropped(List<String> paths) {
    if (paths.isEmpty) return;
    bind.mainSetLocalOption(
        key: 'portun-drop-${widget.id}',
        value: jsonEncode({
          't': DateTime.now().millisecondsSinceEpoch,
          'paths': paths,
        }));
    connect(context, widget.id,
        loginMethod: bind.sessionGetCommonSync(
                sessionId: _ffi.sessionId, key: 'login_method', param: '') ??
            '',
        isFileTransfer: true,
        connToken: bind.sessionGetConnToken(sessionId: _ffi.sessionId));
    showToast(portunT('Abriendo la transferencia de archivos…',
        'Opening file transfer…'));
  }

  Widget buildBody(BuildContext context) {
    remoteToolbar(BuildContext context) => RemoteToolbar(""",
     'void _portunSendDropped(List<String> paths)')

FM = 'flutter/lib/desktop/pages/file_manager_page.dart'
once(FM, "import 'dart:async';\n", "import 'dart:async';\nimport 'dart:convert';\n", "import 'dart:convert';")
once(FM, "  late FFI _ffi;\n", "  late FFI _ffi;\n  Timer? _portunDropTimer; // Portun: archivos soltados en la pantalla remota\n",
     'Timer? _portunDropTimer;')
once(FM, """    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {""",
     """    WidgetsBinding.instance.addObserver(this);
    _portunDropTimer = Timer.periodic(
        const Duration(seconds: 1), (_) => _portunCheckDrop());
  }

  // Portun: sube los archivos soltados sobre la sesión remota de este equipo a la carpeta remota abierta.
  void _portunCheckDrop() {
    final key = 'portun-drop-${widget.id}';
    final raw = bind.mainGetLocalOption(key: key);
    if (raw.isEmpty) return;
    final remoteDir = model.remoteController.directory.value.path;
    if (remoteDir.isEmpty) return; // aún conectando: se reintenta en un segundo
    bind.mainSetLocalOption(key: key, value: '');
    try {
      final m = jsonDecode(raw) as Map<String, dynamic>;
      final t = (m['t'] as num?)?.toInt() ?? 0;
      if (DateTime.now().millisecondsSinceEpoch - t > 120000) return;
      final items = SelectedItems(isLocal: false);
      var n = 0;
      for (final p in (m['paths'] as List).cast<String>()) {
        final isDir = FileSystemEntity.isDirectorySync(p);
        final f = File(p);
        if (!isDir && !f.existsSync()) continue;
        items.add(Entry()
          ..path = p
          ..name = p.split(RegExp(r'[\\\\/]')).last
          ..size = isDir ? 0 : f.lengthSync());
        n++;
      }
      if (n == 0) return;
      model.remoteController
          .sendFiles(items, model.localController.directoryData());
      showToast(portunT('Enviando $n elemento(s) a $remoteDir',
          'Sending $n item(s) to $remoteDir'));
    } catch (e) {
      debugPrint('portun-drop: $e');
    }
  }

  @override
  void dispose() {
    _portunDropTimer?.cancel();""",
     'void _portunCheckDrop()')
