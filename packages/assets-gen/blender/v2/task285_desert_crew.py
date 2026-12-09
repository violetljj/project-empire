"""Seated caravan master, tailored around the game's male base face."""
from math import cos, sin, tau
from pathlib import Path

import bpy
import numpy as np

from building_fittings import team_cloth
from mesh import activate, mesh, plain
from single_mesh import Glb
from task264_galleon import LINEN, spar


FACE = Path(__file__).resolve().parent / "authoring/sources/human-base-male/human-base-rigged.glb"


def garment(name, center, rings, material, warp=0, sides=12):
    """A biased wrap cut; each ring specifies height, half widths and a fore/aft shift."""
    x, y, z = center
    vertices = []
    for level, width, depth, sweep in rings:
        for i in range(sides):
            a = tau * i / sides
            fold = 1 + warp * cos(5 * a)
            vertices.append((x + width * fold * cos(a), y + sweep + depth * fold * sin(a),
                             z + level))
    end = len(vertices) - sides
    faces = [tuple(reversed(range(sides))), tuple(range(end, end + sides))]
    for row in range(0, end, sides):
        for i in range(sides):
            a, b = row + i, row + (i + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    return mesh(name, vertices, faces, material, smooth=True)


def face(center, skin):
    # Use real eyes, brow, cheek and nose proportions from the authored male;
    # the neck and scalp are enclosed by the coat collar and head wrap.
    source = Glb(FACE)
    primitive, = source.document["meshes"][0]["primitives"]
    vertices = source.array(primitive["attributes"]["POSITION"])[:, (0, 2, 1)].copy()
    vertices[:, 1] *= -1
    triangles = source.array(primitive["indices"]).reshape(-1, 3)
    height = vertices[triangles][:, :, 2]
    chosen = triangles[((height > 1.539) & (height < 1.74)).all(1)]
    points, remap = np.unique(np.round(vertices[chosen].reshape(-1, 3), 5), axis=0, return_inverse=True)
    x, y, z = center
    points = (points - (0, 0, 1.54)) * .245 + (x, y - .011, z + .166)
    model = mesh("Caravan master face from approved male base", points.tolist(),
                 remap.reshape(-1, 3).tolist(), skin, smooth=True)
    activate(model)
    modifier = model.modifiers.new("Face at the carriage scale", "DECIMATE")
    modifier.ratio = .26
    bpy.ops.object.modifier_apply(modifier=modifier.name)


def seated_master(x, y, z, coat):
    center = (x, y, z)
    skin = plain("Sun-browned caravan master", (.347, .157, .076), .78)
    leather = plain("Dark leather slippers", (.105, .049, .024), .79)
    wrap = plain("Unbleached shoulder shawl", (.63, .51, .33), .86)
    for side in (-1, 1):
        foot = (x + side * .031, y - .076, z - .015)
        garment("Turned leather slipper", foot,
                [(0,.021,.044,-.01),(.015,.020,.039,-.008),(.027,.015,.018,.004)], leather, sides=8)
    garment("Gathered lap of seated travelling robe", center,
            [(.004,.059,.032,-.071),(.032,.060,.034,-.068),(.088,.067,.087,-.036),
             (.106,.047,.059,-.012)], coat, .075)
    garment("Tapered linen riding coat", center,
            [(.073,.050,.040,0),(.103,.043,.032,0),(.140,.058,.035,-.005),
             (.158,.045,.026,-.008),(.169,.024,.021,-.009)], coat, .040)
    garment("Woven indigo team sash", center, [(.091,.050,.038,-.003),
            (.105,.047,.035,-.002)], team_cloth())
    garment("Unbleached shoulder shawl", center, [(.142,.059,.035,-.006),
            (.159,.049,.029,-.007),(.175,.029,.024,-.010)], wrap, .031)
    for side in (-1, 1):
        shoulder = (x + side*.044, y-.009, z+.144)
        elbow = (x+side*.060, y-.012, z+.099)
        wrist = (x+side*.035, y-.065, z+.104)
        spar("Kaftan dropped sleeve", shoulder, elbow, .023, .018, coat)
        spar("Kaftan lower sleeve", elbow, wrist, .019, .014, coat)
        spar("Master's resting hand", wrist, (x+side*.025,y-.076,z+.101), .012, .009, skin)
    face(center, skin)
    for i, (rx, ry) in enumerate(((.031,.031),(.036,.035),(.034,.034),(.026,.027))):
        ridge = z + .201 + .006 * i
        levels = [(-.003,rx*.93,ry*.93,0),(.004,rx,ry,-.001),(.008,rx*.87,ry*.88,0)]
        turban = garment("Layer of wound linen turban", (x,y-.013,ridge), levels, LINEN)
        for v in turban.data.vertices:
            v.co.z += (v.co.x-x) * (.15 if i%2 else -.17)
    return center
