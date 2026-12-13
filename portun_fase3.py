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
     'child: _portunDropTarget(')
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
  Future<void> _portunCheckDrop() async {
    final key = 'portun-drop-${widget.id}';
    final raw = bind.mainGetLocalOption(key: key);
    if (raw.isEmpty) return;
    var remoteDir = model.remoteController.directory.value.path;
    if (remoteDir.isEmpty) return; // aún conectando: se reintenta en un segundo
    bind.mainSetLocalOption(key: key, value: '');
    try {
      final m = jsonDecode(raw) as Map<String, dynamic>;
      final t = (m['t'] as num?)?.toInt() ?? 0;
      if (DateTime.now().millisecondsSinceEpoch - t > 120000) return;
      final items = SelectedItems(isLocal: true); // desde este equipo hacia el remoto
      var n = 0;
      for (final p in (m['paths'] as List).cast<String>()) {
        final isDir = FileSystemEntity.isDirectorySync(p);
        final f = File(p);
        if (!isDir && !f.existsSync()) continue;
        items.add(Entry()
          ..path = p
          ..name = p.split(RegExp(r'[\\\\/]')).last
          ..entryType = isDir ? 0 : 4
          ..size = isDir ? 0 : f.lengthSync());
        n++;
      }
      if (n == 0) return;
      // Al Escritorio del usuario remoto, salvo que el técnico ya haya entrado en otra carpeta.
      final rc = model.remoteController;
      final home = rc.homePath;
      String norm(String p) => PathUtil.posixContext
          .normalize(p.replaceAll('\\\\', '/'))
          .toLowerCase();
      if (home.isNotEmpty && norm(remoteDir) == norm(home)) {
        final desk = PathUtil.join(home, 'Desktop', rc.options.value.isWindows);
        if (await rc.openDirectory(desk)) {
          remoteDir = rc.directory.value.path;
        }
      }
      model.localController
          .sendFiles(items, model.remoteController.directoryData());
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
# Las ventanas de sesión (desktop_multi_window) solo registran unos pocos plugins: sin esto DropTarget no recibe
# nada en Windows, ni en la sesión remota ni en la ventana de transferencia.
FW = 'flutter/windows/runner/flutter_window.cpp'
once(FW, "#include <texture_rgba_renderer/texture_rgba_renderer_plugin_c_api.h>\n",
     "#include <texture_rgba_renderer/texture_rgba_renderer_plugin_c_api.h>\n#include <desktop_drop/desktop_drop_plugin.h>\n",
     '#include <desktop_drop/desktop_drop_plugin.h>')
once(FW, """    FlutterGpuTextureRendererPluginCApiRegisterWithRegistrar(
        registry->GetRegistrarForPlugin("FlutterGpuTextureRendererPluginCApi"));
  });""", """    FlutterGpuTextureRendererPluginCApiRegisterWithRegistrar(
        registry->GetRegistrarForPlugin("FlutterGpuTextureRendererPluginCApi"));
    // Portun: soltar archivos en las ventanas de sesión
    DesktopDropPluginRegisterWithRegistrar(
        registry->GetRegistrarForPlugin("DesktopDropPlugin"));
  });""", 'Portun: soltar archivos en las ventanas de sesión')

print('15. pizarra: el técnico dibuja sobre la pantalla del usuario (protocolo, servidor, capa transparente, ventana)')
# Protocolo: un campo nuevo en Misc con el trazo en JSON. Los clientes que no lo conocen lo ignoran.
once('libs/base/protos/message.proto', """    uint64 request_cursor_data = 39;
  }
}""", """    uint64 request_cursor_data = 39;
    // Portun: pizarra. JSON {"t":"s","id":n,"c":argb,"w":ancho,"p":[x,y,...]} (trazo completo hasta ahora,
    // en coordenadas de la pantalla remota) o {"t":"clear"}.
    string portun_draw = 100;
  }
}""", 'string portun_draw = 100;')
once('src/ui_session_interface.rs', """    pub fn send_chat(&self, text: String) {""",
     """    /// Portun: trazo de la pizarra (JSON) hacia el equipo remoto.
    pub fn portun_draw(&self, data: String) {
        let mut misc = Misc::new();
        misc.set_portun_draw(data);
        let mut msg_out = Message::new();
        msg_out.set_misc(misc);
        self.send(Data::Message(msg_out));
    }

    pub fn send_chat(&self, text: String) {""", 'pub fn portun_draw(&self, data: String)')
once('src/flutter_ffi.rs', """pub fn session_refresh(session_id: SessionID, display: usize) {""",
     """/// Portun: pizarra (ver message.proto, Misc.portun_draw).
pub fn session_portun_draw(session_id: SessionID, data: String) {
    if let Some(session) = sessions::get_session_by_session_id(&session_id) {
        session.portun_draw(data);
    }
}

pub fn session_refresh(session_id: SessionID, display: usize) {""", 'pub fn session_portun_draw(')
# Servidor: solo con permiso de teclado y ratón, y en Windows 10 o superior (como el puntero del técnico).
once('src/server/connection.rs', """                    Some(misc::Union::ChatMessage(c)) => {
                        self.send_to_cm(ipc::Data::ChatMessage { text: c.text });""",
     """                    #[cfg(target_os = "windows")]
                    Some(misc::Union::PortunDraw(d)) => {
                        if self.authed_conn_type() == Some(AuthConnType::Remote)
                            && self.peer_keyboard_enabled()
                            && crate::platform::windows::is_win_10_or_greater()
                        {
                            crate::whiteboard::portun_draw(self.inner.id, &d);
                        }
                    }
                    Some(misc::Union::ChatMessage(c)) => {
                        self.send_to_cm(ipc::Data::ChatMessage { text: c.text });""",
     'Some(misc::Union::PortunDraw(d)) =>')
once('src/server/connection.rs', """                use crate::whiteboard;
                whiteboard::unregister_whiteboard(whiteboard::get_key_cursor(self.0));""",
     """                use crate::whiteboard;
                whiteboard::unregister_whiteboard(whiteboard::get_key_draw(self.0)); // Portun: pizarra
                whiteboard::unregister_whiteboard(whiteboard::get_key_cursor(self.0));""",
     'whiteboard::get_key_draw(self.0)')
once('src/whiteboard/mod.rs', """    Cursor(Cursor),
    Clear,
    Exit,
}""", """    Cursor(Cursor),
    Clear,
    Exit,
    // Portun: pizarra
    Stroke(DrawStroke),
    ClearDraw,
}

/// Portun: un trazo de la pizarra; pts = [x0, y0, x1, y1, ...] en coordenadas de la pantalla.
#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct DrawStroke {
    pub id: u32,
    pub argb: u32,
    pub width: f32,
    pub pts: Vec<f32>,
}""", 'Stroke(DrawStroke),')
once('src/whiteboard/client.rs', "use super::{Cursor, CustomEvent};", "use super::{Cursor, CustomEvent, DrawStroke};", 'CustomEvent, DrawStroke}')
once('src/whiteboard/client.rs', """pub fn register_whiteboard(k: String) {""",
     """#[inline]
pub fn get_key_draw(conn_id: i32) -> String {
    format!("{}-draw", conn_id)
}

/// Portun: pizarra. `json` llega del técnico: {"t":"s","id":n,"c":argb,"w":ancho,"p":[x,y,...]} o {"t":"clear"}.
pub fn portun_draw(conn_id: i32, json: &str) {
    #[derive(serde_derive::Deserialize)]
    struct Msg {
        t: String,
        #[serde(default)]
        id: u32,
        #[serde(default)]
        c: u32,
        #[serde(default)]
        w: f32,
        #[serde(default)]
        p: Vec<f32>,
    }
    let Ok(m) = serde_json::from_str::<Msg>(json) else {
        return;
    };
    let evt = match m.t.as_str() {
        "s" if m.p.len() >= 2 && m.p.len() <= 8000 && m.p.len() % 2 == 0 => {
            CustomEvent::Stroke(DrawStroke {
                id: m.id,
                argb: m.c | 0xFF00_0000,
                width: if m.w.is_finite() { m.w.clamp(1.0, 20.0) } else { 5.0 },
                pts: m.p,
            })
        }
        "clear" => CustomEvent::ClearDraw,
        _ => return,
    };
    let k = get_key_draw(conn_id);
    if !CONNS.read().unwrap().contains_key(&k) {
        if matches!(evt, CustomEvent::ClearDraw) {
            return;
        }
        register_whiteboard(k.clone());
    }
    update_whiteboard(k, evt);
}

pub fn register_whiteboard(k: String) {""", 'pub fn portun_draw(conn_id: i32, json: &str)')
# Capa transparente (Windows): guarda los trazos por conexión y los dibuja; se quitan con «clear» o al cerrar.
W = 'src/whiteboard/windows.rs'
once(W, """    Cursor, CustomEvent,
};""", """    Cursor, CustomEvent, DrawStroke,
};""", 'Cursor, CustomEvent, DrawStroke,')
once(W, """    let mut final_size = None;
    if let Ok((x, y, w, h)) = super::server::get_displays_rect() {
        if w > 0 && h > 0 {""", """    let mut final_size = None;
    let mut origin = (0f32, 0f32); // Portun: los trazos llegan en coordenadas de pantalla
    if let Ok((x, y, w, h)) = super::server::get_displays_rect() {
        origin = (x as f32, y as f32);
        if w > 0 && h > 0 {""", 'let mut origin = (0f32, 0f32);')
once(W, """    let mut last_cursors: HashMap<String, Cursor> = HashMap::new();""",
     """    let mut last_cursors: HashMap<String, Cursor> = HashMap::new();
    let mut strokes: HashMap<String, std::collections::BTreeMap<u32, DrawStroke>> = HashMap::new();""",
     'let mut strokes: HashMap<String, std::collections::BTreeMap<u32, DrawStroke>>')
once(W, """                for cursor in last_cursors.values() {""",
     """                // Portun: pizarra
                for set in strokes.values() {
                    for s in set.values() {
                        let mut pb = PathBuilder::new();
                        let mut it = s.pts.chunks_exact(2);
                        if let Some(p0) = it.next() {
                            pb.move_to(p0[0] - origin.0, p0[1] - origin.1);
                            let mut n = 0;
                            for p in it {
                                pb.line_to(p[0] - origin.0, p[1] - origin.1);
                                n += 1;
                            }
                            if n == 0 {
                                pb.line_to(p0[0] - origin.0 + 0.5, p0[1] - origin.1);
                            }
                        }
                        if let Some(path) = pb.finish() {
                            let rgba = super::argb_to_rgba(s.argb);
                            let mut paint = Paint::default();
                            // Note: The real color is bgra here.
                            paint.set_color_rgba8(rgba.2, rgba.1, rgba.0, rgba.3);
                            paint.anti_alias = true;
                            let mut st = Stroke::default();
                            st.width = s.width;
                            st.line_cap = tiny_skia::LineCap::Round;
                            st.line_join = tiny_skia::LineJoin::Round;
                            pixmap.stroke_path(&path, &paint, &st, Transform::identity(), None);
                        }
                    }
                }

                for cursor in last_cursors.values() {""", '// Portun: pizarra\n                for set in strokes.values()')
once(W, """                CustomEvent::Exit => {
                    *control_flow = ControlFlow::Exit;
                }
                _ => {}
            },""", """                CustomEvent::Exit => {
                    *control_flow = ControlFlow::Exit;
                }
                CustomEvent::Stroke(s) => {
                    strokes.entry(k).or_default().insert(s.id, s);
                }
                CustomEvent::ClearDraw | CustomEvent::Clear => {
                    strokes.remove(&k);
                }
            },""", 'CustomEvent::Stroke(s) =>')

# Ventana del técnico: barra de la pizarra (abajo a la izquierda), trazo local inmediato y envío cada 50 ms.
once(RP, "                  child: _portunDropTarget(getBodyForDesktop(context)))),",
     "                  child: _portunDropTarget(_portunBoard(getBodyForDesktop(context))))),",
     '_portunDropTarget(_portunBoard(getBodyForDesktop(context)))')
once(RP, """  void _portunSendDropped(List<String> paths) {""",
     r"""  // Portun: pizarra. El técnico dibuja sobre la pantalla del usuario; se borra al salir de la pizarra
  // o al cerrar la sesión. Mientras está activa, el ratón dibuja y no controla el equipo.
  final RxBool _portunBoardOn = false.obs;
  final RxInt _portunColor = 0xFFF28C28.obs;
  final RxInt _portunRepaint = 0.obs;
  final List<List<Offset>> _portunLocal = []; // trazo visto al instante, antes de que llegue el vídeo
  List<double> _portunPts = [];
  int _portunStrokeId = 0;
  bool _portunDown = false;
  DateTime _portunLastSend = DateTime.fromMillisecondsSinceEpoch(0);

  void _portunSend(Map<String, dynamic> m) =>
      bind.sessionPortunDraw(sessionId: _ffi.sessionId, data: jsonEncode(m));

  void _portunSendStroke({bool force = false}) {
    final now = DateTime.now();
    if (_portunPts.length < 2) return;
    if (!force && now.difference(_portunLastSend).inMilliseconds < 50) return;
    _portunLastSend = now;
    _portunSend({
      't': 's',
      'id': _portunStrokeId,
      'c': _portunColor.value,
      'w': 5,
      'p': _portunPts,
    });
  }

  void _portunAddPoint(PointerEvent e) {
    if (_portunPts.length >= 8000) return;
    final p = _ffi.inputModel.handlePointerDevicePos(kPointerEventKindMouse,
        e.position.dx, e.position.dy, false, kMouseEventTypeDefault);
    if (p == null) return;
    _portunPts
      ..add(p.x.toDouble().roundToDouble())
      ..add(p.y.toDouble().roundToDouble());
    if (_portunLocal.isNotEmpty) _portunLocal.last.add(e.localPosition);
    _portunRepaint.value++;
  }

  void _portunClear() {
    _portunSend({'t': 'clear'});
    _portunLocal.clear();
    _portunRepaint.value++;
  }

  void _portunSetBoard(bool on) {
    _portunBoardOn.value = on;
    if (!on) _portunClear();
  }

  Widget _portunBoard(Widget child) {
    return Stack(fit: StackFit.passthrough, children: [
      child,
      Positioned.fill(
        child: Obx(() {
          if (!_portunBoardOn.value) return const SizedBox.shrink();
          _portunRepaint.value; // repinta el trazo local
          return MouseRegion(
            cursor: SystemMouseCursors.precise,
            child: Listener(
              behavior: HitTestBehavior.opaque,
              onPointerDown: (e) {
                if (e.buttons != 1) return; // solo botón principal
                _portunDown = true;
                _portunStrokeId++;
                _portunPts = [];
                _portunLocal.add([]);
                _portunAddPoint(e);
              },
              onPointerMove: (e) {
                if (!_portunDown) return;
                _portunAddPoint(e);
                _portunSendStroke();
              },
              onPointerUp: (e) {
                if (!_portunDown) return;
                _portunDown = false;
                _portunSendStroke(force: true);
                final done = _portunLocal.isNotEmpty ? _portunLocal.last : null;
                Future.delayed(const Duration(milliseconds: 1500), () {
                  if (done != null && _portunLocal.remove(done)) {
                    _portunRepaint.value++;
                  }
                });
              },
              child: CustomPaint(
                painter: _PortunInkPainter(
                    List.of(_portunLocal), Color(_portunColor.value)),
                size: Size.infinite,
              ),
            ),
          );
        }),
      ),
      Positioned(left: 12, bottom: 12, child: _portunBoardBar()),
    ]);
  }

  Widget _portunBoardBar() {
    Widget btn(IconData icon, String tip, VoidCallback onTap, {Color? color}) =>
        Tooltip(
          message: tip,
          child: InkWell(
            onTap: onTap,
            borderRadius: BorderRadius.circular(16),
            child: Padding(
              padding: const EdgeInsets.all(6),
              child: Icon(icon, size: 18, color: color ?? const Color(0xFFF4F1EA)),
            ),
          ),
        );
    return Obx(() {
      final on = _portunBoardOn.value;
      final sel = _portunColor.value;
      return Container(
        padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
        decoration: BoxDecoration(
          color: const Color(0xE6161B22),
          borderRadius: BorderRadius.circular(18),
          border: Border.all(
              color: on ? const Color(0xFFC8743A) : const Color(0xFF262D37)),
        ),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          btn(
              Icons.draw_outlined,
              on
                  ? portunT('Salir de la pizarra (borra los trazos)',
                      'Leave the whiteboard (clears the drawings)')
                  : portunT('Pizarra: dibujar sobre la pantalla del usuario',
                      "Whiteboard: draw on the user's screen"),
              () => _portunSetBoard(!on),
              color: on ? const Color(0xFFC8743A) : null),
          if (on) ...[
            for (final c in const [0xFFF28C28, 0xFFE5484D, 0xFF14B8A6])
              InkWell(
                onTap: () => _portunColor.value = c,
                child: Container(
                  width: 16,
                  height: 16,
                  margin: const EdgeInsets.symmetric(horizontal: 4),
                  decoration: BoxDecoration(
                    color: Color(c),
                    shape: BoxShape.circle,
                    border: Border.all(
                        color: sel == c ? Colors.white : Colors.transparent,
                        width: 2),
                  ),
                ),
              ),
            btn(Icons.delete_sweep_outlined,
                portunT('Borrar los trazos', 'Clear the drawings'), _portunClear),
          ],
        ]),
      );
    });
  }

  void _portunSendDropped(List<String> paths) {""", 'Widget _portunBoardBar()')
s_rp = rd(RP)
if 'class _PortunInkPainter' in s_rp: print(f'  ya aplicado: {RP} (pincel)')
else:
    wr(RP, s_rp.rstrip('\n') + """

/// Portun: trazos de la pizarra en la ventana del técnico (hasta que llegan por el vídeo).
class _PortunInkPainter extends CustomPainter {
  final List<List<Offset>> strokes;
  final Color color;
  _PortunInkPainter(this.strokes, this.color);

  @override
  void paint(Canvas canvas, Size size) {
    final p = Paint()
      ..color = color
      ..strokeWidth = 3
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round
      ..style = PaintingStyle.stroke;
    for (final s in strokes) {
      if (s.isEmpty) continue;
      final path = Path()..moveTo(s.first.dx, s.first.dy);
      for (final o in s.skip(1)) {
        path.lineTo(o.dx, o.dy);
      }
      if (s.length == 1) path.lineTo(s.first.dx + 0.5, s.first.dy);
      canvas.drawPath(path, p);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => true;
}
"""); print(f'  cambiado: {RP} (pincel)')

print('16. grabaciones: rótulo «REC» sobre la pantalla remota (queda dentro del vídeo) y registro .json junto al archivo')
# Mientras el técnico graba, el equipo remoto pinta en la capa transparente «REC · Grabado por <técnico> ·
# fecha · Portun». La capa sale en la imagen capturada, así que el rótulo queda en el vídeo sin recodificar,
# y el usuario ve que lo están grabando.
once('src/server/connection.rs', """                    Some(misc::Union::ClientRecordStatus(status)) => video_service::VIDEO_QOS
                        .lock()
                        .unwrap()
                        .user_record(self.inner.id(), status),""",
     """                    Some(misc::Union::ClientRecordStatus(status)) => {
                        // Portun: rótulo de grabación sobre la pantalla (queda dentro del vídeo).
                        #[cfg(target_os = "windows")]
                        if self.authed_conn_type() == Some(AuthConnType::Remote)
                            && crate::platform::windows::is_win_10_or_greater()
                        {
                            crate::whiteboard::portun_recording(self.inner.id, &self.lr.my_name, status);
                        }
                        video_service::VIDEO_QOS
                            .lock()
                            .unwrap()
                            .user_record(self.inner.id(), status)
                    }""",
     'crate::whiteboard::portun_recording(self.inner.id')
once('src/server/connection.rs', """                whiteboard::unregister_whiteboard(whiteboard::get_key_draw(self.0)); // Portun: pizarra""",
     """                whiteboard::unregister_whiteboard(whiteboard::get_key_draw(self.0)); // Portun: pizarra
                whiteboard::unregister_whiteboard(whiteboard::get_key_rec(self.0)); // Portun: rótulo de grabación""",
     'whiteboard::get_key_rec(self.0)')
once('src/whiteboard/mod.rs', """    Stroke(DrawStroke),
    ClearDraw,
}""", """    Stroke(DrawStroke),
    ClearDraw,
    // Portun: rótulo fijo (grabación en curso)
    Label(String),
}""", 'Label(String),')
once('src/whiteboard/client.rs', """pub fn register_whiteboard(k: String) {""",
     """#[inline]
pub fn get_key_rec(conn_id: i32) -> String {
    format!("{}-rec", conn_id)
}

/// Portun: rótulo «REC» mientras el técnico graba. Se reenvía cada 2 s mientras dure (la capa puede tardar
/// en arrancar o reiniciarse) y se quita al parar o al cerrar la sesión.
pub fn portun_recording(conn_id: i32, name: &str, on: bool) {
    let k = get_key_rec(conn_id);
    if !on {
        unregister_whiteboard(k);
        return;
    }
    let name: String = name.chars().filter(|c| !c.is_control()).take(40).collect();
    let text = format!(
        "REC · Grabado por {} · {} · Portun",
        if name.trim().is_empty() { "el técnico" } else { name.trim() },
        hbb_common::chrono::Local::now().format("%Y-%m-%d %H:%M")
    );
    let already = CONNS.read().unwrap().contains_key(&k);
    register_whiteboard(k.clone());
    if already {
        return; // ya hay un hilo reenviando el rótulo
    }
    std::thread::spawn(move || {
        while CONNS.read().unwrap().contains_key(&k) {
            update_whiteboard(k.clone(), CustomEvent::Label(text.clone()));
            std::thread::sleep(std::time::Duration::from_secs(2));
        }
    });
}

pub fn register_whiteboard(k: String) {""", 'pub fn portun_recording(conn_id: i32, name: &str, on: bool)')
once(W, """    let mut strokes: HashMap<String, std::collections::BTreeMap<u32, DrawStroke>> = HashMap::new();""",
     """    let mut strokes: HashMap<String, std::collections::BTreeMap<u32, DrawStroke>> = HashMap::new();
    let mut labels: std::collections::BTreeMap<String, String> = Default::default(); // Portun: grabación""",
     'let mut labels: std::collections::BTreeMap<String, String>')
once(W, """                for cursor in last_cursors.values() {""",
     """                // Portun: rótulos de grabación, abajo a la izquierda (encima de la barra de tareas)
                if !labels.is_empty() {
                    // Marco rojo y punto rojo: se ven aunque no cargue ninguna fuente. (El color real es bgra.)
                    let mut red = Paint::default();
                    red.set_color_rgba8(40, 40, 220, 255);
                    red.anti_alias = true;
                    let (w, h) = (width.get() as f32, height.get() as f32);
                    if let Some(rect) = tiny_skia::Rect::from_xywh(2.0, 2.0, w - 4.0, h - 4.0) {
                        let path = PathBuilder::from_rect(rect);
                        let mut st = Stroke::default();
                        st.width = 4.0;
                        pixmap.stroke_path(&path, &red, &st, Transform::identity(), None);
                    }
                    let mut pb = PathBuilder::new();
                    pb.push_circle(w - 28.0, 28.0, 9.0);
                    if let Some(path) = pb.finish() {
                        pixmap.fill_path(&path, &red, FillRule::Winding, Transform::identity(), None);
                    }
                }
                if let Some(face) = face.as_ref() {
                    let mut paint = Paint::default();
                    paint.set_color_rgba8(0, 0, 0, 255);
                    for (i, text) in labels.values().enumerate() {
                        draw_text(
                            &mut pixmap,
                            face,
                            text,
                            16.0,
                            height.get() as f32 - 64.0 - 26.0 * i as f32,
                            &paint,
                            16.0f32,
                        );
                    }
                }

                for cursor in last_cursors.values() {""", '// Portun: rótulos de grabación')
once(W, """                CustomEvent::ClearDraw | CustomEvent::Clear => {
                    strokes.remove(&k);
                }""", """                CustomEvent::ClearDraw => {
                    strokes.remove(&k);
                }
                CustomEvent::Clear => {
                    strokes.remove(&k);
                    labels.remove(&k);
                }
                CustomEvent::Label(text) => {
                    labels.insert(k, text);
                }""", 'CustomEvent::Label(text) =>')

# Registro junto a cada grabación guardada: <archivo>.json con equipo, inicio, fin, duración y huella SHA-256.
R = 'libs/scrap/src/common/record.rs'
once(R, """#[derive(Debug, Clone)]
pub struct RecorderContext {""", """/// Portun: registro de la grabación (<archivo>.json): equipo, sentido, inicio, fin, duración y huella SHA-256
/// del vídeo, para poder comprobar más tarde que no se ha tocado.
fn portun_record_log(ctx: &RecorderContext, ctx2: &RecorderContext2, start: Instant) {
    use hbb_common::sha2::{Digest, Sha256};
    let secs = start.elapsed().as_secs();
    let end = chrono::Local::now();
    let begin = end - chrono::Duration::seconds(secs as i64);
    let sha256 = std::fs::File::open(&ctx2.filename)
        .and_then(|mut f| {
            let mut h = Sha256::new();
            io::copy(&mut f, &mut h)?;
            Ok(h.finalize().iter().map(|b| format!("{:02x}", b)).collect::<String>())
        })
        .unwrap_or_default();
    let log = hbb_common::serde_json::json!({
        "app": "Portun",
        "sentido": if ctx.server { "entrante" } else { "saliente" },
        "equipo": ctx.id,
        "pantalla": ctx.display_idx,
        "usuario_windows": std::env::var("USERNAME").unwrap_or_default(),
        "archivo": PathBuf::from(&ctx2.filename).file_name().map(|s| s.to_string_lossy().to_string()).unwrap_or_default(),
        "inicio": begin.to_rfc3339(),
        "fin": end.to_rfc3339(),
        "duracion_s": secs,
        "sha256": sha256,
    });
    if let Ok(s) = hbb_common::serde_json::to_string_pretty(&log) {
        std::fs::write(format!("{}.json", ctx2.filename), s).ok();
    }
}

#[derive(Debug, Clone)]
pub struct RecorderContext {""", 'fn portun_record_log(')
once(R, """        let _ = std::mem::replace(&mut self.webm, None).map_or(false, |webm| webm.finalize(None));
        let mut state = RecordState::WriteTail;
        if !self.written || self.start.elapsed().as_secs() < MIN_SECS {
            std::fs::remove_file(&self.ctx2.filename).ok();
            state = RecordState::RemoveFile;
        }""", """        let _ = std::mem::replace(&mut self.webm, None).map_or(false, |webm| webm.finalize(None));
        let mut state = RecordState::WriteTail;
        if !self.written || self.start.elapsed().as_secs() < MIN_SECS {
            std::fs::remove_file(&self.ctx2.filename).ok();
            state = RecordState::RemoveFile;
        } else {
            portun_record_log(&self.ctx, &self.ctx2, self.start); // Portun
        }""", 'portun_record_log(&self.ctx, &self.ctx2, self.start); // Portun\n        }\n        self.ctx.tx.as_ref().map(|tx| tx.send(state));\n    }\n}\n\n#[cfg(feature = "hwcodec")]\nstruct')
once(R, """            self.muxer = None;
            std::fs::remove_file(&self.ctx2.filename).ok();
            state = RecordState::RemoveFile;
        }""", """            self.muxer = None;
            std::fs::remove_file(&self.ctx2.filename).ok();
            state = RecordState::RemoveFile;
        } else {
            self.muxer = None; // Portun: cerrar el archivo antes de calcular su huella
            portun_record_log(&self.ctx, &self.ctx2, self.start);
        }""", 'self.muxer = None; // Portun: cerrar el archivo')
