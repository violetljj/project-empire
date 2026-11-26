"""Paint six tileable sRGB terrain swatches with Blender's bundled NumPy."""

import argparse
import math
from pathlib import Path
import struct
import sys
import zlib

import numpy as np


SIZE = 1024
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
    moisture = noise(rng, 4, 5)
    lean = noise(rng, 6, 7)
    swath = X + Y + .055*lean
    tufts = noise(rng, 37, 17, swath, Y)
    bristles = noise(rng, 176, 51, swath + .009*tufts, Y)
    field = .50 + .22*moisture + .12*lean + .15*tufts + .085*bristles
    image = gradient(field, [(47,76,59), (73,99,63), (99,122,69), (127,141,76), (158,155,90)])
    for _ in range(1550):
        x, y = rng.uniform(0, SIZE, 2)
        h = rng.uniform(5, 16)
        base = image[int(y), int(x)].copy()
        tilt = -.35 + lean[int(y), int(x)]*.8 + rng.uniform(-.45, .45)
        for index in range(rng.integers(2, 5)):
            fan = index * .38 - .48
            height = h * rng.uniform(.58, 1.08)
            sx = x + fan * h * .4
            tip = (sx + (tilt + fan) * height, y - height)
            width = rng.uniform(.9, 1.8)
            elbow = (sx + .3*(tip[0]-sx) - width, y - height*.47)
            pigment = base + rng.uniform(-.85, 1.15)*np.array([29, 26, 15])
            ink(image, [(sx-width, y), elbow, tip, (sx+width, y-1)], pigment, .84)
    for _ in range(57):
        x, y = rng.uniform(0, SIZE, 2)
        chip(image, rng, x, y, rng.uniform(1.6, 4), [(72,81,51), (121,124,84), (144,143,96)])
    return image


def dirt(rng):
    dust = noise(rng, 5, 5)
    warp = .025*noise(rng, 3, 5) + .004*noise(rng, 9, 8)
    track = X + Y + warp
    # Paired wheel grooves: a dark floor, a dusty lip and breaks where silt collects.
    distance = np.abs((track+.5) % 1 - .5) - .135
    floor = np.exp(-np.square(distance/.014))
    lip = np.exp(-np.square((distance-.025)/.011))
    worn = np.clip(.55 + .84*noise(rng, 7, 5), 0, 1)
    grain = noise(rng, 69, 40, track+.01*dust, Y)
    clay = .51 + .17*dust + .14*noise(rng, 15, 16) + .10*grain
    clay += worn*(.09*lip - .13*floor) + .038*noise(rng, 214, 143, track, Y)
    image = gradient(clay, [(104,79,62), (135,99,71), (161,121,84), (183,147,105), (202,169,125)])
    for _ in range(380):
        x, y = rng.uniform(0, SIZE, 2)
        chip(image, rng, x, y, rng.uniform(1.3, 7.3), [(114,87,68), (150,127,99), (179,154,118)])
    for _ in range(285):
        x, y = rng.uniform(0, SIZE, 2)
        w, h = rng.uniform(3, 13), rng.uniform(.6, 2)
        ink(image, [(x-w,y+h), (x-w*.1,y-h*.6), (x+w,y-h), (x+w*.2,y+h*.5)], (130,95,72), .4)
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
    bedding = Y-X + .052*warp
    strata = noise(rng, 14, 51, X, bedding)
    flakes = noise(rng, 48, 156, X, bedding+.006*strata)
    seam = np.cos(math.tau*(16*bedding + .065*strata))
    quartz = np.maximum(seam, 0)**14 * np.maximum(0, strata)
    stone = .30 + .42*value + .23*relief + .11*strata + .10*warp + .05*flakes + .085*quartz
    stone -= .32*np.exp(-np.square(joint/.042))
    stone += .20*np.exp(-np.square((joint-.089)/.046)) * np.clip(.55-relief, 0, 1)
    image = gradient(stone, [(66,68,67), (100,95,91), (129,121,108), (153,144,125), (182,171,146)])
    lichen = .68*noise(rng, 7, 8) + .32*noise(rng, 70, 62)
    damp = np.exp(-np.square(joint/.19)) * np.clip(lichen*2.8-.22, 0, .76)
    moss = gradient(.50+.36*flakes+.15*strata, [(66,78,57), (91,100,67), (127,130,79)])
    return image + damp[..., None]*(moss-image)


