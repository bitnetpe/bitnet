"""Isotipo de Portun: escribe los SVG maestros y una página de vista previa."""
import math, pathlib
OUT = pathlib.Path(__file__).parent
OBS, COBRE, VERDE, MARFIL, ACERO = '#0E1116', '#B8652A', '#0F766E', '#F4F1EA', '#5B6472'

def squircle(size, n=5.0, steps=180):
    """Supereclipse |x|^n + |y|^n = 1, centrada, como trazo SVG."""
    h = size / 2; pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps; c, s = math.cos(t), math.sin(t)
        pts.append((h + h * math.copysign(abs(c) ** (2 / n), c), h + h * math.copysign(abs(s) ** (2 / n), s)))
    return 'M' + ' L'.join(f'{x:.2f} {y:.2f}' for x, y in pts) + ' Z'

# Cursor clásico (punta arriba, borde izquierdo recto), en unidades; se gira 180° para que la punta quede abajo.
CURSOR = [(0, 0), (0, 100), (24, 77), (40, 112), (56, 105), (40, 70), (72, 70)]
def cursor_down(tip_x, tip_y, k):
    return 'M' + ' L'.join(f'{tip_x - x * k:.1f} {tip_y - y * k:.1f}' for x, y in CURSOR) + ' Z'

CURSOR_B = [(0, 0), (0, 100), (26, 76), (72, 70)]   # solo la punta, sin cola
def cursor_down_b(tip_x, tip_y, k):
    return 'M' + ' L'.join(f'{tip_x - x * k:.1f} {tip_y - y * k:.1f}' for x, y in CURSOR_B) + ' Z'

def master(variant='A'):
    # Portón: rectángulo con remate de medio punto. Hueco: ojo de cerradura (círculo) cuyo
    # cuerpo es un cursor invertido: la base de la cerradura termina en la punta del cursor.
    arch = 'M282 868 V470 A230 230 0 0 1 742 470 V868 Z'
    if variant == 'A':
        k = 2.0; hole = f'<circle cx="512" cy="450" r="84"/><path d="{cursor_down(512 + 36 * k, 760, k)}"/>'
    else:
        k = 2.6; hole = f'<circle cx="512" cy="440" r="88"/><path d="{cursor_down_b(512 + 30 * k, 762, k)}"/>'
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" role="img" aria-label="Portun">
  <defs><mask id="ojo"><rect width="1024" height="1024" fill="#fff"/><g fill="#000">{hole}</g></mask></defs>
  <path d="{squircle(1024)}" fill="{OBS}"/>
  <path d="{arch}" fill="{COBRE}" mask="url(#ojo)"/>
</svg>
'''

def micro(dot):
    # 16 px: arco limpio + punto central, alineados a la rejilla de píxeles.
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="16" height="16" shape-rendering="geometricPrecision">
  <rect width="16" height="16" rx="3.5" fill="{OBS}"/>
  <path d="M4 13.5 V8 A4 4 0 0 1 12 8 V13.5" fill="none" stroke="{COBRE}" stroke-width="2"/>
  <circle cx="8" cy="9" r="1.75" fill="{dot}"/>
</svg>
'''

files = {'portun-isotipo.svg': master('A'), 'portun-16.svg': micro(COBRE),
         'portun-16-conectado.svg': micro('#14B8A6'), 'portun-16-inactivo.svg': micro(ACERO)}
for n, s in files.items(): (OUT / n).write_text(s, encoding='utf-8', newline='\n')

def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True); return (la + 0.05) / (lb + 0.05)
pairs = [(COBRE, OBS), (VERDE, OBS), ('#14B8A6', OBS), (ACERO, OBS), (OBS, MARFIL), (ACERO, MARFIL), (COBRE, MARFIL), (VERDE, MARFIL), ('#FFFFFF', COBRE), ('#FFFFFF', VERDE)]
rows = ''.join(f'<tr><td><span style="background:{b};color:{a};padding:2px 8px">Aa</span></td><td>{a} sobre {b}</td><td>{ratio(a, b):.2f}:1</td></tr>' for a, b in pairs)
sizes = ''.join(f'<figure><img src="{f}" width="{s}" height="{s}"><figcaption>{v} {s}px</figcaption></figure>' for v, f in (('', 'portun-isotipo.svg'),) for s in (256, 128, 64, 48, 32, 24))
micro_row = ''.join(f'<figure><img src="{n}" width="{s}" height="{s}" style="image-rendering:pixelated"><figcaption>{n.split(".")[0].replace("portun-16", "16px")} ×{s // 16}</figcaption></figure>'
                    for n in ('portun-16.svg', 'portun-16-conectado.svg', 'portun-16-inactivo.svg') for s in (16, 64))
(OUT / 'vista-previa.html').write_text(f'''<!DOCTYPE html><html lang="es"><meta charset="utf-8"><title>Portun · isotipo</title>
<style>body{{font:14px system-ui;background:{MARFIL};color:{OBS};margin:24px}} .row{{display:flex;gap:20px;align-items:flex-end;flex-wrap:wrap;margin:12px 0 24px}}
figure{{margin:0;text-align:center}} figcaption{{color:{ACERO};font-size:12px}} .dark{{background:{OBS};color:{MARFIL};padding:16px;border-radius:12px}}
td{{padding:3px 10px}} h1{{margin:0}} .tag{{color:{ACERO}}}</style>
<h1>Portun</h1><div class="tag">Tus llaves. Tus servidores. Tu control.</div>
<div class="row">{sizes}</div>
<div class="row dark">{sizes}</div>
<div class="row">{micro_row}</div>
<table>{rows}</table></html>
''', encoding='utf-8', newline='\n')
print('escritos:', ', '.join(files), 'vista-previa.html')
