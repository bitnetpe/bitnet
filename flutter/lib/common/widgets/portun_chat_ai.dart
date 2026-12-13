// Portun: traducción del chat con la IA de la consola (el programa no guarda claves).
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
