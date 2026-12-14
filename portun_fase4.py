# Portun, fase 4: copiloto de IA en el programa (las llamadas a la IA las hace siempre la consola).
# Lo ejecuta bitnet_patch.py (exec) con sus funciones rd/wr/once ya definidas. Idempotente.

print('17. terminal asistida: botón «Copiloto IA» en la ventana de terminal (terminal_page.dart)')
# El técnico describe la tarea; la consola (con su sesión de Portun) devuelve primero el texto exacto que mandará a la IA
# y, si lo confirma, una propuesta de comando con su riesgo. El comando nunca se ejecuta solo: se copia o se escribe en
# la terminal sin Enter (solo si es de una línea). Sin sesión iniciada en la consola, el botón no aparece.
TERMINAL_AI = r"""// Portun: terminal asistida. La IA la llama la consola; aquí no hay claves ni se ejecuta nada solo.
import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_hbb/common.dart';
import 'package:flutter_hbb/models/platform_model.dart';
import 'package:flutter_hbb/models/terminal_model.dart';
import '../../utils/http_service.dart' as http;

/// Solo con sesión de técnico en la consola (sin ella el servidor no responde).
bool portunAiAvailable() =>
    bind.mainGetLocalOption(key: 'access_token').isNotEmpty;

Future<void> portunShowTerminalAi(
    BuildContext context, String peerId, TerminalModel model) {
  return showDialog(
      context: context,
      builder: (_) => _PortunTerminalAi(peerId: peerId, model: model));
}

class _PortunTerminalAi extends StatefulWidget {
  final String peerId;
  final TerminalModel model;
  const _PortunTerminalAi({required this.peerId, required this.model});
  @override
  State<_PortunTerminalAi> createState() => _PortunTerminalAiState();
}

class _PortunTerminalAiState extends State<_PortunTerminalAi> {
  final _task = TextEditingController();
  bool _withOutput = true;
  bool _busy = false;
  String? _error;
  Map<String, dynamic>? _draft;
  Map<String, dynamic>? _suggestion;
  String _sentTask = '';
  String _sentOutput = '';

  String get _id =>
      widget.peerId.split('@').first.replaceAll(RegExp(r'\D'), '');

  String _recentOutput() {
    final lines = widget.model.terminal.buffer
        .getText()
        .split('\n')
        .map((l) => l.trimRight())
        .toList();
    while (lines.isNotEmpty && lines.last.isEmpty) {
      lines.removeLast();
    }
    final s = lines.sublist(lines.length > 40 ? lines.length - 40 : 0).join('\n');
    return s.length > 7000 ? s.substring(s.length - 7000) : s;
  }

  Future<Map<String, dynamic>?> _post(Map<String, dynamic> body) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final url = await bind.mainGetApiServer();
      final r = await http.post(Uri.parse('$url/api/portun_ai/terminal'),
          headers: {...getHttpHeaders(), 'Content-Type': 'application/json'},
          body: jsonEncode(body));
      final data = jsonDecode(decode_http_response(r));
      if (r.statusCode != 200 || data is! Map || data['error'] != null) {
        _error = (data is Map ? data['error'] : null)?.toString() ??
            'HTTP ${r.statusCode}';
        return null;
      }
      return Map<String, dynamic>.from(data);
    } catch (e) {
      _error = portunT('No se pudo contactar con la consola: $e',
          'Could not reach the console: $e');
      return null;
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _prepare() async {
    final task = _task.text.trim();
    if (task.isEmpty) {
      setState(() => _error = portunT(
          'Describa qué quiere hacer.', 'Describe what you want to do.'));
      return;
    }
    final output = _withOutput ? _recentOutput() : '';
    _suggestion = null;
    final d = await _post({'id': _id, 'task': task, 'output': output});
    if (d != null && mounted) {
      setState(() {
        _draft = Map<String, dynamic>.from(d['draft']);
        _sentTask = task;
        _sentOutput = output;
      });
    }
  }

  Future<void> _send() async {
    final d = await _post({
      'id': _id,
      'task': _sentTask,
      'output': _sentOutput,
      'hash': _draft!['hash']
    });
    if (d != null && mounted) {
      setState(() => _suggestion = Map<String, dynamic>.from(d['suggestion']));
    }
  }

  Widget _box(String text, {double maxHeight = 180}) => Container(
        width: double.infinity,
        constraints: BoxConstraints(maxHeight: maxHeight),
        padding: const EdgeInsets.all(8),
        decoration: BoxDecoration(
            border: Border.all(color: Theme.of(context).dividerColor),
            borderRadius: BorderRadius.circular(6)),
        child: SingleChildScrollView(
            child: SelectableText(text,
                style: const TextStyle(fontFamily: 'monospace', fontSize: 12))),
      );

  @override
  Widget build(BuildContext context) {
    final s = _suggestion;
    final cmd = (s?['command'] ?? '').toString();
    final risk = (s?['risk'] ?? '').toString();
    final riskColor = risk == 'lectura'
        ? Colors.green
        : risk == 'peligroso'
            ? Colors.red
            : Colors.orange;
    final riskText = risk == 'lectura'
        ? portunT('Solo consulta', 'Read only')
        : risk == 'peligroso'
            ? portunT('Peligroso: revíselo con calma', 'Dangerous: review it carefully')
            : portunT('Cambia algo en el equipo', 'Changes something on the device');
    final warnings = ((s?['warnings'] as List?) ?? []).join(' ');
    return AlertDialog(
      title: Row(children: [
        const Icon(Icons.auto_awesome, size: 20),
        const SizedBox(width: 8),
        Text(portunT('Copiloto IA', 'AI copilot')),
      ]),
      content: SizedBox(
        width: 560,
        child: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(portunT(
                  'Describa lo que quiere hacer y la IA propondrá un comando de PowerShell. No se ejecuta nada solo.',
                  'Describe what you want to do and the AI will suggest a PowerShell command. Nothing runs on its own.')),
              const SizedBox(height: 8),
              TextField(
                controller: _task,
                maxLines: 3,
                maxLength: 2000,
                autofocus: true,
                decoration: InputDecoration(
                    labelText: portunT('Qué quiere hacer', 'What do you want to do')),
              ),
              CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                controlAffinity: ListTileControlAffinity.leading,
                value: _withOutput,
                onChanged: (v) => setState(() => _withOutput = v ?? false),
                title: Text(portunT(
                    'Incluir las últimas 40 líneas de la terminal',
                    'Include the last 40 terminal lines')),
              ),
              if (_draft != null) ...[
                Text(portunT(
                    'Esto es exactamente lo que se enviará a ${_draft!['provider']} (${_draft!['model']}):',
                    'This is exactly what will be sent to ${_draft!['provider']} (${_draft!['model']}):')),
                const SizedBox(height: 4),
                _box(_draft!['text'].toString()),
                const SizedBox(height: 8),
              ],
              if (_error != null)
                Text(_error!, style: const TextStyle(color: Colors.red)),
              if (s != null) ...[
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                      color: riskColor.withOpacity(0.15),
                      borderRadius: BorderRadius.circular(6)),
                  child: Text(
                      warnings.isEmpty ? riskText : '$riskText. $warnings',
                      style: TextStyle(color: riskColor)),
                ),
                const SizedBox(height: 8),
                if (cmd.isNotEmpty) _box(cmd, maxHeight: 140),
                if (cmd.isEmpty)
                  Text(portunT('La IA no propuso ningún comando.',
                      'The AI did not suggest any command.')),
                const SizedBox(height: 8),
                SelectableText((s['explanation'] ?? '').toString()),
                const SizedBox(height: 8),
                Text(
                    portunT(
                        'Generado por IA: léalo entero antes de ejecutarlo.',
                        'AI generated: read it fully before running it.'),
                    style: Theme.of(context).textTheme.bodySmall),
              ],
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
            onPressed: () => Navigator.of(context).pop(),
            child: Text(portunT('Cerrar', 'Close'))),
        if (s != null && cmd.isNotEmpty)
          TextButton(
              onPressed: () =>
                  Clipboard.setData(ClipboardData(text: cmd)),
              child: Text(portunT('Copiar', 'Copy'))),
        if (s != null && cmd.isNotEmpty && !cmd.trim().contains('\n'))
          TextButton(
              onPressed: () {
                widget.model.pasteText(cmd.trim()); // sin Enter
                Navigator.of(context).pop();
              },
              child: Text(portunT('Escribir en la terminal (sin Enter)',
                  'Type into terminal (no Enter)'))),
        TextButton(
            onPressed: _busy ? null : _prepare,
            child: Text(_draft == null
                ? portunT('Preparar', 'Prepare')
                : portunT('Preparar de nuevo', 'Prepare again'))),
        if (_draft != null && s == null)
          ElevatedButton(
              onPressed: _busy ? null : _send,
              child: Text(portunT('Enviar a la IA', 'Send to AI'))),
      ],
    );
  }
}
"""
TA = 'flutter/lib/desktop/widgets/portun_terminal_ai.dart'
if ((rd(TA) if (root / TA).exists() else '') != TERMINAL_AI.lstrip('\n')):
    wr(TA, TERMINAL_AI.lstrip('\n')); print(f'  escrito: {TA}')
else:
    print(f'  ya aplicado: {TA}')

TP = 'flutter/lib/desktop/pages/terminal_page.dart'
once(TP, "import 'terminal_connection_manager.dart';\n",
     "import 'terminal_connection_manager.dart';\nimport '../widgets/portun_terminal_ai.dart';\n",
     "import '../widgets/portun_terminal_ai.dart';")
once(TP, """      body: LayoutBuilder(
        builder: (context, constraints) {
          final heightPx = constraints.maxHeight;""",
     """      body: Stack(children: [LayoutBuilder(
        builder: (context, constraints) {
          final heightPx = constraints.maxHeight;""",
     'body: Stack(children: [LayoutBuilder(')