def sand(rng):
    broad = noise(rng, 5, 4)
    shifted = Y + .089*noise(rng, 3, 3) + .015*noise(rng, 7, 5)
    phase = math.tau * (14*shifted + 2*X)
    crest = np.maximum(0, np.cos(phase)) ** 5
    trough = np.maximum(0, np.cos(phase+.64)) ** 4
    clear = np.clip(.54 + .65*noise(rng, 5, 6), .06, .95)
    ripples = (crest - trough) * clear
    silt = noise(rng, 31, 151, X, shifted)
    flecks = noise(rng, 155, 119)
    value = .53 + .17*broad + .30*ripples + .068*silt + .033*flecks
    image = gradient(value, [(161,132,97), (189,156,109), (214,183,131), (231,204,153), (244,222,177)])
    for _ in range(105):
        x, y = rng.uniform(0, SIZE, 2)
        chip(image, rng, x, y, rng.uniform(1.2, 3.4), [(155,139,111), (188,175,149), (224,212,180)])
    return image


def meadow(rng):
    # Flower colonies have clear green breathing room. Their centres and every
    # petal are painted in wrapped coordinates, including colonies on the edge.
    image = grass(rng) * np.array([.97, 1.035, .99])
    for _ in range(85):
        cx, cy = rng.uniform(0, SIZE, 2)
        for _ in range(rng.integers(3, 11)):
            x, y = (cx, cy) + rng.normal(0, 10, 2)
            span = rng.uniform(2.1, 4.3)
            turn = rng.uniform(0, math.tau)
            for j in range(3):
                a = turn + j*math.tau/3
                dx, dy = span*math.cos(a), span*math.sin(a)
                ink(image, [(x,y), (x+.6*dx-.45*dy,y+.6*dy+.45*dx), (x+dx,y+dy),
                            (x+.6*dx+.45*dy,y+.6*dy-.45*dx)], (88+j*7,126+j*5,74), .93)
    groups = [((118,148,163), (167,190,202), (211,176,93)),
              ((209,201,155), (235,227,183), (193,149,58)),
              ((194,145,58), (231,182,76), (146,103,45))]
    for _ in range(69):
        center = rng.uniform(0, SIZE, 2)
        mod = rng.choice([0, 1, 1, 2])
        shade, bloom, heart = groups[mod]
        for _ in range(rng.integers(3,9)):
            x, y = center + rng.normal(0, rng.uniform(7,23), 2)
            h = rng.uniform(4,11)
            ink(image,[(x-1.0,y+h),(x-.15,y),(x+.8,y+h*.74)], (74,94,58), .9)
            ink(image,[(x,y+h*.79),(x+3.9,y+h*.23),(x+1.8,y+h*.81)],(138,151,80), .88)
            radius = rng.uniform(2.6,5.6)
            n = 4 if mod==0 else 5
            phase = rng.uniform(0,math.tau)
            for j in range(n):
                a = phase + math.tau*j/n
                dx,dy=radius*math.cos(a),radius*math.sin(a)
                points=[(x,y),(x+.66*dx-.38*dy,y+.48*dy+.28*dx),
                        (x+dx,y+.76*dy),(x+.64*dx+.38*dy,y+.49*dy-.29*dx)]
                ink(image, points, shade if j==0 else bloom)
            ink(image,[(x-.8,y),(x,y-.65),(x+.8,y),(x,y+.62)],heart)
    return image


