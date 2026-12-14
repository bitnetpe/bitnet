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
