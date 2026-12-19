"""Native banks and shoals. The silhouette, fins and painted scales come
from the game's original m11 fish. Each school is still one mesh / one draw.

An idle resource holds station in a current. The fish advance in short
bursts, roll, sink and recover at different phases, not in lockstep around
a regular polygon. A few crests break the same water plane as the backs.
"""
from math import cos, radians, sin, tau

import bpy
import numpy as np

from m11_fish_school import fish, skin_material
from pbr_craft import UV_NAME


# Each row runs from nose to tail. The smaller herrings keep in close
# parallel ranks, mackerel follow the leader down a loose S curve.
# (station in tiles, heading, body length, phase in turns)
BANK = (
    (-.411, .085, -10., .307, .12), (-.093, .007, -9., .249, .31),
    (.240, -.016, 6., .315, .47), (.419, .139, 15., .258, .73),
    (-.199, .164, -13., .286, .21), (.127, .132, -6., .277, .41),
    (-.274, -.096, -22., .292, .93), (.053, -.167, -6., .265, .66),
)
CHANNEL = (
    (-.304, .208, -39., .408, .11), (.086, .025, -5., .407, .26),
    (.365, .193, 34., .337, .49), (-.217, -.066, -29., .360, .71),
    (.205, -.201, -3., .449, .84), (.031, .267, -15., .325, .58),
)
# Key changes land on actual 30 Hz VAT samples. A fractional sample at the
# tail can pop even when the loop's first and last frames match.
FRAMES = 120
KEYS = 40


def swim(shape, entry, deep, i, time):
    x, y, turn, length, phase = entry
    t, flank, height = shape.T
    u = time*tau
    p = phase*tau
    surge = u*2-p
    # The spine follows the stroke later at the tail. Preserve its length
    # as the caudal fin swings, rather than stretching the whole silhouette.
    beat = tau*(.89*t - (5+i % 3)*time) + p + .42*sin(surge)
    flex = (.006+(.089 if deep else .094)*t*t)*np.sin(beat)
    run = t-.44 - .75*flex**2
    roll = .25*sin(u*3+p) + .15*sin(surge)
    lateral = flank*cos(roll) - height*sin(roll) + flex
    lift = height*cos(roll) + flank*sin(roll) + .039*run*sin(surge+.51)
    yaw = radians(turn) + .10*cos(u+p) + .081*sin(surge)
    x += .032*sin(u-.43*y) + .024*cos(surge) + .009*sin(3*u+p)
    y += .019*cos(u-x) + .012*sin(surge-.63)
    z = length*(-.038+.047*cos(surge)+.024*sin(3*u+p))
    return np.column_stack((x+length*(run*cos(yaw) - lateral*sin(yaw)),
                            y+length*(run*sin(yaw) + lateral*cos(yaw)),
                            z+length*lift))


def rings(entry, number, time):
    """Short tapered arcs which widen, break up and sink below the sheet.

    Their endpoints are always below the water, even at the top of a swell.
    No new material, translucent surface or render-side effect is needed.
    """
    x, y, a, length, phase = entry
    pulse = tau*(2*time-phase-.24)
    arc = radians(a) + number*2.63
    radius = length*(.35+.17*sin(pulse))
    z = .014*cos(pulse)-.008
    points = []
    for i in range(9):
        t = i/8.
        yaw = arc+(t-.5)*(1.58 if number else 2.16)
        width = .0013+.009*sin(t*tau*.5)**2
        for side in (-.5,.5):
            r = radius+width*side
            points.append((x+.044*sin(tau*time)-.053+r*cos(yaw),
                           y+.019*cos(tau*time)+.79*r*sin(yaw),
                           z-.009*abs(t*2-1.)**4+.0018*sin(3.*i+number)))
    return np.asarray(points)


def school(deep):
    name = "deep_fish" if deep else "shore_fish"
    school = CHANNEL if deep else BANK
    form, faces, uv, groups = [], [], [], []
    for x, y, a, length, phase in school:
        fish(form, faces, uv, groups, (x, y, 0., a, length), phase*tau, deep)
    forms = [np.asarray(form[first:end]) for first, end, *_ in groups]
    crests = [(school[k], n) for k in ((0, 4, 2) if deep else (0, 2, 7)) for n in range(2)]
    # A glint samples the silver of the existing belly; avoid degenerate UVs.
    for _ in crests:
        base = len(uv)
        for j in range(9):
            uv.extend(((.27+.014*j, .118), (.27+.014*j, .138)))
            if j:
                k = base+j*2
                faces.append((k-2, k-1, k+1, k))

    def pose(t):
        bodies = [swim(shape, entry, deep, i, t) for i, (shape, entry) in enumerate(zip(forms, school))]
        wakes = [rings(e, n, t) for e, n in crests]
        return np.concatenate(bodies+wakes).astype(np.float32)

    # Split the round snout and peduncle caps as well: Blender cannot
    # generate a tangent frame for a mesh with any n-gons.
    triangles = [(poly[0], b, c) for poly in faces for b, c in zip(poly[1:], poly[2:])]
    # The mesh pivot is at the low point of its bind pose. The *node*
    # carries the offset from river bed (-.12 / -.42) to waterline (+.29).
    rest = pose(0)
    origin = np.array([0., 0., rest[:, 2].min()], np.float32)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata((rest-origin).tolist(), [], triangles)
    mesh.update()
    layer = mesh.uv_layers.new(name=UV_NAME)
    for poly in mesh.polygons:
        poly.use_smooth = True
        for j in poly.loop_indices:
            layer.data[j].uv = uv[mesh.loops[j].vertex_index]
    body = bpy.data.objects.new(name, mesh)
    body.location.z = (.71 if deep else .41) + float(origin[2])
    bpy.context.collection.objects.link(body)
    mesh.materials.append(skin_material(name))
    body.shape_key_add(name="Basis")
    for j in range(1, KEYS):
        key = body.shape_key_add(name=f"Current {j:02d}")
        key.data.foreach_set("co", (pose(j/KEYS)-origin).ravel())
        for k in sorted({0, j-1, j, j+1, KEYS}):
            key.value = float(k == j)
            key.keyframe_insert(data_path="value", frame=k*FRAMES//KEYS)
    action = mesh.shape_keys.animation_data.action
    action.name = "idle"
    # Linear keys preserve convex weights, including the wrap to rest.
    for curve in action.layers[0].strips[0].channelbags[0].fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
    animation = mesh.shape_keys.animation_data
    animation.action = None
    track = animation.nla_tracks.new()
    track.name = "idle"
    track.strips.new("idle", 0, action)
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.frame_start = 0
    scene.frame_end = FRAMES
    scene.frame_set(0)
    return body