once(TP, """        },
      ),
    );
  }

  @override
  bool get wantKeepAlive => true;""",
     """        },
      ),
      // Portun: terminal asistida por IA (a través de la consola)
      if (portunAiAvailable())
        Positioned(
          top: 6,
          right: 18,
          child: Tooltip(
            message: portunT('Copiloto IA: proponer un comando', 'AI copilot: suggest a command'),
            child: TextButton.icon(
              onPressed: () => portunShowTerminalAi(context, widget.id, _terminalModel),
              icon: const Icon(Icons.auto_awesome, size: 16),
              label: Text(portunT('Copiloto IA', 'AI copilot')),
            ),
          ),
        ),
      ]),
    );
  }

  @override
  bool get wantKeepAlive => true;""",
     'portunShowTerminalAi(context, widget.id, _terminalModel)')

print('18. traducción del chat (lado del técnico): «Traducir» en los mensajes recibidos y antes de enviar (chat_page.dart)')
# Solo en la ventana del técnico (no en la del usuario del equipo) y con sesión en la consola.
# Lo que se manda es el propio mensaje que se ve; la consola tapa contraseñas y correos y registra cada traducción.
CHAT_AI = r"""// Portun: traducción del chat con la IA de la consola (el programa no guarda claves).
import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_hbb/common.dart';
import 'package:flutter_hbb/models/chat_model.dart';
import 'package:flutter_hbb/models/platform_model.dart';
import '../../utils/http_service.dart' as http;

const portunChatLangs = {
  'es': 'Español', 'en': 'English', 'pt': 'Português', 'fr': 'Français', 'de': 'Deutsch', 'it': 'Italiano',
  'zh': '中文', 'ja': '日本語', 'ko': '한국어', 'ru': 'Русский', 'qu': 'Runasimi',
};

/// Lado del técnico y con sesión en la consola.
bool portunChatAi(ChatModel m) =>
    !m.isConnManager && bind.mainGetLocalOption(key: 'access_token').isNotEmpty;

String portunMyLang() {
  var l = bind.mainGetLocalOption(key: 'lang');
  if (l.isEmpty || l == 'default') {
    l = WidgetsBinding.instance.platformDispatcher.locale.languageCode;
  }
  l = l.toLowerCase().split(RegExp('[-_]')).first;
  return portunChatLangs.containsKey(l) ? l : 'en';
}

Future<String> portunTranslate(String peerId, String text, String to) async {
  final id = peerId.split('@').first.replaceAll(RegExp(r'\D'), '');
  final url = await bind.mainGetApiServer();
  final r = await http.post(Uri.parse('$url/api/portun_ai/translate'),
      headers: {...getHttpHeaders(), 'Content-Type': 'application/json'},
      body: jsonEncode({'id': id, 'text': text, 'to': to}));
  final data = jsonDecode(decode_http_response(r));
  if (r.statusCode != 200 || data is! Map || data['text'] == null) {
    throw (data is Map ? data['error'] : null)?.toString() ?? 'HTTP ${r.statusCode}';
  }
  return data['text'].toString();
}

/// «Traducir» debajo de un mensaje recibido.
class PortunTranslatable extends StatefulWidget {
  final String peerId;
  final String text;
  const PortunTranslatable({super.key, required this.peerId, required this.text});
  @override
  State<PortunTranslatable> createState() => _PortunTranslatableState();
}

class _PortunTranslatableState extends State<PortunTranslatable> {
  String? _tr;
  String? _err;
  bool _busy = false;
  bool _shown = false;

  Future<void> _tap() async {
    if (_tr != null) return setState(() => _shown = !_shown);
    setState(() { _busy = true; _err = null; });
    try {
      _tr = await portunTranslate(widget.peerId, widget.text, portunMyLang());
      _shown = true;
    } catch (e) {
      _err = e.toString();
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    const small = TextStyle(color: Colors.white70, fontSize: 10, decoration: TextDecoration.underline, decorationColor: Colors.white70);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      if (_shown && _tr != null)
        Padding(
          padding: const EdgeInsets.only(top: 4),
          child: Text(_tr!, style: const TextStyle(color: Colors.white, fontStyle: FontStyle.italic)),
        ),
      if (_err != null) Text(_err!, style: const TextStyle(color: Colors.white70, fontSize: 10)),
      Padding(padding: const EdgeInsets.only(top: 3), child: InkWell(
        onTap: _busy ? null : _tap,
        child: Text(
            _busy
                ? portunT('Traduciendo…', 'Translating…')
                : _shown
                    ? portunT('Ocultar traducción (IA)', 'Hide translation (AI)')
                    : portunT('Traducir (IA)', 'Translate (AI)'),
            style: small),
      )),
    ]);
  }
}

/// Botón junto al campo de escribir: traduce el borrador antes de enviarlo.
Widget portunTranslateOutgoingButton(ChatModel m) => Builder(
    builder: (context) => IconButton(
          tooltip: portunT('Traducir antes de enviar (IA)', 'Translate before sending (AI)'),
          icon: const Icon(Icons.translate, size: 20),
          onPressed: () {
            if (m.textController.text.trim().isEmpty) return;
            showDialog(context: context, builder: (_) => _PortunOutgoing(model: m));
          },
        ));

class _PortunOutgoing extends StatefulWidget {
  final ChatModel model;
  const _PortunOutgoing({required this.model});
  @override
  State<_PortunOutgoing> createState() => _PortunOutgoingState();
}

class _PortunOutgoingState extends State<_PortunOutgoing> {
  late String _lang;
  late final String _text = widget.model.textController.text.trim();
  String? _tr;
  String? _err;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    final saved = bind.mainGetLocalOption(key: 'portun-chat-lang');
    _lang = portunChatLangs.containsKey(saved) ? saved : 'en';
  }

  Future<void> _go() async {
    setState(() { _busy = true; _err = null; _tr = null; });
    bind.mainSetLocalOption(key: 'portun-chat-lang', value: _lang);
    try {
      _tr = await portunTranslate(widget.model.currentKey.peerId, _text, _lang);
    } catch (e) {
      _err = e.toString();
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(portunT('Traducir antes de enviar', 'Translate before sending')),
      content: SizedBox(
        width: 460,
        child: SingleChildScrollView(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
            Text(portunT('Este texto se enviará a la IA de la consola para traducirlo:',
                'This text will be sent to the console AI to translate it:')),
            const SizedBox(height: 6),
            SelectableText(_text),
            const SizedBox(height: 12),
            Row(children: [
              Text(portunT('Idioma del usuario: ', 'User language: ')),
              DropdownButton<String>(
                value: _lang,
                items: portunChatLangs.entries
                    .map((e) => DropdownMenuItem(value: e.key, child: Text(e.value)))
                    .toList(),
                onChanged: (v) => setState(() { _lang = v ?? _lang; _tr = null; }),
              ),
            ]),
            if (_err != null) Text(_err!, style: const TextStyle(color: Colors.red)),
            if (_tr != null) ...[
              const SizedBox(height: 8),
              Text(portunT('Traducción (revísela):', 'Translation (review it):')),
              const SizedBox(height: 4),
              SelectableText(_tr!, style: const TextStyle(fontWeight: FontWeight.w600)),
            ],
          ]),
        ),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(), child: Text(portunT('Cancelar', 'Cancel'))),
        TextButton(onPressed: _busy ? null : _go, child: Text(_busy ? portunT('Traduciendo…', 'Translating…') : portunT('Traducir', 'Translate'))),
        if (_tr != null)
          ElevatedButton(
              onPressed: () {
                widget.model.textController.text = _tr!;
                Navigator.of(context).pop();
              },
              child: Text(portunT('Usar la traducción', 'Use translation'))),
      ],
    );
  }
}
"""
CA = 'flutter/lib/common/widgets/portun_chat_ai.dart'
if ((rd(CA) if (root / CA).exists() else '') != CHAT_AI.lstrip('\n')):
    wr(CA, CHAT_AI.lstrip('\n')); print(f'  escrito: {CA}')
else:
    print(f'  ya aplicado: {CA}')

CP = 'flutter/lib/common/widgets/chat_page.dart'
once(CP, "import '../../mobile/pages/home_page.dart';\n",
     "import '../../mobile/pages/home_page.dart';\nimport 'portun_chat_ai.dart';\n", "import 'portun_chat_ai.dart';")
once(CP, """                    inputOptions: InputOptions(
                      focusNode: chatModel.inputNode,""",
     """                    inputOptions: InputOptions(
                      leading: portunChatAi(chatModel) && !readOnly
                          ? [portunTranslateOutgoingButton(chatModel)]
                          : null, // Portun
                      focusNode: chatModel.inputNode,""",
     'portunTranslateOutgoingButton(chatModel)')
once(CP, """                            Text(message.text,
                                style: TextStyle(color: Colors.white)),""",
     """                            Text(message.text,
                                style: TextStyle(color: Colors.white)),
                            if (!isOwnMessage && portunChatAi(chatModel))
                              PortunTranslatable(
                                  key: ValueKey(
                                      '${message.createdAt.microsecondsSinceEpoch}:${message.text.hashCode}'),
                                  peerId: chatModel.currentKey.peerId,
                                  text: message.text), // Portun""",
     'PortunTranslatable(')

print('19. accesos directos: botones en la barra de sesión y «Fijar contraseña» / «Ajustes» en la pantalla principal')
# Funciones que ya existían en menús, ahora a un clic. Reutilizan la lógica de los menús (mismas comprobaciones de
# permisos y versión); si el equipo remoto no admite una, el botón lo dice en vez de no hacer nada.
RT = 'flutter/lib/desktop/widgets/remote_toolbar.dart'
once(RT, """    if (!isWeb) toolbarItems.add(_RecordMenu());
    toolbarItems.add(_CloseMenu(id: widget.id, ffi: widget.ffi));""",
     """    if (widget.ffi.connType == ConnType.defaultConn) {
      toolbarItems.add(_PortunQuickActions(id: widget.id, ffi: widget.ffi)); // Portun
    }
    if (!isWeb) toolbarItems.add(_RecordMenu());
    toolbarItems.add(_CloseMenu(id: widget.id, ffi: widget.ffi));""",
     '_PortunQuickActions(id: widget.id')
