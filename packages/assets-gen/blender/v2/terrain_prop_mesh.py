"""Surface UVs and small solids for the launch-map terrain props."""

from math import cos, sin, tau

from mathutils import Vector

from mesh import UV_SURFACE, mesh


def part(name, points, faces, material, *, uv=None, wind=None, smooth=False):
    obj = mesh(name, points, faces, material, auto_uv=uv is None, smooth=smooth)
    data = obj.data
    if uv is not None:
        layer = data.uv_layers.new(name=UV_SURFACE)
        for loop in data.loops:
            layer.data[loop.index].uv = uv[loop.vertex_index]
    else:
        layer = data.uv_layers[UV_SURFACE]
        values = [tuple(slot.uv) for slot in layer.data]
        low = [min(p[i] for p in values) for i in range(2)]
        span = [max(1e-6, max(p[i] for p in values) - low[i]) for i in range(2)]
        for slot, value in zip(layer.data, values, strict=True):
            slot.uv = tuple(.06 + .88 * (v - lo) / scale for v, lo, scale in zip(value, low, span, strict=True))
    if wind is not None:
        layer = data.uv_layers.new(name="Wind")
        for loop in data.loops:
            layer.data[loop.index].uv = (wind[loop.vertex_index], 0)
        data.uv_layers.active_index = 0
        data.uv_layers[UV_SURFACE].active_render = True
    return obj


def stem(name, line, radii, wind, surface, sides=4):
    line = [Vector(p) for p in line]
    points, uv, weights = [], [], []
    for i, (point, radius) in enumerate(zip(line, radii, strict=True)):
        tangent = (line[min(i+1, len(line)-1)] - line[max(0, i-1)]).normalized()
        side = tangent.cross(Vector((0, 0, 1)) if abs(tangent.z) < .90 else Vector((1, 0, 0))).normalized()
        other = tangent.cross(side)
        for j in range(sides):
            phase = tau * j / sides
            points.append(point + radius * (cos(phase) * side + sin(phase) * other))
            uv.append((.15+.70*j/sides, i/(len(line)-1)))
            weights.append(wind[i])
    end = len(points) - sides
    faces = [tuple(range(sides-1, -1, -1)), tuple(range(end, end+sides))]
    for row in range(len(line)-1):
        for i in range(sides):
            a, b = row*sides+i, row*sides + (i+1) % sides
            faces.append((a, b, b+sides, a+sides))
    return part(name, points, faces, surface, uv=uv, wind=weights, smooth=True)


def blade(name, line, widths, wind, axis, surface, *, ridge=.22):
    """Curved leaf with two sides of a raised midrib, welded to one tip."""
    line = [Vector(p) for p in line]
    points, uv, weights = [], [], []
    for i, (point, width) in enumerate(zip(line[:-1], widths, strict=True)):
        tangent = (line[i+1] - line[max(0, i-1)]).normalized()
        side = (axis - tangent * tangent.dot(axis)).normalized()
        if side.length_squared < .001:
            side = tangent.cross(Vector((0, 0, 1))).normalized()
        crest = side.cross(tangent) * width * ridge
        points.extend((point - width*side, point + crest, point + width*side))
        uv.extend((u, i/(len(line)-1)) for u in (.05, .50, .95))
        weights.extend((wind[i],)*3)
    end = len(points)
    points.append(line[-1])
    uv.append((.50, 1))
    weights.append(wind[-1])
    faces = [(j, j+3, j+4, j+1) for i in range(len(line)-2) for j in (i*3, i*3+1)]
    faces.extend(((end-3, end, end-2), (end-2, end, end-1)))
    return part(name, points, faces, surface, uv=uv, wind=weights, smooth=True)
