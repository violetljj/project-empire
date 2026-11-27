"""Paint six tileable sRGB terrain swatches with Blender's bundled NumPy."""

import argparse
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


# The swatch grid is the art-direction contract: row, column, patches per axis,
# and the fraction of broad lighting retained from the painting.
SWATCHES = {
    'grass': (0, 0, 7, .40), 'dirt_path': (0, 2, 7, .42),
    'cliff_rock': (1, 0, 5, .62), 'shallow_sand': (1, 1, 6, .52),
    'meadow_flowers': (0, 1, 7, .38), 'snow': (1, 2, 6, .48),
}


def read_rgb(path):
    import imbuf
    image = imbuf.load(str(path))
    try:
        with image.with_buffer() as view:
            return np.asarray(view)[::-1, :, :3].copy()
    finally:
        image.free()


def smooth_base(image, radius):
    """Estimate broad illumination independently of the high-frequency brushwork."""
    for axis in (0, 1):
        pad = [(0, 0)] * 3
        pad[axis] = (radius + 1, radius)
        summed = np.pad(image, pad, mode='reflect').cumsum(axis=axis, dtype=np.float64)
        low, high = [slice(None)] * 3, [slice(None)] * 3
        low[axis], high[axis] = slice(None, -2*radius-1), slice(2*radius+1, None)
        image = (summed[tuple(high)] - summed[tuple(low)]) / (2*radius+1)
    return image.astype(np.float32)


def bilinear(image, x, y, wrap=False):
    h, w = image.shape[:2]
    if not wrap:
        x, y = np.clip(x, 0, w-1), np.clip(y, 0, h-1)
    ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - ix)[..., None], (y - iy)[..., None]
    nx, ny = (ix+1) % w, (iy+1) % h
    ix, iy = ix % w, iy % h
    upper = image[iy, ix] * (1-fx) + image[iy, nx] * fx
    lower = image[ny, ix] * (1-fx) + image[ny, nx] * fx
    return (upper * (1-fy) + lower * fy).astype(np.float32)


def source_studies(panel, retain, reverse):
    base = smooth_base(smooth_base(panel, 19), 23)
    panel = panel - (1-retain) * (base - base.mean(axis=(0, 1)))
    h, w = panel.shape[:2]
    studies = []
    for zoom, slope in ((1.0, 0), (.87, -.08), (1.12, .07)):
        y, x = np.indices((round(h*zoom), round((w-.1*h)*zoom)), dtype=np.float32)
        x = .05*h + x/zoom + slope*(y/zoom - h/2)
        study = bilinear(panel, x, y/zoom)
        studies.append(study)
        if reverse:
            studies.append(study[:, ::-1])
    return studies