s_rt = rd(RT)
if 'class _PortunQuickActions' in s_rt: print(f'  ya aplicado: {RT} (accesos)')
else:
    wr(RT, s_rt.rstrip('\n') + """

/// Portun: accesos directos en la barra de la sesión (transferir archivos, captura, privacidad, solo ver,
/// cambiar de lado). Cada uno usa la misma acción que su entrada de menú.
class _PortunQuickActions extends StatelessWidget {
  final String id;
  final FFI ffi;
  const _PortunQuickActions({Key? key, required this.id, required this.ffi})
      : super(key: key);

  Widget _icon(IconData d) => SizedBox(
      width: _ToolbarTheme.buttonSize,
      height: _ToolbarTheme.buttonSize,
      child: Center(child: Icon(d, color: Colors.white, size: 18)));

  void _unavailable() => showToast(portunT(
      'Esta función no está disponible con este equipo',
      'This feature is not available with this device'));

  void _runMenu(BuildContext context, String actionId) {
    final items = toolbarControls(context, id, ffi)
        .where((e) => e.actionId == actionId)
        .toList();
    if (items.isEmpty || items.first.onPressed == null) {
      _unavailable();
      return;
    }
    items.first.onPressed!();
  }

  @override
  Widget build(BuildContext context) {
    final privacy = PrivacyModeState.find(id);
    return Row(mainAxisSize: MainAxisSize.min, children: [
      _IconMenuButton(
        icon: _icon(Icons.drive_file_move_outline),
        tooltip: portunT('Transferir archivos', 'Transfer files'),
        onPressed: () => connect(context, id,
            loginMethod: bind.sessionGetCommonSync(
                    sessionId: ffi.sessionId, key: 'login_method', param: '') ??
                '',
            isFileTransfer: true,
            connToken: bind.sessionGetConnToken(sessionId: ffi.sessionId)),
        color: _ToolbarTheme.blueColor,
        hoverColor: _ToolbarTheme.hoverBlueColor,
      ),
      _IconMenuButton(
        icon: _icon(Icons.photo_camera_outlined),
        tooltip: portunT('Captura de pantalla', 'Screenshot'),
        onPressed: () => _runMenu(context, kShortcutActionScreenshot),
        color: _ToolbarTheme.blueColor,
        hoverColor: _ToolbarTheme.hoverBlueColor,
      ),
      Obx(() => _IconMenuButton(
            icon: _icon(privacy.isNotEmpty
                ? Icons.visibility_off
                : Icons.visibility_off_outlined),
            tooltip: privacy.isNotEmpty
                ? portunT('Quitar modo privacidad', 'Turn off privacy mode')
                : portunT('Modo privacidad (pantalla del usuario en negro)',
                    'Privacy mode (user screen goes black)'),
            onPressed: () {
              final items = toolbarPrivacyMode(privacy, context, id, ffi);
              if (items.isEmpty || items.first.onChanged == null) {
                _unavailable();
                return;
              }
              items.first.onChanged!(!items.first.value);
            },
            color: privacy.isNotEmpty
                ? _ToolbarTheme.redColor
                : _ToolbarTheme.blueColor,
            hoverColor: privacy.isNotEmpty
                ? _ToolbarTheme.hoverRedColor
                : _ToolbarTheme.hoverBlueColor,
          )),
      Builder(builder: (context) {
        final viewOnly = Provider.of<FfiModel>(context).viewOnly;
        return _IconMenuButton(
          icon: _icon(Icons.remove_red_eye_outlined),
          tooltip: viewOnly
              ? portunT('Volver a controlar', 'Take control again')
              : portunT('Solo ver (sin controlar)', 'View only (no control)'),
          onPressed: () async {
            if (versionCmp(ffi.ffiModel.pi.version, '1.2.0') < 0 ||
                !ffi.ffiModel.keyboard) {
              _unavailable();
              return;
            }
            await bind.sessionToggleOption(
                sessionId: ffi.sessionId, value: kOptionToggleViewOnly);
            final v = await bind.sessionGetToggleOption(
                sessionId: ffi.sessionId, arg: kOptionToggleViewOnly);
            ffi.ffiModel.setViewOnly(id, v ?? !viewOnly);
          },
          color: viewOnly ? _ToolbarTheme.redColor : _ToolbarTheme.blueColor,
          hoverColor:
              viewOnly ? _ToolbarTheme.hoverRedColor : _ToolbarTheme.hoverBlueColor,
        );
      }),
      _IconMenuButton(
        icon: _icon(Icons.swap_horiz),
        tooltip: portunT('Cambiar de lado (que el usuario controle este equipo)',
            'Switch sides (the user controls this computer)'),
        onPressed: () => _runMenu(context, kShortcutActionSwitchSides),
        color: _ToolbarTheme.blueColor,
        hoverColor: _ToolbarTheme.hoverBlueColor,
      ),
    ]);
  }
}
"""); print(f'  cambiado: {RT} (accesos)')

HP = 'flutter/lib/desktop/pages/desktop_home_page.dart'
once(HP, """                          onHover: (value) => editHover.value = value,
                        ),
                    ],
                  ),
                ],""", """                          onHover: (value) => editHover.value = value,
                        ),
                    ],
                  ),
                  // Portun: accesos visibles a la contraseña fija y a los ajustes
                  if (!bind.isDisableSettings())
                    Wrap(spacing: 6, runSpacing: 4, children: [
                      OutlinedButton.icon(
                        onPressed: () => setPasswordDialog(),
                        icon: const Icon(Icons.lock_outline, size: 16),
                        label: Text(_pt('Fijar contraseña', 'Set password')),
                        style: OutlinedButton.styleFrom(
                            visualDensity: VisualDensity.compact,
                            padding: const EdgeInsets.symmetric(horizontal: 10)),
                      ),
                      OutlinedButton.icon(
                        onPressed: () => DesktopSettingPage.switch2page(
                            SettingsTabKey.general),
                        icon: const Icon(Icons.settings_outlined, size: 16),
                        label: Text(_pt('Ajustes', 'Settings')),
                        style: OutlinedButton.styleFrom(
                            visualDensity: VisualDensity.compact,
                            padding: const EdgeInsets.symmetric(horizontal: 10)),
                      ),
                    ]).marginOnly(bottom: 4),
                ],""", 'Portun: accesos visibles a la contraseña fija')

print('20. ajustes: contraseña temporal nueva tras cada sesión y borrado de grabaciones antiguas')
# Contraseña: la cambia el servicio al cerrarse cada sesión autorizada, si está activada la opción (de servidor).
once('src/server/connection.rs', """        log::info!("#{} Connection closed: {}", self.inner.id(), reason);
""", """        log::info!("#{} Connection closed: {}", self.inner.id(), reason);
        // Portun: contraseña temporal nueva al terminar cada sesión (Ajustes → Seguridad → Contraseña).
        if self.authorized && Config::get_option("portun-rotate-password") == "Y" {
            hbb_common::password_security::update_temporary_password();
        }
""", 'portun-rotate-password')
SP = 'flutter/lib/desktop/pages/desktop_setting_page.dart'
once(SP, """              onChanged: (key) => model.setApproveMode(key),
            ).marginOnly(left: _kContentHMargin),""", """              onChanged: (key) => model.setApproveMode(key),
            ).marginOnly(left: _kContentHMargin),
            // Portun
            _OptionCheckBox(
                context,
                portunT('Nueva contraseña temporal después de cada sesión',
                    'New one-time password after each session'),
                'portun-rotate-password',
                enabled: !locked),""", "'portun-rotate-password'")
# Grabaciones: opción local (días); se borran al abrir Portun y cada 6 horas. Solo vídeos y sus registros .json.
once(SP, """          ).marginOnly(left: _kContentHMargin),
      ]);
    });
  }

  Widget language() {""", """          ).marginOnly(left: _kContentHMargin),
        // Portun: borrar grabaciones antiguas
        Row(children: [
          Text(portunT('Borrar grabaciones con más de', 'Delete recordings older than')),
          ComboBox(
            keys: const ['0', '7', '30', '90', '180'],
            values: [
              portunT('nunca', 'never'),
              portunT('7 días', '7 days'),
              portunT('30 días', '30 days'),
              portunT('90 días', '90 days'),
              portunT('180 días', '180 days'),
            ],
            initialKey: () {
              final v = bind.mainGetLocalOption(key: 'portun-rec-retention-days');
              return ['7', '30', '90', '180'].contains(v) ? v : '0';
            }(),
            onChanged: (key) async {
              await bind.mainSetLocalOption(
                  key: 'portun-rec-retention-days', value: key == '0' ? '' : key);
              portunCleanRecordings();
            },
          ).marginOnly(left: 10),
        ]).marginOnly(left: _kContentHMargin, top: 6),
      ]);
    });
  }

  Widget language() {""", '// Portun: borrar grabaciones antiguas')
CM = 'flutter/lib/common.dart'
once(CM, "import 'dart:async';\n", "import 'dart:async';\nimport 'dart:io' show Directory, File; // Portun\n",
     "import 'dart:io' show Directory, File; // Portun")
