"""Genera los PNG/ICO/ICNS de Portun a partir de los SVG (usa Chrome sin ventana para dibujar el SVG)."""
import pathlib, subprocess, sys, tempfile
from PIL import Image
HERE = pathlib.Path(__file__).parent.resolve(); OUT = HERE / 'assets'; OUT.mkdir(exist_ok=True)
CHROME = r'C:\Program Files\Google\Chrome\Application\chrome.exe'

def render(svg, size):
    with tempfile.TemporaryDirectory() as d:
        html = pathlib.Path(d) / 'i.html'; png = pathlib.Path(d) / 'i.png'
        html.write_text(f'<html><body style="margin:0;background:transparent"><img src="{(HERE / svg).as_uri()}" '
                        f'style="display:block;width:{size}px;height:{size}px"></body></html>', encoding='utf-8')
        subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1',
                        '--default-background-color=00000000', f'--window-size={size},{size}', f'--screenshot={png}', html.as_uri()],
                       check=True, capture_output=True)
        return Image.open(png).convert('RGBA').crop((0, 0, size, size)).copy()

big = render('portun-isotipo.svg', 1024)
def master(n): return big.resize((n, n), Image.LANCZOS)
micro = {k: render(f'portun-16{k}.svg', 16) for k in ('', '-conectado', '-inactivo')}

# Iconos de 16 px: variante micro; desde 20 px, el isotipo completo.
def ico(path, sizes, micro16):
    imgs = [micro16 if s == 16 else master(s) for s in sizes]
    imgs[-1].save(path, sizes=[(s, s) for s in sizes], append_images=imgs[:-1])
ico(OUT / 'icon.ico', [16, 20, 24, 32, 40, 48, 64, 96, 128, 256], micro[''])
for k, img in micro.items():                                   # bandeja: 16 micro + 32/48 isotipo
    ico(OUT / f'tray{k}.ico', [16, 24, 32, 48], img)
for n in (16, 24, 32, 48, 64, 128, 256, 512, 1024): master(n).save(OUT / f'portun-{n}.png')
for k, img in micro.items(): img.save(OUT / f'portun-16{k}-micro.png')
master(1024).save(OUT / 'portun.icns')                         # macOS (Pillow arma los tamaños)
# Android (mipmap) e iOS: carpetas de referencia; hoy no se compilan esas plataformas.
for name, n in (('mdpi', 48), ('hdpi', 72), ('xhdpi', 96), ('xxhdpi', 144), ('xxxhdpi', 192)):
    p = OUT / 'android' / f'mipmap-{name}'; p.mkdir(parents=True, exist_ok=True); master(n).save(p / 'ic_launcher.png')
ios = Image.new('RGB', (1024, 1024), (14, 17, 22)); ios.paste(big, (0, 0), big); (OUT / 'ios').mkdir(exist_ok=True); ios.save(OUT / 'ios' / 'AppIcon-1024.png')
# Imagen para tarjetas/redes 1200x630: isotipo + nombre (texto con fuente del sistema)
from PIL import ImageDraw, ImageFont
card = Image.new('RGB', (1200, 630), (14, 17, 22)); card.paste(master(300), (110, 165), master(300))
d = ImageDraw.Draw(card)
try: f1, f2 = ImageFont.truetype('segoeuib.ttf', 120), ImageFont.truetype('segoeui.ttf', 40)
except OSError: f1 = f2 = ImageFont.load_default()
d.text((470, 200), 'Portun', font=f1, fill=(244, 241, 234)); d.text((474, 360), 'Tus llaves. Tus servidores. Tu control.', font=f2, fill=(200, 116, 58))
card.save(OUT / 'portun-social-1200x630.png')
print('escritos en', OUT)
