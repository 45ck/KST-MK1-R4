"""Read the printed PDF coordinates independently of the plot construction."""
from hashlib import sha256
from pathlib import Path

import fitz
import numpy as np

BASE = Path(__file__).resolve().parent
UNIT = 25.4 / 72


def require(flag, detail):
    if not flag:
        raise ValueError(detail)


def dimensions(pdf, xyz, digest):
    require(len(pdf) == 3, 'Expected three pages')
    for i, page in enumerate(pdf):
        shape = np.array([page.rect.width, page.rect.height]) * UNIT
        require(np.max(abs(shape - [210, 297])) < .001, 'A4 size')
        require(digest[:12] in page.get_text(), 'Stale R5 fingerprint')
        for x0, y0, x1, y1, *_ in page.get_text('words'):
            require(min(x0*UNIT, y0*UNIT, 210-x1*UNIT, 297-y1*UNIT) > 9, 'Text near edge')
        paths = np.array([list(x['rect']) for x in page.get_drawings()]) * UNIT
        expected = [[13, 37, 143, 276], [13, 261, 143, 261],
                    [148, 74, 198, 74], [149, 81, 149, 131],
                    [78, 37.5, 78, 44], [78, 254, 78, 261]]
        if i == 2:
            expected += [[28, 44, 128, 254], [83, 37.5, 83, 44], [83, 254, 83, 261]]
        for line in expected:
            require(np.min(np.max(abs(paths - line), axis=1)) < .001, 'Wrong guide or cut path')
        images = page.get_image_info(xrefs=True)
        if i == 2:
            require(not images, 'Window should be vector only')
            continue
        require(len(images) == 1, 'Expected one projection per card')
        info = images[0]
        c = np.exp(1j*np.deg2rad([0, 12.21][i]))
        x = np.real((xyz[:, 0] + 1j*xyz[:, 1]) * c)
        box = np.asarray(info['bbox']) * UNIT
        predicted = [78+x.min()/10, 254-np.ptp(xyz[:, 2])/10, 78+x.max()/10, 254]
        require(np.max(abs(box-predicted)) < .001, 'Image scale or alignment')
        pix = fitz.Pixmap(pdf, info['xref'])
        pixels = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        ink = pixels[:, :, 0] < 250
        require(all(m.any() for m in (ink[0], ink[-1], ink[:, 0], ink[:, -1])),
                'Ink does not span the labelled area')
        require(0.2 < ink.mean() < 0.95, 'Missing or solid image')


def main():
    model = BASE.parents[1]/'fit'/'r5.npz'
    with np.load(model, allow_pickle=False) as data:
        xyz = data['xyz'].reshape(-1, 3).astype(float)
    digest = sha256(model.read_bytes()).hexdigest()
    with fitz.open(BASE/'Kestrel-Tabletop.pdf') as doc:
        doc[2].set_mediabox(fitz.Rect(0, 0, 209 / UNIT, 297 / UNIT))
        try:
            dimensions(doc, xyz, digest)
        except ValueError as exc:
            require(str(exc) == 'A4 size', 'Unexpected negative-control failure')
        else:
            raise RuntimeError('Failed to reject a changed paper size')
    with fitz.open(BASE/'Kestrel-Tabletop.pdf') as doc:
        dimensions(doc, xyz, digest)
    print('PASS. Rejected wrong page size. Both projected ink bounds, the aperture, '
          'six rulers and registration marks match the current R5 file.')


if __name__ == '__main__':
    main()