s_cm = rd(CM)
if 'void portunCleanRecordings(' in s_cm: print(f'  ya aplicado: {CM} (grabaciones)')
else:
    wr(CM, s_cm.rstrip('\n') + """

/// Portun: borra las grabaciones (y su registro .json) más antiguas que los días elegidos en Ajustes → General →
/// Grabación. Solo archivos de vídeo y .json, sin entrar en subcarpetas; lo que no se pueda borrar se deja.
Timer? _portunRecCleanTimer;
void portunStartRecordingCleanup() {
  if (_portunRecCleanTimer != null) return;
  portunCleanRecordings();
  _portunRecCleanTimer =
      Timer.periodic(const Duration(hours: 6), (_) => portunCleanRecordings());
}

Future<void> portunCleanRecordings() async {
  final days =
      int.tryParse(bind.mainGetLocalOption(key: 'portun-rec-retention-days')) ?? 0;
  if (days <= 0) return;
  final limit = DateTime.now().subtract(Duration(days: days));
  final dirs = <String>{bind.mainVideoSaveDirectory(root: false)};
  if (isWindows && bind.mainIsInstalled()) {
    dirs.add(bind.mainVideoSaveDirectory(root: true));
  }
  var n = 0;
  for (final d in dirs) {
    try {
      final dir = Directory(d);
      if (d.isEmpty || !await dir.exists()) continue;
      await for (final e in dir.list(followLinks: false)) {
        if (e is! File) continue;
        final name = e.path.toLowerCase();
        if (!(name.endsWith('.webm') ||
            name.endsWith('.mp4') ||
            name.endsWith('.mkv') ||
            name.endsWith('.json'))) continue;
        try {
          if ((await e.lastModified()).isBefore(limit)) {
            await e.delete();
            n++;
          }
        } catch (_) {}
      }
    } catch (e) {
      debugPrint('portun-rec-clean: $e');
    }
  }
  if (n > 0) debugPrint('portun-rec-clean: $n archivo(s) borrados');
}
"""); print(f'  cambiado: {CM} (grabaciones)')
HP = 'flutter/lib/desktop/pages/desktop_home_page.dart'
once(HP, """  void initState() {
    super.initState();
    _updateTimer = periodic_immediate(""", """  void initState() {
    super.initState();
    portunStartRecordingCleanup(); // Portun
    _updateTimer = periodic_immediate(""", 'portunStartRecordingCleanup(); // Portun')

print('21. barra de la sesión fija por defecto (anclada; se puede desanclar con la chincheta)')
once('flutter/lib/desktop/widgets/remote_toolbar.dart', """  ToolbarState() {
    _pin = RxBool(false);""", """  ToolbarState() {
    _pin = RxBool(true); // Portun: anclada por defecto, no se oculta sola""", 'Portun: anclada por defecto')
once('flutter/lib/desktop/widgets/remote_toolbar.dart', """        _pin = RxBool(m['pin'] ?? false);""", """        _pin = RxBool(m['pin'] ?? true); // Portun""", "_pin = RxBool(m['pin'] ?? true); // Portun")

print('22. políticas del generador de clientes de la consola (ajustes ocultos, contraseña fija, datos en un solo sentido...)')
# La consola las envía con el latido como opciones «portun-<clave>»; valen si el programa no trae la incorporada.
once('src/common.rs', """pub fn get_builtin_option(key: &str) -> String {
    config::BUILTIN_SETTINGS
        .read()
        .unwrap()
        .get(key)
        .cloned()
        .unwrap_or_default()
}""", """pub fn get_builtin_option(key: &str) -> String {
    let v = config::BUILTIN_SETTINGS
        .read()
        .unwrap()
        .get(key)
        .cloned()
        .unwrap_or_default();
    // Portun: políticas del instalador (consola), si el programa no trae la opción incorporada
    const PORTUN_POLICY_KEYS: &[&str] = &[
        "hide-network-settings", "disable-change-id", "hide-security-settings", "disable-change-permanent-password",
        "hide-stop-service", "hide-tray", "one-way-clipboard-redirection", "one-way-file-transfer",
    ];
    if v.is_empty() && PORTUN_POLICY_KEYS.contains(&key) {
        return config::Config::get_option(&format!("portun-{key}"));
    }
    v
}""", '// Portun: políticas del instalador')

print('23. reiniciar el servicio de Portun a pedido de la consola (solo Windows, instalado)')
# El latido anuncia «portun_caps»: ["restart"] si el programa está instalado como servicio; la consola solo ofrece el botón
# entonces. La orden llega en la respuesta del latido («portun_restart») y la ejecuta un cmd aparte, que sobrevive a la parada.
once('src/hbbs_http/sync.rs', """                v["modified_at"] = json!(modified_at);
                let response = crate::post_request(url, v.to_string(), "").await;""",
"""                v["modified_at"] = json!(modified_at);
                // Portun: lo que este programa sabe hacer si la consola lo pide
                #[cfg(windows)]
                if crate::platform::is_installed() {
                    v["portun_caps"] = json!(["restart"]);
                }
                let response = crate::post_request(url, v.to_string(), "").await;""", '// Portun: lo que este programa sabe hacer')
once('src/hbbs_http/sync.rs', """                        if let Some(strategy) = rsp.remove("strategy") {""",
"""                        // Portun: la consola pide reiniciar el servicio de este equipo
                        if rsp.remove("portun_restart").is_some() {
                            #[cfg(windows)]
                            crate::platform::portun_restart_service();
                        }
                        if let Some(strategy) = rsp.remove("strategy") {""", '// Portun: la consola pide reiniciar el servicio')
W = 'src/platform/windows.rs'
s = rd(W)
if 'fn portun_restart_service' not in s:
    s += '''
/// Portun: reinicia el servicio (lo pide la consola con el latido). Lo hace un cmd aparte, fuera del trabajo del
/// servicio si se puede, para que siga vivo cuando el servicio se detiene. ping en vez de timeout: no hay consola.
pub fn portun_restart_service() {
    if !is_installed() {
        log::warn!("Portun: reinicio del servicio pedido, pero el programa no está instalado");
        return;
    }
    let app = crate::get_app_name();
    let script = format!("ping -n 3 127.0.0.1 >nul & sc stop {app} & ping -n 6 127.0.0.1 >nul & sc start {app}");
    log::info!("Portun: reinicio del servicio pedido por la consola");
    let flags = CREATE_NO_WINDOW | winapi::um::winbase::DETACHED_PROCESS;
    let breakaway = std::process::Command::new("cmd")
        .args(["/c", &script])
        .creation_flags(flags | winapi::um::winbase::CREATE_BREAKAWAY_FROM_JOB)
        .spawn();
    if breakaway.is_err() {
        allow_err!(std::process::Command::new("cmd").args(["/c", &script]).creation_flags(flags).spawn());
    }
}
'''
    wr(W, s); print('  escrito: portun_restart_service')
else:
    print('  ya aplicado: portun_restart_service')

print('24. co-branding del soporte rápido: logo y nombre del cliente corporativo')
# La consola sirve portun-qs-<versión>--<enlace>.exe; el programa lee el enlace de su propio nombre y pide a la consola
# (api_server) la marca de ese instalador: nombre, logo, teléfono y bienvenida. Sin enlace o sin respuesta, no muestra nada.
COBRAND = r"""
// Portun: co-branding del soporte rápido (marca del cliente corporativo, definida en el instalador de la consola).
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_hbb/models/platform_model.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../utils/http_service.dart' as http;

class PortunBrand {
  final String name, phone, welcome;
  final Color? color;
  final List<int>? logo;
  PortunBrand(this.name, this.phone, this.welcome, this.color, this.logo);
}

/// El enlace del instalador va en el nombre del archivo: «…--<enlace>.exe» (el navegador puede añadir « (1)»).
String? portunBrandToken() {
  final name = Platform.resolvedExecutable.split(RegExp(r'[\\/]')).last.toLowerCase();
  return RegExp(r'--([a-f0-9]{24,64})').firstMatch(name)?.group(1);
}

Future<PortunBrand?>? _brand;
Future<PortunBrand?> portunBrand() => _brand ??= _load();

Future<PortunBrand?> _load() async {
  final token = portunBrandToken();
  if (token == null) return null;
  try {
    final api = await bind.mainGetApiServer();
    if (api.isEmpty) return null;
    final r = await http.get(Uri.parse('$api/api/portun_brand/$token')).timeout(const Duration(seconds: 8));
    if (r.statusCode != 200) return null;
    final j = jsonDecode(r.body) as Map<String, dynamic>;
    final name = (j['name'] ?? '').toString();
    final logo = (j['logo'] ?? '').toString();
    final hex = (j['color'] ?? '').toString();
    if (name.isEmpty && logo.isEmpty) return null;
    return PortunBrand(
      name,
      (j['phone'] ?? '').toString(),
      (j['welcome'] ?? '').toString(),
      RegExp(r'^#[0-9a-fA-F]{6}$').hasMatch(hex) ? Color(int.parse('FF${hex.substring(1)}', radix: 16)) : null,
      logo.isEmpty ? null : base64Decode(logo),
    );
  } catch (_) {
    return null;
  }
}

class PortunBrandBanner extends StatelessWidget {
  const PortunBrandBanner({Key? key}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    if (portunBrandToken() == null) return const SizedBox.shrink();
    return FutureBuilder<PortunBrand?>(
      future: portunBrand(),
      builder: (context, snap) {
        final b = snap.data;
        if (b == null) return const SizedBox.shrink();
        final accent = b.color ?? const Color(0xFFB8652A);
        return Container(
          margin: const EdgeInsets.only(left: 12, right: 10, top: 6, bottom: 2),
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: accent.withOpacity(0.6)),
          ),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              if (b.logo != null)
                Padding(
                  padding: const EdgeInsets.only(right: 10),
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxHeight: 44, maxWidth: 120),
                    child: Image.memory(Uint8List.fromList(b.logo!), fit: BoxFit.contain,
                        semanticLabel: b.name.isEmpty ? null : 'Logo de ${b.name}',
                        errorBuilder: (_, __, ___) => const SizedBox.shrink()),
                  ),
                ),
              if (b.name.isNotEmpty)
                Expanded(
                  child: Text(b.name,
                      style: TextStyle(fontWeight: FontWeight.w600, fontSize: 15, color: accent),
                      overflow: TextOverflow.ellipsis, maxLines: 2),
                ),
            ]),
            if (b.welcome.isNotEmpty)
              Padding(padding: const EdgeInsets.only(top: 8), child: Text(b.welcome, style: const TextStyle(fontSize: 12))),
            if (b.phone.isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(top: 6),
                child: InkWell(
                  onTap: () => launchUrl(Uri.parse('tel:${b.phone.replaceAll(RegExp(r'[^0-9+]'), '')}')),
                  child: Text('Ayuda: ${b.phone}', style: TextStyle(fontSize: 12, color: accent, decoration: TextDecoration.underline)),
                ),
              ),
            const Padding(
              padding: EdgeInsets.only(top: 6),
              child: Text('Soporte con Portun', style: TextStyle(fontSize: 10, color: Color(0xFF8B93A1))),
            ),
          ]),
        );
      },
    );
  }
}
"""
CB = 'flutter/lib/common/widgets/portun_cobrand.dart'
if ((rd(CB) if (root / CB).exists() else '') != COBRAND.lstrip('\n')):
    wr(CB, COBRAND.lstrip('\n')); print(f'  escrito: {CB}')