def minimum_cut(error):
    """Trace the cheapest continuous join through a full-resolution contact strip."""
    height, width = error.shape
    parents = np.zeros((height, width), dtype=np.int8)
    columns = np.arange(width)
    costs = error.copy()
    margin = max(2, width//10)
    costs[:, :margin] = costs[:, -margin:] = np.inf
    prior = costs[0]
    for y in range(1, height):
        padded = np.pad(prior, 1, constant_values=np.inf)
        neighbors = np.stack((padded[:-2], prior, padded[2:]))
        choices = np.argmin(neighbors, axis=0)
        parents[y] = choices-1
        prior = costs[y] + neighbors[choices, columns]
    path = np.empty(height, dtype=int)
    path[-1] = prior.argmin()
    for y in range(height-1, 0, -1):
        path[y-1] = path[y] + parents[y, path[y]]
    return np.clip(.5 + (columns[None, :] - path[:, None]) / 3, 0, 1)


def choose_patch(studies, old, known, rng):
    h, w = known.shape
    yy, xx = np.nonzero(known[::5, ::5])
    yy, xx = yy*5, xx*5
    target = old[yy, xx]
    choices = []
    for _ in range(45 if len(yy) else 1):
        study = studies[rng.integers(len(studies))]
        sy = rng.integers(study.shape[0]-h+1)
        sx = rng.integers(study.shape[1]-w+1)
        score = np.abs(study[sy+yy, sx+xx] - target).mean() if len(yy) else 0
        choices.append((score * rng.uniform(.97, 1.03), study[sy:sy+h, sx:sx+w]))
    return min(choices, key=lambda choice: choice[0])[1]


def quilt(studies, cells, rng):
    """Close both wrapped edges during placement so cuts and brush strokes cross the tile origin."""
    canvas = np.zeros((SIZE, SIZE, 3), dtype=np.float32)
    filled = np.zeros((SIZE, SIZE), dtype=bool)
    grid = np.linspace(0, SIZE, cells+1, dtype=int)
    overlap = round(.31*SIZE/cells)
    for row, (y0, y1) in enumerate(zip(grid, grid[1:])):
        for col, (x0, x1) in enumerate(zip(grid, grid[1:])):
            area = np.ix_(np.arange(y0, y1+overlap) % SIZE, np.arange(x0, x1+overlap) % SIZE)
            old = canvas[area]
            patch = choose_patch(studies, old, filled[area], rng)
            error = np.mean((old-patch)**2, axis=2)
            alpha = np.ones_like(error)
            if col:
                alpha[:, :overlap] *= minimum_cut(error[:, :overlap])
            if col == cells-1:
                alpha[:, -overlap:] *= 1-minimum_cut(error[:, -overlap:])
            if row:
                alpha[:overlap] *= minimum_cut(error[:overlap].T).T
            if row == cells-1:
                alpha[-overlap:] *= 1-minimum_cut(error[-overlap:].T).T
            canvas[area] = old + (patch-old)*alpha[..., None]
            filled[area] = True
    return canvas


def paint_biome(name, board, rng):
    row, col, cells, retain = SWATCHES[name]
    h, w = board.shape[:2]
    # Discard boundary pixels so neighboring concept studies never enter the sampler.
    panel = board[row*h//2+6:(row+1)*h//2-6, col*w//3+6:(col+1)*w//3-6].astype(np.float32)
    plants = name in ('grass', 'meadow_flowers')
    image = quilt(source_studies(panel, retain, plants), cells, rng)
    wet, bend = noise(rng, 5, 4), noise(rng, 7, 5)
    image = bilinear(image, X*SIZE-.5+11*wet, Y*SIZE-.5+9*bend, wrap=True)
    if plants:
        image += np.array([-4, 5, 3]) + wet[..., None]*[5, 6, 2]
    elif name == 'dirt_path':
        # Interrupt the two compressed wheel marks where wind fills them with loose silt.
        phase = X + Y + .033*noise(rng, 3, 4)
        rut = abs((phase+.5) % 1-.5)-.104
        exposure = np.clip(.48 + .97*bend, 0, 1)
        relief = exposure*(4*np.exp(-((rut-.017)/.016)**2) - 11*np.exp(-(rut/.014)**2))
        image += relief[..., None]*[1, .83, .66]
    elif name == 'cliff_rock':
        image += wet[..., None]*[-1, 2, 3]
    elif name == 'snow':
        image += wet[..., None]*[-3, -1, 2]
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


def read_tile(path):
    tile = read_rgb(path)
    if tile.shape[:2] not in {(512, 512), (SIZE, SIZE)}:
        raise ValueError(f"Expected a 512 or {SIZE} px square terrain tile at {path}")
    return tile


def main(directory, only=None, skip_previews=False, previews=None, source_root=None):
    available = set(SWATCHES)
    selected = available if only is None else set(only)
    if not selected or not selected <= available:
        raise ValueError(f"Unknown or empty terrain selection: {sorted(selected - available)}")
    directory.mkdir(parents=True, exist_ok=True)
    tiles = []
    board = read_rgb(Path(__file__).resolve().parents[1] / 'concepts' / 'biome_textures_concept.png')
    for index, name in enumerate(SWATCHES):
        path = directory / f"{name}.png"
        if name in selected:
            # Keep the seed tied to the full palette, including in a one-tile build.
            rng = np.random.default_rng(411 + index)
            paint = paint_biome(name, board, rng)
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
