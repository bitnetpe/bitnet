"""Imágenes de la ventanita de carga del ejecutable portable/soporte rápido de Portun.

Escribe en assets/:
  portable-label.png  96x32: «Portun» (Inter Bold, marfil) sobre obsidiana.
  portable-spin.gif   200x200, 24 cuadros: arco cobre que gira sobre obsidiana (el programa lo reduce a 32x32).
  portable-vista.png  vista previa de la ventanita completa (226x98), solo para revisar.
Uso: python empaquetador.py   (necesita Pillow y la fuente Inter: C:/Windows/Fonts/Inter-Bold-slnt=0.ttf)
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OBS, COBRE, COBRE_CLARO, MARFIL, LINEA = (14, 17, 22), (184, 101, 42), (200, 116, 58), (244, 241, 234), (38, 45, 55)
OUT = Path(__file__).resolve().parent / 'assets'
FONT = 'C:/Windows/Fonts/Inter-Bold-slnt=0.ttf'

def label():
    s = 4  # dibuja a 4x y reduce, para bordes suaves
    im = Image.new('RGB', (96 * s, 32 * s), OBS)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(FONT, 19 * s)
    d.text((2 * s, 16 * s), 'Portun', font=f, fill=MARFIL, anchor='lm')
    return im.resize((96, 32), Image.LANCZOS)

def spinner():
    frames, n, S = [], 24, 200
    for k in range(n):
        im = Image.new('RGB', (S, S), OBS)
        d = ImageDraw.Draw(im)
        box = (30, 30, S - 30, S - 30)
        d.arc(box, 0, 360, fill=LINEA, width=18)
        a = k * 360 / n
        d.arc(box, a, a + 100, fill=COBRE_CLARO, width=18)
        frames.append(im.convert('P', palette=Image.ADAPTIVE, colors=32))
    return frames

def main():
    OUT.mkdir(exist_ok=True)
    lab = label(); lab.save(OUT / 'portable-label.png', optimize=True)
    fr = spinner()
    fr[0].save(OUT / 'portable-spin.gif', save_all=True, append_images=fr[1:], duration=40, loop=0, disposal=1)
    # Vista previa con la misma disposición que libs/portable/src/ui.rs (rejilla 7x3 de 32 px, borde 1 px).
    v = Image.new('RGB', (7 * 32 + 2, 3 * 32 + 2), LINEA)
    v.paste(Image.new('RGB', (7 * 32, 3 * 32), OBS), (1, 1))
    v.paste(fr[3].convert('RGB').resize((32, 32), Image.LANCZOS), (1 + 2 * 32, 1 + 32))
    v.paste(lab, (1 + 3 * 32, 1 + 32))
    v.resize((v.width * 3, v.height * 3), Image.NEAREST).save(OUT / 'portable-vista.png')
    print('escritos: portable-label.png, portable-spin.gif, portable-vista.png')

if __name__ == '__main__':
    main()