else:
    print(f'  ya aplicado: {CB}')
HP2 = 'flutter/lib/desktop/pages/desktop_home_page.dart'
once(HP2, "import '../widgets/button.dart';\n", "import '../widgets/button.dart';\nimport '../../common/widgets/portun_cobrand.dart';\n", "portun_cobrand.dart';")
once(HP2, """      _portunHeader(context),
      buildTip(context),""", """      _portunHeader(context),
      const PortunBrandBanner(), // Portun: marca del cliente en el soporte rápido
      buildTip(context),""", 'const PortunBrandBanner()')

print('25. modo privado en sesiones de Escritorio remoto (RDP): la ventana se crea en la sesión del propio programa')
# Antes usaba la sesión de la consola física: con el usuario en una sesión RDP no había token y fallaba
# («Failed to get token of current user»).
once('src/privacy_mode/win_topmost_window.rs', """            let session_id = WTSGetActiveConsoleSessionId();
            let token = get_user_token(session_id, true);""",
"""            // Portun: la sesión del propio programa (puede ser una sesión RDP), no la de la consola física
            let session_id = crate::platform::get_current_process_session_id()
                .unwrap_or_else(|| WTSGetActiveConsoleSessionId());
            let token = get_user_token(session_id, true);""", '// Portun: la sesión del propio programa')

print('26. barra de la sesión: anclada y desplegada al abrir, aunque la versión anterior guardara otra cosa')
TB = 'flutter/lib/desktop/widgets/remote_toolbar.dart'
once(TB, "    final s = bind.getLocalFlutterOption(k: kOptionRemoteMenubarState);",
     "    final s = bind.getLocalFlutterOption(k: 'portun-$kOptionRemoteMenubarState'); // Portun: clave nueva",
     "k: 'portun-$kOptionRemoteMenubarState'); // Portun: clave nueva")
once(TB, "        k: kOptionRemoteMenubarState, v: jsonEncode({'pin': _pin.value}));",
     "        k: 'portun-$kOptionRemoteMenubarState', v: jsonEncode({'pin': _pin.value}));",
     "k: 'portun-$kOptionRemoteMenubarState', v: jsonEncode")
once(TB, """      collapse.value = results[0] ?? false;
      hide.value = results[1] ?? false;""",
"""      // Portun: la barra se abre siempre desplegada (la versión anterior pudo guardarla recogida)
      if (results[0] == true) {
        bind.sessionToggleOption(
            sessionId: sessionId, value: kOptionCollapseToolbar);
      }
      collapse.value = false;
      hide.value = results[1] ?? false;""", '// Portun: la barra se abre siempre desplegada')

print('27. nombres temporales del instalador y la actualización con el nombre del programa (no «rustdesk-…»)')
once('src/platform/windows/installer_handoff/directory.rs', """    Ok(parent.join(format!(
        "rustdesk-install-{}",
        uuid::Uuid::new_v4().simple()
    )))""", """    // Portun: el nombre se ve en el aviso de Control de cuentas de usuario («Mostrar detalles»)
    Ok(parent.join(format!(
        "{}-install-{}",
        crate::get_app_name().to_lowercase(),
        uuid::Uuid::new_v4().simple()
    )))""", '// Portun: el nombre se ve en el aviso de Control de cuentas')
once('src/platform/windows.rs', """                if (file_name.starts_with("rustdesk-")
                    && (file_name.ends_with(".msi") || file_name.ends_with(".exe")))""",
"""                let portun = format!("{}-", crate::get_app_name().to_lowercase()); // Portun
                if ((file_name.starts_with("rustdesk-") || file_name.starts_with(&portun))
                    && (file_name.ends_with(".msi") || file_name.ends_with(".exe")))""", 'let portun = format!("{}-", crate::get_app_name')

print('28. archivos soltados en la sesión: la transferencia trabaja oculta, se cierra sola y avisa en la sesión')
once('flutter/lib/common.dart', "final globalKey = GlobalKey<NavigatorState>();\n",
     "final globalKey = GlobalKey<NavigatorState>();\n\n/// Portun: ventana de transferencia abierta solo para enviar archivos soltados en la sesión (queda oculta).\nbool portunDropHidden = false;\n\n/// Portun: hay archivos soltados (de hace menos de 20 s) esperando a enviarse a este equipo.\nbool portunDropPendingFor(String? id) {\n  if (id == null || id.isEmpty) return false;\n  try {\n    final raw = bind.mainGetLocalOption(key: 'portun-drop-$id');\n    if (raw.isEmpty) return false;\n    final t = ((jsonDecode(raw) as Map)['t'] as num).toInt();\n    return DateTime.now().millisecondsSinceEpoch - t < 20000;\n  } catch (_) {\n    return false;\n  }\n}\n",
     'bool portunDropHidden = false;')
once('flutter/lib/main.dart', """    case kAppTypeDesktopFileTransfer:
      await restoreWindowPosition(WindowType.FileTransfer,
          windowId: kWindowId!);
      break;""", """    case kAppTypeDesktopFileTransfer:
      await restoreWindowPosition(WindowType.FileTransfer,
          windowId: kWindowId!);
      // Portun: si se abrió para enviar archivos soltados sobre la sesión, no se muestra
      if (_portunDropPending(argument['id'] as String?)) {
        portunDropHidden = true;
        return;
      }
      break;""", '// Portun: si se abrió para enviar archivos soltados')
once('flutter/lib/main.dart', "int? kWindowId;\n", """int? kWindowId;

// Portun: hay un envío de archivos soltados (de hace menos de 20 s) para este equipo
bool _portunDropPending(String? id) {
  if (id == null || id.isEmpty) return false;
  try {
    final raw = bind.mainGetLocalOption(key: 'portun-drop-$id');
    if (raw.isEmpty) return false;
    final t = ((jsonDecode(raw) as Map)['t'] as num).toInt();
    return DateTime.now().millisecondsSinceEpoch - t < 20000;
  } catch (_) {
    return false;
  }
}
""", 'bool _portunDropPending(String? id)')
FM = 'flutter/lib/desktop/pages/file_manager_page.dart'
once(FM, """    _portunDropTimer = Timer.periodic(
        const Duration(seconds: 1), (_) => _portunCheckDrop());""", """    _portunDropTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      _portunCheckDrop();
      _portunCheckAutoClose();
    });""", '_portunCheckAutoClose();\n    });')
once(FM, """      model.localController
          .sendFiles(items, model.remoteController.directoryData());
      showToast(portunT('Enviando $n elemento(s) a $remoteDir',
          'Sending $n item(s) to $remoteDir'));""", """      model.localController
          .sendFiles(items, model.remoteController.directoryData());
      if (portunDropHidden) {
        _portunAuto = {'n': n, 'dir': remoteDir, 't': DateTime.now().millisecondsSinceEpoch};
      } else {
        showToast(portunT('Enviando $n elemento(s) a $remoteDir',
            'Sending $n item(s) to $remoteDir'));
      }""", "_portunAuto = {'n': n, 'dir': remoteDir")
once(FM, """  @override
  void dispose() {
    _portunDropTimer?.cancel();""", """  // Portun: ventana oculta abierta para un envío: al terminar, avisa a la sesión y cierra la pestaña.
  Map<String, dynamic>? _portunAuto;
  void _portunCheckAutoClose() {
    final a = _portunAuto;
    if (a == null) return;
    final jobs = model.jobController.jobTable;
    final waited = DateTime.now().millisecondsSinceEpoch - (a['t'] as int);
    final finished = jobs.isNotEmpty &&
        jobs.every((j) => j.state == JobState.done || j.state == JobState.error);
    if (!finished && !(jobs.isEmpty && waited > 30000)) return;
    _portunAuto = null;
    final errors = jobs.where((j) => j.state == JobState.error).length;
    bind.mainSetLocalOption(
        key: 'portun-drop-result-${widget.id}',
        value: jsonEncode({'n': a['n'], 'dir': a['dir'], 'errors': errors}));
    portunDropHidden = false;
    widget.tabController?.closeBy(widget.id);
  }

  @override
  void dispose() {
    _portunDropTimer?.cancel();""", 'void _portunCheckAutoClose()')
