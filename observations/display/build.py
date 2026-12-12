"""Make a calibrated tabletop display from the current R5 reference, in mm."""
from hashlib import sha256
from pathlib import Path
from math import cos, radians, sin

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

HERE = Path(__file__).resolve().parent
MODEL = HERE.parents[1] / 'fit' / 'r5.npz'
PDF = HERE / 'Kestrel-Tabletop.pdf'
DARK, TEAL, LIGHT, ORANGE = '#152F3A', '#006961', '#C2D3D3', '#A34119'
CX, TOP, FLOOR, FOOT = 78, 44, 254, 261
ANGLE = 12.21
DENSITY = 16  # Print pixels per mm. Set the final box from exact mesh extents.


def projection(xyz, degrees):
    c, s = cos(radians(degrees)), sin(radians(degrees))
    x, y, z = np.moveaxis(xyz, -1, 0)
    xy = np.stack([c*x - s*y, z], axis=-1) / 10
    return xy, (s*x + c*y).mean(axis=1)


def render(vertices, depth, rgb):
    """Orthographic display. Painter order affects interior ink only."""
    minimum = vertices.min((0, 1))
    width, height = vertices.max((0, 1)) - minimum
    w, h = round(width*DENSITY), round(height*DENSITY)
    pixels = np.rint((vertices-minimum) * [(w-1)/width, (h-1)/height]).astype(int)
    pixels[:, :, 1] = h-1-pixels[:, :, 1]
    image = Image.new('RGB', (w, h), 'white')
    draw = ImageDraw.Draw(image)
    pale = np.clip(0.64*rgb + np.array([65, 72, 77]), 0, 238).astype(np.uint8)
    for i in np.argsort(-depth, kind='stable'):
        draw.polygon(pixels[i].ravel().tolist(), fill=tuple(pale[i]))
    silhouette = image.getchannel('R').point(lambda x: 0 if x == 255 else 255)
    require(silhouette.getbbox() == (0, 0, w, h), 'Raster lost an extreme point')
    edge = silhouette.filter(ImageFilter.MinFilter(5))
    image.paste(DARK, mask=Image.fromarray(np.asarray(silhouette)-np.asarray(edge)))
    return image


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def build():
    with np.load(MODEL, allow_pickle=False) as data:
        xyz, rgb = data['xyz'].astype(float), data['rgb']
    require(xyz.shape == (len(rgb), 3, 3) and np.isfinite(xyz).all(), 'Invalid mesh')
    fingerprint = sha256(MODEL.read_bytes()).hexdigest()
    c = Canvas(str(PDF), pagesize=(210*mm, 297*mm), invariant=True, pageCompression=1)
    c.setTitle('Kestrel R5 | Tabletop display and gauge')
    c.setAuthor('Wayrest Technology and Kestrel contributors')

    def text(x, y, msg, size=8.5, font='Helvetica', color=DARK):
        require(x + stringWidth(msg, font, size)/mm < 201, 'Text overflow ' + msg)
        c.setFont(font, size)
        c.setFillColor(HexColor(color))
        c.drawString(x*mm, (297-y)*mm, msg)

    def note(y, msg):
        for ln in simpleSplit(msg, 'Helvetica', 8.5, 48*mm):
            text(149, y, ln)
            y += 4.3
        return y

    def small(y, msg):
        text(149, y, msg, 8, 'Helvetica-Bold', TEAL)

    def line(x1, y1, x2, y2, color=DARK, weight=0.16):
        c.setStrokeColor(HexColor(color))
        c.setLineWidth(weight*mm)
        c.line(x1*mm, (297-y1)*mm, x2*mm, (297-y2)*mm)

    def rect(x, y, w, h, color=DARK):
        c.setStrokeColor(HexColor(color))
        c.setLineWidth(.18*mm)
        c.rect(x*mm, (297-y-h)*mm, w*mm, h*mm)

    def tick(x, y1, y2, color=TEAL):
        line(x, y1, x, y2, color, .28)

    for page, title in enumerate(['Front view', 'Turned 12.21 degrees', 'Opening gauge'], 1):
        gauge = page == 3
        text(13, 14, 'KESTREL     /     R5     /     TABLETOP STUDY', 9, 'Helvetica-Bold', TEAL)
        text(149, 14, f'A4  /  1:10  /  0{page} OF 03', 8, 'Courier-Bold', TEAL)
        text(13, 26, title, 23, 'Helvetica-Bold')
        text(149, 23, 'Actual size   /   100%', 11, 'Helvetica-Bold')
        text(149, 28, 'No fit, shrink or borderless zoom.', 8)
        line(13, 32, 197, 32, LIGHT)
        rect(13, 37, 130, 239)
        text(17, 42, ('C   GAUGE' if gauge else ('A   FRONT' if page == 1 else 'B   TURNED')),
             8, 'Helvetica-Bold', TEAL)
        tick(CX, 37.5, 44)
        tick(CX, FLOOR, FOOT)
        if gauge:
            rect(28, TOP, 100, 210, ORANGE)
            tick(CX+5, 37.5, 44, ORANGE)
            tick(CX+5, FLOOR, FOOT, ORANGE)
            text(85, 42, '+5 mm', 7, 'Helvetica-Bold', ORANGE)
            text(85, 258.5, '+5 mm', 7, 'Helvetica-Bold', ORANGE)
            text(51, 146, 'REMOVE THIS WINDOW', 12, 'Helvetica-Bold', ORANGE)
            text(57, 153, '100.00 x 210.00 mm', 10, 'Courier-Bold')
        else:
            pts, depth = projection(xyz, 0 if page == 1 else ANGLE)
            left, bottom = pts.min((0, 1))
            right, top = pts.max((0, 1))
            width, height = right-left, top-bottom
            require(left > -64 and right < 64 and height < 210, 'Card too small')
            c.drawImage(ImageReader(render(pts, depth, rgb)), (CX+left)*mm, (297-FLOOR)*mm,
                        width*mm, height*mm)
            line(15, FLOOR, 141, FLOOR, TEAL)
            print(f'Card {page} spans {width:.6f} x {height:.6f} mm. '
                  f'Right gaps {50-right:.6f} and {45-right:.6f} mm.')
        c.setDash(2*mm, 1.5*mm)
        line(13, FOOT, 143, FOOT, TEAL)
        c.setDash()
        text(17, 270, 'Fold this foot back 90 degrees for upright display.', 9, 'Helvetica-Bold')
        text(13, 284, 'R5   /   '+fingerprint[:12]+'     Wayrest Technology and Kestrel contributors     CC BY 4.0', 7.5)
        text(149, 284, 'github.com/45ck/KST-MK1-R4', 8, 'Helvetica-Bold', TEAL)
        small(42, '01   CHECK THE PRINT')
        note(49, 'Use single-sided A4 card. Check both rulers before cutting. Each must read 50 mm between end ticks.')
        line(148, 74, 198, 74)
        line(149, 81, 149, 131)
        for i in range(11):
            length = 2 if i % 2 else 3.5
            tick(148+5*i, 74-length/2, 74+length/2)
            line(149-length/2, 81+5*i, 149+length/2, 81+5*i)
        text(155, 88, '50 mm each way', 9, 'Helvetica-Bold')
        text(155, 98, 'X   __________ mm')
        text(155, 108, 'Y   __________ mm')
        for i, msg in enumerate(simpleSplit('Reprint if either differs by over 0.25 mm.', 'Helvetica', 8.5, 40*mm)):
            text(155, 118+4.3*i, msg)
        if not gauge:
            small(144, '02   KEEP THE IMAGE')
            note(151, 'Cut the outside rectangle only. Keep the white card. For the comparison leave it flat. The two teal marks show the pivot axis.')
            small(183, '03   PREDICTED ON CARD')
            for i, (label, value) in enumerate([('Width', width), ('Height', height),
                                              ('Left of axis', -left), ('Right of axis', right)]):
                text(149, 191+i*6, label)
                text(177, 191+i*6, f'{value:6.2f} mm', 8, 'Courier-Bold')
            small(221, '04   CHECK THE GAPS')
            note(228, 'Place the cut gauge on top. Align the floor and both axis marks. Read the gap from the widest ink to the inside edge of the window.')
            note(254, 'Log results on sheet 03. After measuring, fold the foot and tape it to the desk if displaying upright.')
        else:
            small(144, '02   OPEN THE WINDOW')
            note(151, 'Cut the outer card and remove the inner rectangle along its centreline. Measure the window before use.')
            text(149, 174, 'W ________   H ________ mm', 8.5)
            small(184, '03   RIGHT GAP IN MM')
            note(191, 'Align floor edges. Match the card axis to teal for centre or orange for +5 mm. Log each right gap. Use a minus sign for overlap.')
            for i, label in enumerate(['Card      Centre       +5 mm','A        ______      ______','B        ______      ______']):
                text(149, 219+6*i, label, 8, 'Courier-Bold')
            small(243, '04   INTERPRET')
            note(250, 'Near-zero gaps may be smaller than printing and alignment errors. Keep uncertain results open. This checks only paper outlines.')
        c.showPage()
    c.save()
    print('R5 SHA-256', fingerprint)


if __name__ == '__main__':
    build()