def snow(rng):
    # Bent, interrupted wind lips give snow relief without high-contrast
    # speckling. Integer periods keep both the drift field and its slope seamless.
    broad = noise(rng, 4, 4)
    drift = noise(rng, 10, 6, X+.046*noise(rng,4,4), Y+.028*noise(rng,6,5))
    wind = X + 2*Y + .30*noise(rng, 4, 3) + .022*noise(rng, 12, 8)
    wave = np.sin(math.tau*4*wind + 1.1*drift)
    falloff = np.clip(.40+.85*noise(rng,6,7),.05,.85)
    crest = np.maximum(wave, 0)**5
    lee = np.maximum(np.sin(math.tau*4*wind+1.1*drift+.58),0)**4
    crust = noise(rng, 56, 156, X, wind)
    light = .60 + .21*broad + .14*drift + .044*crust + falloff*(.22*crest-.18*lee)
    image = gradient(light, [(149,169,192),(174,194,210),(207,219,226),(235,239,234),(251,249,234)])
    for _ in range(55):
        x, y = rng.uniform(0, SIZE, 2)
        if broad[int(y), int(x)] > .13:
            continue
        for _ in range(rng.integers(1, 5)):
            px, py = (x, y) + rng.normal(0, 10, 2)
            span = rng.uniform(1.9, 6.5)
            chip(image, rng, px, py, span, [(130,149,161), (151,158,158), (185,191,187)])
            ink(image, [(px-span,py), (px-.46*span,py-.39*span), (px+.45*span,py-.42*span),
                        (px+.25*span,py-.17*span)], (221,229,230))
    for _ in range(310):
        x,y = rng.uniform(0,SIZE,2)
        w = rng.uniform(.8,4.1)
        tone = (241,242,229) if rng.random()<.65 else (176,195,201)
        ink(image,[(x-w,y+.35*w),(x-.2*w,y-.23*w),(x+w,y-.38*w),(x+.13*w,y+.14*w)],
            tone,rng.uniform(.30,.74))
    return image


def write_png(path, rgb):
    height, width, channels = rgb.shape
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    # The PNG Sub filter compresses neighbouring brush tones efficiently.
    deltas = rgb.copy()
    deltas[:, 1:] -= rgb[:, :-1]
    rows = b''.join(b'\x01' + row.tobytes() for row in deltas)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' +
                     chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, {3:2,4:6}[channels], 0, 0, 0)) +
                     chunk(b'sRGB', b'\x00') + chunk(b'IDAT', zlib.compress(rows, 8)) + chunk(b'IEND', b''))


PAINTERS = (('grass', grass), ('dirt_path', dirt), ('cliff_rock', cliff),
            ('shallow_sand', sand), ('meadow_flowers', meadow), ('snow', snow))


def read_tile(path):
    import imbuf
    buffer = imbuf.load(str(path))
    try:
        if tuple(buffer.size) not in {(512, 512), (SIZE, SIZE)}:
            raise ValueError(f"Expected a 512 or {SIZE} px square terrain tile at {path}")
        with buffer.with_buffer() as view:
            return np.asarray(view)[::-1, :, :3].copy()
    finally:
        buffer.free()


def main(directory, only=None, skip_previews=False, previews=None, source_root=None):
    available = {name for name, _ in PAINTERS}
    selected = available if only is None else set(only)
    if not selected or not selected <= available:
        raise ValueError(f"Unknown or empty terrain selection: {sorted(selected - available)}")
    directory.mkdir(parents=True, exist_ok=True)
    tiles = []
    for index, (name, painter) in enumerate(PAINTERS):
        path = directory / f"{name}.png"
        if name in selected:
            # Keep the seed tied to the full palette, including in a one-tile build.
            rng = np.random.default_rng(411 + index)
            paint = painter(rng)
            tile = np.clip(np.rint(paint), 0, 255).astype('uint8')
            write_png(path, tile)
        elif not skip_previews:
            tile = read_tile(path if path.is_file() else (source_root or directory) / path.name)
        if not skip_previews:
            # A two-by-two repeat fits each sample, including older source tiles.
            step = tile.shape[0] // 256
            swatch = tile.reshape(256, step, 256, step, 3).mean((1, 3)).astype('uint8')
            tiles.append(np.tile(swatch, (2, 2, 1)))
    print(f'[blender-gen] Painted {len(selected)} periodic terrain tiles -> {directory}')
    if skip_previews:
        return
    preview = np.empty((1048, 1568, 3), dtype='uint8')
    preview[:] = (52, 45, 39)
    for index, swatch in enumerate(tiles):
        i, j = divmod(index, 3)
        top, left = 8 + i*520, 8 + j*520
        preview[top:top+512, left:left+512] = swatch
    preview_dir = previews or Path(__file__).resolve().parents[1] / 'previews'
    preview_dir.mkdir(parents=True, exist_ok=True)
    write_png(preview_dir / 'terrain.png', preview)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("textures", type=Path)
    parser.add_argument("--only")
    parser.add_argument("--skip-previews", action="store_true")
    parser.add_argument("--previews-dir", type=Path)
    parser.add_argument("--source-root", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    main(args.textures.resolve(), args.only.split(",") if args.only is not None else None,
         args.skip_previews, args.previews_dir, args.source_root)