RP = 'flutter/lib/desktop/pages/remote_page.dart'
once(RP, """    showToast(portunT('Abriendo la transferencia de archivos…',
        'Opening file transfer…'));
  }""", """    showToast(portunT('Enviando archivos al equipo remoto…',
        'Sending files to the remote computer…'));
    _portunWatchDrop();
  }

  // Portun: el resultado lo deja la ventana de transferencia (oculta) al terminar.
  Timer? _portunDropWatch;
  void _portunWatchDrop() {
    _portunDropWatch?.cancel();
    final key = 'portun-drop-result-${widget.id}';
    bind.mainSetLocalOption(key: key, value: '');
    var ticks = 0;
    _portunDropWatch = Timer.periodic(const Duration(seconds: 1), (t) {
      if (++ticks > 1800 || !mounted) return t.cancel();
      final raw = bind.mainGetLocalOption(key: key);
      if (raw.isEmpty) return;
      t.cancel();
      bind.mainSetLocalOption(key: key, value: '');
      try {
        final m = jsonDecode(raw) as Map<String, dynamic>;
        final errors = (m['errors'] as num?)?.toInt() ?? 0;
        showToast(errors == 0
            ? portunT('Listo: ${m['n']} elemento(s) en ${m['dir']}',
                'Done: ${m['n']} item(s) in ${m['dir']}')
            : portunT('Envío con $errors error(es). Ábralo en «Transferencia de archivos» para ver el detalle.',
                'Sent with $errors error(s). Open File transfer for details.'));
      } catch (_) {}
    });
  }""", 'void _portunWatchDrop()')

# La ventana de transferencia queda viva (oculta) tras el primer envío: los siguientes la reutilizan y no deben mostrarla.
once('flutter/lib/desktop/pages/file_manager_tab_page.dart', """        final id = args['id'];
        windowOnTop(windowId());
        tabController.add(TabInfo(""", """        final id = args['id'];
        // Portun: envío de archivos soltados sobre la sesión: la ventana sigue oculta
        if (portunDropPendingFor(id as String?)) {
          portunDropHidden = true;
        } else {
          windowOnTop(windowId());
        }
        tabController.add(TabInfo(""", '// Portun: envío de archivos soltados sobre la sesión: la ventana sigue oculta')
# (se comprueba antes de pasarle el envío: la ventana consume el aviso de arrastre al recibirlo)
once('flutter/lib/utils/multi_window_manager.dart', """            await DesktopMultiWindow.invokeMethod(windowId, methodName, msg);
            if (methodName != kWindowEventNewRemoteDesktop) {
              WindowController.fromWindowId(windowId).show();
            }""", """            // Portun: un envío por arrastre no muestra la ventana
            final portunHidden = methodName == kWindowEventNewFileTransfer &&
                portunDropPendingFor(remoteId);
            await DesktopMultiWindow.invokeMethod(windowId, methodName, msg);
            if (methodName != kWindowEventNewRemoteDesktop && !portunHidden) {
              WindowController.fromWindowId(windowId).show();
            }""", '// Portun: un envío por arrastre no muestra la ventana')

print('29. anuncio de conexión de la consola: aviso en el equipo del usuario')
# La consola lo envía una vez con el latido («portun_notice»); el servicio abre un cuadro de mensaje con el nombre
# del programa en la sesión del usuario (no una notificación, que Windows atribuiría a «PowerShell»).
once('src/hbbs_http/sync.rs', """                        // Portun: la consola pide reiniciar el servicio de este equipo""",
"""                        // Portun: la consola avisa que un técnico va a conectarse
                        if let Some(notice) = rsp.remove("portun_notice") {
                            if let Some(text) = notice.as_str() {
                                let arg = crate::encode64(text.chars().take(800).collect::<String>());
                                #[cfg(windows)]
                                std::thread::spawn(move || {
                                    if let Err(e) = crate::platform::run_as_user(vec!["--portun-notice", &arg]) {
                                        log::warn!("Portun: no se pudo mostrar el aviso: {e}");
                                    }
                                });
                            }
                        }
                        // Portun: la consola pide reiniciar el servicio de este equipo""", '// Portun: la consola avisa que un técnico')
once('src/core_main.rs', """            } else if args[0] == "--after-install" {""",
"""            } else if args[0] == "--portun-notice" {
                // Portun: aviso de la consola en la sesión del usuario
                if let Some(text) = args.get(1).and_then(|a| crate::decode64(a).ok()).and_then(|b| String::from_utf8(b).ok()) {
                    platform::portun_show_notice(&text);
                }
                return None;
            } else if args[0] == "--after-install" {""", 'args[0] == "--portun-notice"')
W = 'src/platform/windows.rs'
s = rd(W)
if 'fn portun_show_notice' not in s:
    s += '''
/// Portun: cuadro de mensaje encima de todo, con el nombre del programa (aviso de la consola).
pub fn portun_show_notice(text: &str) {
    use winapi::um::winuser::{MessageBoxW, MB_ICONINFORMATION, MB_OK, MB_SETFOREGROUND, MB_TOPMOST};
    let wide = |s: &str| s.encode_utf16().chain(Some(0)).collect::<Vec<u16>>();
    let title = wide(&crate::get_app_name());
    let body = wide(text);
    unsafe {
        MessageBoxW(std::ptr::null_mut(), body.as_ptr(), title.as_ptr(), MB_OK | MB_ICONINFORMATION | MB_TOPMOST | MB_SETFOREGROUND);
    }
}
'''
    wr(W, s); print('  escrito: portun_show_notice')
else:
    print('  ya aplicado: portun_show_notice')

