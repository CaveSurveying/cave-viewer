"""A scanned drawing's tiles: the fit, and a drawing at more than one size.

    python -m unittest discover -s tests
"""
import json
import os
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw

from caveviewer.drawn import scan
from caveviewer.drawn.scan_geo import Geo

A, B = 8, complex(-8000, -16000)       # 8 pixels a metre, E 1000 N 2000 at the drawing's corner


def drawing(path, size):
    """A plan 100 m square: a frame, a cross and a passage, drawn at size pixels."""
    im = Image.new('RGB', (size, size), 'white')
    d = ImageDraw.Draw(im)
    k = size / 800
    d.ellipse([300 * k, 300 * k, 500 * k, 500 * k], fill=(230, 160, 60))
    d.rectangle([20 * k, 20 * k, 780 * k, 780 * k], outline='black', width=max(1, round(3 * k)))
    d.line([0, 0, size, size], fill='black', width=max(1, round(4 * k)))
    d.line([0, size, size, 0], fill='black', width=max(1, round(4 * k)))
    im.save(path)


class Cfg:
    def __init__(self, d):
        self.d = d

    def at(self, p):
        return os.path.join(self.d, p)


class Fit(unittest.TestCase):
    def test_blend_as_each_point_would(self):
        tmp = tempfile.mkdtemp()
        f = os.path.join(tmp, 'x.fit')
        local = {'4,8': [8.02, 0.01, -8010, -16020], '5,8': [7.98, -0.01, -7990, -15990]}
        json.dump({'drawing': [800, 800], 'cell': 250.0, 'global': [A, 0, B.real, B.imag], 'local': local}, open(f, 'w'))
        g = Geo(f)
        rng = np.random.default_rng(1)
        e, n = rng.uniform(1000, 1500, 500), rng.uniform(2000, 2300, 500)
        a, b = g.params(e, n)
        for k in range(0, 500, 37):          # each point on its own: the same blend
            a1, b1 = g.params(e[k:k + 1], n[k:k + 1])
            self.assertAlmostEqual(abs(a[k] - a1[0]), 0, places=9)
            self.assertAlmostEqual(abs(b[k] - b1[0]), 0, places=6)
        g.local = {}
        a, b = g.params(e, n)
        self.assertTrue(np.all(a == A) and np.all(b == B))


class Sizes(unittest.TestCase):
    def build(self, size):
        tmp = tempfile.mkdtemp()
        drawing(os.path.join(tmp, 'plan.png'), size)
        json.dump({'drawing': [800, 800], 'cell': 250.0, 'global': [A, 0, B.real, B.imag], 'local': {}}, open(os.path.join(tmp, 'plan.fit'), 'w'))
        site = os.path.join(tmp, 'site')
        os.makedirs(site)
        json.dump({'origin': [1000, 1900, 0]}, open(os.path.join(site, 'scene.json'), 'w'))
        scan.build(Cfg(tmp), {'name': 'Plan', 'drawn': {'image': 'plan.png', 'fit': 'plan.fit'}}, site)
        return site, json.load(open(os.path.join(site, 'drawn', 'meta.json')))

    def test_fitted_size(self):
        site, m = self.build(800)          # 0.125 m a pixel: no sharper than the close-up tiles
        self.assertTrue(m['tiles0'] and m['tiles1'])
        self.assertNotIn('tiles2', m)

    def test_drawn_out_bigger(self):
        _, small = self.build(800)
        site, m = self.build(1600)         # the same plan at twice the size, on the same fit
        self.assertEqual(m['level2'], 0.0625)
        self.assertTrue(m['tiles2'])
        self.assertEqual(m['paper'], small['paper'])          # (in the same place)
        self.assertEqual(sorted(m['tiles1']), sorted(small['tiles1']))
        # the crossing lines' middle is where the fit puts it, on the closest tiles too:
        # E 1050 N 1950, the drawing's middle...
        span2 = m['tile'] * m['level2']
        x, y = 1050 - 1000 - m['x0'], m['y0'] - (1950 - 1900)
        I, J = int(x // span2), int(y // span2)
        t = np.asarray(Image.open(os.path.join(site, 'drawn', '2', f'{I}_{J}.webp')).convert('L'))
        px, py = int((x - I * span2) / m['level2']), int((y - J * span2) / m['level2'])
        self.assertLess(t[py - 8:py + 8, px - 8:px + 8].min(), 100)     # ...is inked


if __name__ == '__main__':
    unittest.main()
