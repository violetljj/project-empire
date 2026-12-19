"""The square city opening into the heavens, and the stair of the rising sun."""
from fortress_relief import standard


def silk(k, style, at, width, height, axis=(1., 0.)):
    """Ceremonial standards need heavier straps to carry the longer falls."""
    standard(k, style, at, width, height, axis)
    x, y, z = at
    a, b = axis
    for side in (-1, 1):
        u = side*.346*width
        k.beam((x+a*u, y+b*u, z+.016),
               (x+a*u+b*.028, y+b*u-a*.028, z-.069), .047, .031, 'gold')


def build(k, style):
    if style == 'east_asia':
        from wonder_cloud import palace
        palace(k)
    elif style == 'meso_sun':
        from wonder_horizon import mountain
        mountain(k)
    else:
        raise ValueError(style)