print('30. monitoreo: salud del equipo cada minuto con el latido, inventario de software y actualizaciones pendientes')
# Solo Windows e instalado (el servicio corre como SYSTEM). CPU y memoria con sysinfo, discos fijos, batería con
# GetSystemPowerStatus. Inventario: programas de «Agregar o quitar programas» (HKLM 64/32 bits y de cada usuario) y la
# búsqueda de Windows Update (agente COM, con un PowerShell visible en texto plano y un límite de tiempo). Se envía a
# /api/portun_inventory cada 12 h, o a pedido de la consola («portun_scan»), como mucho una vez cada 10 minutos.
MONITOR_RS = r'''// Portun: monitoreo del equipo (Windows). Lo usa el latido de src/hbbs_http/sync.rs.
use hbb_common::{
    log,
    sysinfo::{Disks, System},
};
use serde_json::{json, Value};
use std::{
    collections::HashSet,
    sync::{
        atomic::{AtomicBool, Ordering},
        Mutex,
    },
    time::{Duration, Instant},
};

static SYS: Mutex<Option<System>> = Mutex::new(None);
static LAST_METRICS: Mutex<Option<Instant>> = Mutex::new(None);
static NEXT_INVENTORY: Mutex<Option<Instant>> = Mutex::new(None);
static LAST_INVENTORY: Mutex<Option<Instant>> = Mutex::new(None);
static SCANNING: AtomicBool = AtomicBool::new(false);

const METRICS_EVERY: Duration = Duration::from_secs(55);
const INVENTORY_EVERY: Duration = Duration::from_secs(12 * 3600);
const INVENTORY_FIRST: Duration = Duration::from_secs(10 * 60);
const INVENTORY_MIN_GAP: Duration = Duration::from_secs(10 * 60);
const UPDATES_TIMEOUT: Duration = Duration::from_secs(300);

fn round1(v: f64) -> f64 {
    (v * 10.).round() / 10.
}

fn cut(s: &str, max: usize) -> String {
    s.trim().chars().take(max).collect()
}

/// CPU, memoria, discos fijos, batería y tiempo encendido; None si aún no toca (una lectura por minuto).
pub fn metrics_if_due() -> Option<Value> {
    {
        let mut last = LAST_METRICS.lock().ok()?;
        if last.map_or(false, |t| t.elapsed() < METRICS_EVERY) {
            return None;
        }
        *last = Some(Instant::now());
    }
    let mut guard = SYS.lock().ok()?;
    let first = guard.is_none();
    let sys = guard.get_or_insert_with(System::new);
    sys.refresh_cpu();
    sys.refresh_memory();
    // la CPU se mide entre dos lecturas: la primera no tiene valor
    let cpu = if first { Value::Null } else { json!(round1(sys.global_cpu_info().cpu_usage() as f64)) };
    let total = sys.total_memory();
    let mem = if total > 0 { json!(round1(sys.used_memory() as f64 * 100. / total as f64)) } else { Value::Null };
    let up = sys.uptime();
    drop(guard);
    let mut seen = HashSet::new();
    let disks: Vec<Value> = Disks::new_with_refreshed_list()
        .list()
        .iter()
        .filter(|d| !d.is_removable() && d.total_space() > 0)
        .filter_map(|d| {
            let m = d.mount_point().to_string_lossy().trim_end_matches('\\').to_string();
            if m.is_empty() || !seen.insert(m.clone()) {
                return None;
            }
            Some(json!({ "m": cut(&m, 40), "total": d.total_space(), "free": d.available_space().min(d.total_space()) }))
        })
        .take(26)
        .collect();
    Some(json!({ "cpu": cpu, "mem": mem, "disks": disks, "bat": battery(), "up": up }))
}

fn battery() -> Value {
    use winapi::um::winbase::{GetSystemPowerStatus, SYSTEM_POWER_STATUS};
    let mut st: SYSTEM_POWER_STATUS = unsafe { std::mem::zeroed() };
    if unsafe { GetSystemPowerStatus(&mut st) } == 0 {
        return Value::Null;
    }
    // 128: sin batería; 255: desconocido
    if st.BatteryFlag & 128 != 0 || st.BatteryFlag == 255 || st.BatteryLifePercent > 100 {
        return Value::Null;
    }
    json!({ "pct": st.BatteryLifePercent, "ac": st.ACLineStatus == 1 })
}

/// ¿Toca enviar el inventario? A pedido de la consola (con 10 min de separación) o cada 12 h.
/// Si devuelve true, el inventario queda marcado «en curso» hasta llamar a `inventory_done`.
pub fn inventory_begin(requested: bool) -> bool {
    let now = Instant::now();
    let Ok(mut next) = NEXT_INVENTORY.lock() else { return false };
    let next_at = *next.get_or_insert(now + INVENTORY_FIRST);
    let recent = LAST_INVENTORY.lock().ok().and_then(|l| *l).map_or(false, |t| t.elapsed() < INVENTORY_MIN_GAP);
    let due = (requested && !recent) || now >= next_at;
    if !due {
        return false;
    }
    if SCANNING.compare_exchange(false, true, Ordering::SeqCst, Ordering::SeqCst).is_err() {
        return false;
    }
    *next = Some(now + INVENTORY_EVERY);
    true
}

pub fn inventory_done() {
    if let Ok(mut l) = LAST_INVENTORY.lock() {
        *l = Some(Instant::now());
    }
    SCANNING.store(false, Ordering::SeqCst);
}

/// Software instalado y actualizaciones pendientes (bloqueante: puede tardar minutos por Windows Update).
pub fn collect_inventory() -> Value {
    let software = installed_software();
    let updates = pending_updates();
    json!({ "software": software, "updates": updates })
}

fn installed_software() -> Vec<Value> {
    use winreg::{enums::*, RegKey};
    const UNINSTALL: &str = "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall";
    let mut roots: Vec<(RegKey, String)> = vec![
        (RegKey::predef(HKEY_LOCAL_MACHINE), UNINSTALL.to_owned()),
        (RegKey::predef(HKEY_LOCAL_MACHINE), "Software\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall".to_owned()),
    ];
    // programas instalados solo para un usuario (perfiles cargados)
    let users = RegKey::predef(HKEY_USERS);
    for sid in users.enum_keys().flatten() {
        if sid.starts_with("S-1-5-21-") && !sid.ends_with("_Classes") {
            roots.push((RegKey::predef(HKEY_USERS), format!("{sid}\\{UNINSTALL}")));
        }
    }
    let mut seen = HashSet::new();
    let mut out = Vec::new();
    for (hive, path) in roots {
        let Ok(root) = hive.open_subkey_with_flags(&path, KEY_READ) else { continue };
        for name in root.enum_keys().flatten() {
            let Ok(k) = root.open_subkey_with_flags(&name, KEY_READ) else { continue };
            let n: String = k.get_value("DisplayName").unwrap_or_default();
            if n.trim().is_empty() || k.get_value::<u32, _>("SystemComponent").unwrap_or(0) == 1 {
                continue;
            }
            if k.get_value::<String, _>("ParentKeyName").is_ok() {
                continue; // parches y componentes de otro programa
            }
            let release: String = k.get_value("ReleaseType").unwrap_or_default();
            if matches!(release.as_str(), "Update" | "Hotfix" | "Security Update") {
                continue;
            }
            let v: String = k.get_value("DisplayVersion").unwrap_or_default();
            let (n, v) = (cut(&n, 300), cut(&v, 100));
            if !seen.insert((n.to_lowercase(), v.clone())) {
                continue;
            }
            let p: String = k.get_value("Publisher").unwrap_or_default();
            let d: String = k.get_value("InstallDate").unwrap_or_default();
            out.push(json!({ "n": n, "v": v, "p": cut(&p, 200), "d": cut(&d, 20) }));
            if out.len() >= 3000 {
                return out;
            }
        }
    }
    out
}

/// Búsqueda de Windows Update con el agente COM. None si no se pudo consultar (la consola conserva lo anterior).
fn pending_updates() -> Option<Vec<Value>> {
    use std::{io::Read, os::windows::process::CommandExt, process::{Command, Stdio}};
    const SCRIPT: &str = "$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.Encoding]::UTF8;\
$s=New-Object -ComObject Microsoft.Update.Session;\
$r=$s.CreateUpdateSearcher().Search(\"IsInstalled=0 and IsHidden=0 and Type='Software'\");\
$l=@($r.Updates|ForEach-Object{[pscustomobject]@{t=$_.Title;kb=(@($_.KBArticleIDs)-join ',');sev=[string]$_.MsrcSeverity;cat=(@($_.Categories|ForEach-Object{$_.Name})-join ', ')}});\
ConvertTo-Json -Compress -InputObject $l";
    let ps = format!("{}\\System32\\WindowsPowerShell\\v1.0\\powershell.exe", std::env::var("SystemRoot").unwrap_or_else(|_| "C:\\Windows".into()));
    let mut child = Command::new(ps)
        .args(["-NoProfile", "-NonInteractive", "-Command", SCRIPT])
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .creation_flags(0x0800_0000) // sin ventana
        .spawn()
        .map_err(|e| log::warn!("Portun: no se pudo consultar Windows Update: {e}"))
        .ok()?;
    let mut stdout = child.stdout.take()?;
    let reader = std::thread::spawn(move || {
        let mut buf = Vec::new();
        stdout.read_to_end(&mut buf).ok();
        buf
    });
    let start = Instant::now();
    loop {
        match child.try_wait() {
            Ok(Some(status)) if status.success() => break,
            Ok(Some(_)) | Err(_) => {
                log::warn!("Portun: la consulta de Windows Update falló");
                return None;
            }
            Ok(None) if start.elapsed() > UPDATES_TIMEOUT => {
                child.kill().ok();
                log::warn!("Portun: la consulta de Windows Update tardó demasiado");
                return None;
            }
            Ok(None) => std::thread::sleep(Duration::from_millis(500)),
        }
    }
    let buf = reader.join().ok()?;
    let text = String::from_utf8_lossy(&buf);
    let text = text.trim().trim_start_matches('\u{feff}');
    let list: Vec<Value> = match serde_json::from_str::<Value>(if text.is_empty() { "[]" } else { text }) {
        Ok(Value::Array(a)) => a,
        Ok(v @ Value::Object(_)) => vec![v],
        _ => return None,
    };
    let s = |v: &Value, k: &str, max: usize| cut(v.get(k).and_then(|x| x.as_str()).unwrap_or(""), max);
    Some(
        list.iter()
            .take(500)
            .map(|u| json!({ "t": s(u, "t", 400), "kb": s(u, "kb", 100), "sev": s(u, "sev", 40), "cat": s(u, "cat", 200) }))
            .filter(|u| !u["t"].as_str().unwrap_or("").is_empty())
            .collect(),
    )
}
'''
wr('src/portun_monitor.rs', MONITOR_RS)
print('  escrito: src/portun_monitor.rs')
once('src/lib.rs', "mod hbbs_http;\n", "mod hbbs_http;\n#[cfg(windows)]\nmod portun_monitor;\n", 'mod portun_monitor;')
once('Cargo.toml', '    "winspool",\n] }', '    "winspool",\n    "winbase",\n] }', '"winbase",')
once('src/hbbs_http/sync.rs', """                if crate::platform::is_installed() {
                    v["portun_caps"] = json!(["restart"]);
                }""", """                let portun_monitor = crate::platform::is_installed();
                #[cfg(windows)]
                if portun_monitor {
                    v["portun_caps"] = json!(["restart", "monitor"]);
                    if let Some(m) = crate::portun_monitor::metrics_if_due() {
                        v["portun_metrics"] = m;
                    }
                }
                #[cfg(windows)]
                let inventory_url = url.replace("/api/heartbeat", "/api/portun_inventory");""", 'let portun_monitor = crate::platform::is_installed();')
once('src/hbbs_http/sync.rs', """                        // Portun: la consola pide reiniciar el servicio de este equipo""",
"""                        // Portun: inventario de software y actualizaciones (a pedido o cada 12 h)
                        #[cfg(windows)]
                        if portun_monitor && crate::portun_monitor::inventory_begin(rsp.remove("portun_scan").is_some()) {
                            let (inv_id, inv_uuid) = (id.clone(), crate::encode64(hbb_common::get_uuid()));
                            let inventory_url = inventory_url.clone();
                            tokio::spawn(async move {
                                if let Ok(mut body) = tokio::task::spawn_blocking(crate::portun_monitor::collect_inventory).await {
                                    body["id"] = json!(inv_id);
                                    body["uuid"] = json!(inv_uuid);
                                    match crate::post_request(inventory_url, body.to_string(), "").await {
                                        Ok(r) => log::info!("Portun: inventario enviado: {}", r.chars().take(80).collect::<String>()),
                                        Err(e) => log::warn!("Portun: no se pudo enviar el inventario: {e:?}"),
                                    }
                                }
                                crate::portun_monitor::inventory_done();
                            });
                        }
                        // Portun: la consola pide reiniciar el servicio de este equipo""", '// Portun: inventario de software y actualizaciones')

