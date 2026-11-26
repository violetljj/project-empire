"""Paint four tileable sRGB terrain swatches with Blender's bundled NumPy."""

import math
from pathlib import Path
import struct
import sys
import zlib

import numpy as np


SIZE = 512
Y, X = np.indices((SIZE, SIZE), dtype=float)
X, Y = (X + 0.5) / SIZE, (Y + 0.5) / SIZE


def noise(rng, nx, ny, x=X, y=Y):
    """Periodic smooth value noise; opposite edges share the same lattice."""
    knots = rng.uniform(-1, 1, (ny, nx))
    u, v = x * nx, y * ny
    i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    a, b = u - i, v - j
    a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
    near = (1 - a) * knots[j % ny, i % nx] + a * knots[j % ny, (i + 1) % nx]
    far = (1 - a) * knots[(j + 1) % ny, i % nx] + a * knots[(j + 1) % ny, (i + 1) % nx]
    return near * (1 - b) + far * b


def gradient(t, stops):
    t = np.clip(t, 0, 1)
    keys = np.linspace(0, 1, len(stops))
    return np.stack([np.interp(t, keys, channel) for channel in zip(*stops)], axis=-1)


def ink(image, points, pigment, opacity=1):
    """Antialiased convex brush dab. Reads and writes wrap around both axes."""
    pts = np.asarray(points, dtype=float)
    lo = np.floor(pts.min(axis=0) - 1).astype(int)
    hi = np.ceil(pts.max(axis=0) + 1).astype(int)
    y, x = np.mgrid[lo[1]:hi[1]+1, lo[0]:hi[0]+1]
    x, y = x + 0.5, y + 0.5
    edges = np.roll(pts, -1, axis=0) - pts
    order = np.sign(np.sum(pts[:, 0] * edges[:, 1] - pts[:, 1] * edges[:, 0]))
    cover = np.ones(x.shape)
    for (px, py), (dx, dy) in zip(pts, edges):
        cover = np.minimum(cover, 0.5 + order * (dx * (y - py) - dy * (x - px)) / max(1e-6, math.hypot(dx, dy)))
    alpha = (opacity * np.clip(cover, 0, 1))[..., None]
    yi, xi = np.floor(y).astype(int) % SIZE, np.floor(x).astype(int) % SIZE
    image[yi, xi] += alpha * (np.asarray(pigment) - image[yi, xi])


def chip(image, rng, x, y, length, palette):
    shade, body, lip = palette
    w = length
    h = w * rng.uniform(0.38, 0.7)
    ink(image, [(x-w, y+1), (x-w*.45, y-h*.7), (x+w*.53, y-h), (x+w, y+.3), (x+w*.2, y+h), (x-w*.6, y+h*.65)], shade)
    ink(image, [(x-w, y), (x-w*.45, y-h*.88), (x+w*.5, y-h*1.08), (x+w*.85, y-.15), (x+w*.13, y+h*.45), (x-w*.62, y+h*.37)], body)
    ink(image, [(x-w*.83, y-.15*h), (x-w*.47, y-.80*h), (x+w*.47, y-h), (x+w*.07, y-.53*h)], lip, .8)


def grass(rng):
    field = .48 + .31*noise(rng, 5, 5) + .19*noise(rng, 13, 11) + .11*noise(rng, 68, 47)
    image = gradient(field, [(67,77,49), (90,103,59), (108,121,65), (130,138,72), (147,146,80)])
    for _ in range(720):
        x, y = rng.uniform(0, SIZE, 2)
        h = rng.uniform(2, 8.3)
        base = image[int(y), int(x)].copy()
        tilt = rng.uniform(-.8, .35)
        for index in range(rng.integers(2, 5)):
            fan = index * .35 - .45
            height = h * rng.uniform(.58, 1.08)
            sx = x + fan * h * .4
            tip = (sx + (tilt + fan) * height, y - height)
            pigment = np.clip(base + rng.choice([-1, 1]) * np.array([21, 20, 13]), 0, 255)
            ink(image, [(sx-.9, y), tip, (sx+.85, y-.3)], pigment, .83)
    for _ in range(46):
        x, y = rng.uniform(0, SIZE, 2)
        chip(image, rng, x, y, rng.uniform(1.6, 4), [(72,81,51), (121,124,84), (144,143,96)])
    return image


def dirt(rng):
    broad = noise(rng, 4, 6)
    grain = noise(rng, 43, 67)
    furrow = noise(rng, 16, 4, X + .032*noise(rng, 4, 3), Y)
    image = gradient(.50 + .25*broad + .18*furrow + .15*grain, [(111,79,57), (142,103,72), (162,124,84), (183,143,98), (197,159,115)])
    for _ in range(175):
        x, y = rng.uniform(0, SIZE, 2)
        chip(image, rng, x, y, rng.uniform(1.4, 5.5), [(109,82,64), (149,129,108), (184,157,125)])
    for _ in range(215):
        x, y = rng.uniform(0, SIZE, 2)
        w, h = rng.uniform(2.4, 8), rng.uniform(.5, 1.6)
        ink(image, [(x-w,y+h), (x-w*.1,y-h*.6), (x+w,y-h), (x+w*.2,y+h*.5)], (130,95,72), .6)
    return image


def cliff(rng):
    """A faulted, stratified rock bed. F1/F2 separate the polygonal slabs."""
    warp = noise(rng, 8, 8)
    u, v = (X + .028*warp) * 7, (Y - X + .038*noise(rng, 6, 7)) * 13
    ix, iy = np.floor(u).astype(int), np.floor(v).astype(int)
    dx, dy, values = rng.uniform(.16, .84, (3, 13, 7))
    first = np.full(X.shape, np.inf)
    second = first.copy()
    value, relief = np.zeros_like(X), np.zeros_like(X)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            cx, cy = ix + ox, iy + oy
            row, col = cy % 13, cx % 7
            a, b = u - cx - dx[row, col], v - cy - dy[row, col]
            d = np.hypot(a, b)
            win = d < first
            second = np.minimum(second, np.where(win, first, d))
            first = np.minimum(d, first)
            value = np.where(win, values[row, col], value)
            relief = np.where(win, .7*a - .6*b, relief)
    joint = second - first
    strata = noise(rng, 13, 37, X, Y-X)
    stone = .30 + .42*value + .23*relief + .10*strata + .09*warp
    stone -= .32*np.exp(-np.square(joint/.042))
    stone += .20*np.exp(-np.square((joint-.089)/.046)) * np.clip(.55-relief, 0, 1)
    return gradient(stone, [(67,67,68), (103,99,96), (130,124,113), (151,146,129), (180,173,148)])


def sand(rng):
    broad = noise(rng, 5, 4)
    shifted = Y + .15*noise(rng, 3, 3) + .017*noise(rng, 9, 6)
    phase = 2 * np.pi * (17*shifted + 2*X)
    crest = np.maximum(0, np.cos(phase)) ** 6
    trough = np.maximum(0, np.cos(phase+.5)) ** 5
    ripples = (crest - trough) * (.35 + .65*(1+noise(rng, 5, 6))/2)
    value = .53 + .17*broad + .26*ripples + .11*noise(rng, 95, 91)
    image = gradient(value, [(158,128,95), (184,153,109), (206,177,132), (223,198,153), (235,213,172)])
    for _ in range(105):
        x, y = rng.uniform(0, SIZE, 2)
        chip(image, rng, x, y, rng.uniform(1.2, 3.4), [(155,139,111), (188,175,149), (224,212,180)])
    return image


def write_png(path, rgb):
    height, width, _ = rgb.shape
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = b''.join(b'\x00' + row.tobytes() for row in rgb)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' +
                     chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) +
                     chunk(b'sRGB', b'\x00') + chunk(b'IDAT', zlib.compress(rows, 8)) + chunk(b'IEND', b''))


def main(directory):
    directory.mkdir(parents=True, exist_ok=True)
    tiles = []
    for seed, (name, painter) in enumerate([('grass', grass), ('dirt_path', dirt), ('cliff_rock', cliff), ('shallow_sand', sand)]):
        rng = np.random.default_rng(411 + seed)
        paint = painter(rng) + rng.normal(0, .90, (SIZE, SIZE, 1))
        tile = np.clip(np.rint(paint), 0, 255).astype('uint8')
        write_png(directory / (name + '.png'), tile)
        # At half scale, a 2x2 repeat fits in one preview quadrant.
        swatch = tile.reshape(256, 2, 256, 2, 3).mean((1, 3)).astype('uint8')
        tiles.append(np.tile(swatch, (2, 2, 1)))
    preview = np.empty((1048, 1048, 3), dtype='uint8')
    preview[:] = (52, 45, 39)
    for index, swatch in enumerate(tiles):
        i, j = divmod(index, 2)
        top, left = 8 + i*520, 8 + j*520
        preview[top:top+512, left:left+512] = swatch
    preview_dir = Path(__file__).resolve().parents[1] / 'previews'
    preview_dir.mkdir(parents=True, exist_ok=True)
    write_png(preview_dir / 'terrain.png', preview)
    print(f'[blender-gen] Painted 4 periodic terrain tiles -> {directory}')


if __name__ == '__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]))