print('31. automatización: scripts firmados por la consola (PowerShell/CMD como SYSTEM)')
# La consola firma cada orden con su clave Ed25519; el programa solo trae la pública (EXEC_PUBKEY, la que muestra
# Automatización › Ajustes). Comprueba firma, que la orden es para este equipo, que no caducó y que no se repite;
# escribe el script en un archivo nuevo de ProgramData, lo ejecuta con límite de tiempo y devuelve código y salida.
# Sin clave pública el programa no anuncia «exec» y la consola no le envía nada.
EXEC_PUBKEY = 'dpBWa5LBNQxcGYzHCqrrh1u7mX3j0ni+s4hxKPOhfwI='  # Automatización › Ajustes de la consola de producción
EXEC_RS = r'''// Portun: ejecución de scripts firmados por la consola (Windows, servicio como SYSTEM). Lo usa src/hbbs_http/sync.rs.
use hbb_common::{log, sodiumoxide::crypto::{hash::sha256, sign}};
use serde::Deserialize;
use serde_json::{json, Value};
use std::{
    collections::VecDeque,
    io::{Read, Write},
    sync::Mutex,
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

/// Clave pública Ed25519 de la consola (base64, 32 bytes). Vacía: la ejecución remota queda desactivada.
const PUBKEY_B64: &str = "@@EXEC_PUBKEY@@";
const OUTPUT_MAX: usize = 64 * 1024;
static SEEN: Mutex<VecDeque<String>> = Mutex::new(VecDeque::new());

pub fn enabled() -> bool {
    !PUBKEY_B64.is_empty() && !PUBKEY_B64.starts_with('@')
}

#[derive(Deserialize, Clone)]
pub struct Job {
    pub id: String,
    rid: String,
    exp: i64,
    shell: String,
    timeout: u64,
    body: String,
    sig: String,
}

fn hex(b: &[u8]) -> String {
    b.iter().map(|x| format!("{x:02x}")).collect()
}

/// Comprueba la orden. Si es válida, queda anotada para no repetirla.
pub fn verify(job: &Job, my_id: &str) -> Result<(), String> {
    if !enabled() {
        return Err("ejecución remota desactivada en este programa".into());
    }
    if job.id.len() != 36 || !job.id.chars().all(|c| c.is_ascii_hexdigit() || c == '-') {
        return Err("identificador no válido".into());
    }
    if job.rid != my_id {
        return Err("la orden es para otro equipo".into());
    }
    let now = SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs() as i64).unwrap_or(0);
    if now > job.exp {
        return Err("la orden caducó".into());
    }
    if job.shell != "powershell" && job.shell != "cmd" {
        return Err("intérprete no admitido".into());
    }
    if !(10..=3600).contains(&job.timeout) {
        return Err("tiempo máximo fuera de rango".into());
    }
    let msg = format!(
        "portun-exec-v1\n{}\n{}\n{}\n{}\n{}\n{}",
        job.id, job.rid, job.exp, job.shell, job.timeout, hex(&sha256::hash(job.body.as_bytes()).0)
    );
    let pk = crate::decode64(PUBKEY_B64).ok().and_then(|b| sign::PublicKey::from_slice(&b)).ok_or("clave pública no válida")?;
    let raw = crate::decode64(&job.sig).map_err(|_| "firma no válida".to_string())?;
    let sig = <sign::Signature as TryFrom<&[u8]>>::try_from(&raw[..]).map_err(|_| "firma no válida".to_string())?;
    if !sign::verify_detached(&sig, msg.as_bytes(), &pk) {
        return Err("firma no válida".into());
    }
    let mut seen = SEEN.lock().map_err(|_| "estado interno".to_string())?;
    if seen.contains(&job.id) {
        return Err("orden repetida".into());
    }
    seen.push_back(job.id.clone());
    while seen.len() > 500 {
        seen.pop_front();
    }
    Ok(())
}

fn cut(s: String) -> String {
    if s.len() <= OUTPUT_MAX {
        return s;
    }
    let mut end = OUTPUT_MAX;
    while !s.is_char_boundary(end) {
        end -= 1;
    }
    format!("{}\n… (recortado)", &s[..end])
}

/// Ejecuta la orden ya verificada y devuelve el cuerpo para /api/portun_exec_result (sin id del equipo ni uuid).
pub fn run(job: &Job) -> Value {
    match run_inner(job) {
        Ok((exit, timed_out, out, err)) => json!({ "id": job.id, "exit": exit, "timed_out": timed_out, "stdout": cut(out), "stderr": cut(err) }),
        Err(e) => json!({ "id": job.id, "exit": Value::Null, "stdout": "", "stderr": "", "error": e }),
    }
}

fn run_inner(job: &Job) -> Result<(Option<i32>, bool, String, String), String> {
    use std::{os::windows::process::CommandExt, process::{Command, Stdio}};
    let base = std::env::var("ProgramData").unwrap_or_else(|_| "C:\\ProgramData".into());
    let dir = std::path::Path::new(&base).join(crate::get_app_name()).join("exec");
    std::fs::create_dir_all(&dir).map_err(|e| format!("no se pudo crear la carpeta de trabajo: {e}"))?;
    let ext = if job.shell == "cmd" { "cmd" } else { "ps1" };
    let path = dir.join(format!("{}.{}", job.id, ext));
    let body = job.body.replace("\r\n", "\n").replace('\n', "\r\n");
    let content: Vec<u8> = if job.shell == "cmd" {
        format!("@chcp 65001 >nul\r\n{body}").into_bytes()
    } else {
        // UTF-8 con BOM (PowerShell 5.1) y salida en UTF-8
        let mut v = vec![0xEF, 0xBB, 0xBF];
        v.extend(format!("$OutputEncoding = [Console]::OutputEncoding = [Text.Encoding]::UTF8\r\n{body}").into_bytes());
        v
    };
    {
        // archivo nuevo: si ya existe alguien lo puso ahí, y no se ejecuta
        let mut f = std::fs::OpenOptions::new().write(true).create_new(true).open(&path).map_err(|e| format!("no se pudo escribir el script: {e}"))?;
        f.write_all(&content).map_err(|e| format!("no se pudo escribir el script: {e}"))?;
    }
    let sysroot = std::env::var("SystemRoot").unwrap_or_else(|_| "C:\\Windows".into());
    let mut cmd = if job.shell == "cmd" {
        let mut c = Command::new(format!("{sysroot}\\System32\\cmd.exe"));
        c.arg("/d").arg("/c").arg(&path);
        c
    } else {
        let mut c = Command::new(format!("{sysroot}\\System32\\WindowsPowerShell\\v1.0\\powershell.exe"));
        c.args(["-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File"]).arg(&path);
        c
    };
    let mut child = cmd
        .current_dir(&dir)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .creation_flags(0x0800_0000)
        .spawn()
        .map_err(|e| {
            std::fs::remove_file(&path).ok();
            format!("no se pudo iniciar el intérprete: {e}")
        })?;
    let mut so = child.stdout.take();
    let mut se = child.stderr.take();
    let ro = std::thread::spawn(move || { let mut b = Vec::new(); if let Some(s) = so.as_mut() { s.take(OUTPUT_MAX as u64 * 4).read_to_end(&mut b).ok(); } b });
    let re = std::thread::spawn(move || { let mut b = Vec::new(); if let Some(s) = se.as_mut() { s.take(OUTPUT_MAX as u64 * 4).read_to_end(&mut b).ok(); } b });
    let start = Instant::now();
    let limit = Duration::from_secs(job.timeout);
    let (exit, timed_out) = loop {
        match child.try_wait() {
            Ok(Some(st)) => break (st.code(), false),
            Ok(None) if start.elapsed() > limit => {
                // el árbol completo: el intérprete y lo que haya lanzado
                Command::new(format!("{sysroot}\\System32\\taskkill.exe")).args(["/T", "/F", "/PID", &child.id().to_string()])
                    .creation_flags(0x0800_0000).stdout(Stdio::null()).stderr(Stdio::null()).status().ok();
                child.kill().ok();
                child.wait().ok();
                break (None, true);
            }
            Ok(None) => std::thread::sleep(Duration::from_millis(250)),
            Err(e) => {
                log::warn!("Portun: script {}: {e}", job.id);
                break (None, false);
            }
        }
    };
    let out = String::from_utf8_lossy(&ro.join().unwrap_or_default()).into_owned();
    let err = String::from_utf8_lossy(&re.join().unwrap_or_default()).into_owned();
    std::fs::remove_file(&path).ok();
    log::info!("Portun: script {} terminado (código {:?}, tiempo agotado: {timed_out})", job.id, exit);
    Ok((exit, timed_out, out, err))
}
'''
wr('src/portun_exec.rs', EXEC_RS.replace('@@EXEC_PUBKEY@@', EXEC_PUBKEY or '@@EXEC_PUBKEY@@'))
print('  escrito: src/portun_exec.rs' + ('' if EXEC_PUBKEY else ' (sin clave pública: ejecución remota desactivada)'))
once('src/lib.rs', "mod portun_monitor;\n", "mod portun_monitor;\n#[cfg(windows)]\nmod portun_exec;\n", 'mod portun_exec;')
once('src/hbbs_http/sync.rs', """                    v["portun_caps"] = json!(["restart", "monitor"]);""",
"""                    v["portun_caps"] = if crate::portun_exec::enabled() { json!(["restart", "monitor", "exec"]) } else { json!(["restart", "monitor"]) };""", 'crate::portun_exec::enabled()')
once('src/hbbs_http/sync.rs', """                        // Portun: inventario de software y actualizaciones (a pedido o cada 12 h)""",
"""                        // Portun: scripts firmados por la consola (se comprueba firma, equipo, caducidad y repetición)
                        #[cfg(windows)]
                        if let Some(jobs) = rsp.remove("portun_exec").and_then(|j| serde_json::from_value::<Vec<crate::portun_exec::Job>>(j).ok()) {
                            if portun_monitor {
                                let result_url = inventory_url.replace("/api/portun_inventory", "/api/portun_exec_result");
                                let (my_id, my_uuid) = (id.clone(), crate::encode64(hbb_common::get_uuid()));
                                tokio::spawn(async move {
                                    for job in jobs.into_iter().take(3) {
                                        let mut body = match crate::portun_exec::verify(&job, &my_id) {
                                            Ok(()) => {
                                                let j = job.clone();
                                                tokio::task::spawn_blocking(move || crate::portun_exec::run(&j)).await
                                                    .unwrap_or_else(|_| json!({ "id": job.id, "exit": Value::Null, "error": "fallo interno" }))
                                            }
                                            Err(e) => {
                                                log::warn!("Portun: orden {} rechazada: {e}", job.id);
                                                json!({ "id": job.id, "exit": Value::Null, "error": format!("Rechazada por el equipo: {e}") })
                                            }
                                        };
                                        body["rid"] = json!(my_id);
                                        body["uuid"] = json!(my_uuid);
                                        if let Err(e) = crate::post_request(result_url.clone(), body.to_string(), "").await {
                                            log::warn!("Portun: no se pudo enviar el resultado del script: {e:?}");
                                        }
                                    }
                                });
                            }
                        }
                        // Portun: inventario de software y actualizaciones (a pedido o cada 12 h)""", '// Portun: scripts firmados por la consola')
