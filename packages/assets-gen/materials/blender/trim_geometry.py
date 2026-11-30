"""Blender sculpt masters for the architectural trim atlases."""

import json
from math import cos, pi, sin, tau
from pathlib import Path
import sys

from trim_shapes import block, half_round, prism, repeats, rivet, tube

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from trim_civ_recipes import BANDS_BY_ID
from trim_expansion_geometry import expansion_geometry

SCULPTS = json.loads((ROOT / "trim_relief.json").read_text(encoding="utf-8"))
WESTERN_STONE = frozenset(("eave_stone_dentil", "door_arch_quoin", "window_lancet_moulding", "window_mullion"))


def woven_stitches(name, width, y, z, count, copies, surface, *, size=0.012):
    for x, _ in repeats(width, count, copies):
        points = [(x + 0.005*(t-0.5), y+(t-0.5)*size, z+0.0038*sin(pi*t)) for t in (0, .18, .4, .6, .82, 1)]
        tube(name, points, 0.00165, surface, sides=7)


def western(name, w, h, copies, materials, bounds):
    stone, _, metal = materials
    first, last = bounds
    if name == "eave_stone_dentil":
        profile = [(-h*.39, -.003), (-h*.39, .010), (-h*.31, .010), (-h*.25, .022),
                   (h*.19, .022), (h*.29, .051), (h*.45, .051), (h*.45, -.003)]
        prism("Sloped cornice and drip edge", first, last, profile, stone, bevel=.0038)
        for x, pitch in repeats(w, 9, copies):
            profile = [(-h*.34, -.003), (-h*.34, .025), (-h*.22, .057),
                       (h*.16, .057), (h*.24, .038), (h*.24, -.003)]
            prism("Square stone dentil", x-pitch*.30, x+pitch*.30, profile, stone, bevel=.005)
    elif name == "door_arch_quoin":
        for x, pitch in repeats(w, 7, copies):
            section = [(-h*.39, -.003), (-h*.39, .019), (-h*.23, .049),
                       (h*.24, .049), (h*.38, .023), (h*.38, -.003)]
            prism("Deep chamfered voussoir", x-pitch*.467, x+pitch*.467, section, stone, bevel=.0042)
    elif name == "window_lancet_moulding":
        ogee = [(-1, .004), (-.88, .015), (-.63, .016), (-.46, .024), (-.26, .044),
                (0, .053), (.26, .048), (.45, .035), (.58, .020), (.79, .017), (1, .009)]
        section = [(-h*.47, 0)] + [(y*h*.47, z) for y,z in ogee] + [(h*.47, 0)]
        prism("Lancet ogee with stepped fillets", first, last, section, stone, bevel=.0014)
        for y in (-h*.30, h*.30):
            half_round("Carved perimeter bead", first, last, y, .008, .013, stone)
    elif name == "window_mullion":
        for sign in (-1, 1):
            profile = sorted([(sign*y*h, z) for y,z in ((.19,.006),(.23,.025),(.31,.025),(.41,.036),(.48,.036))])
            prism("Recessed mullion side return", first, last, [(profile[0][0],0), *profile, (profile[-1][0],0)], stone, bevel=.0029)
        profile = [(-h*.155, -.003), (-h*.155, .020), (-h*.075, .050),
                   (h*.075, .050), (h*.155, .020), (h*.155, -.003)]
        prism("Deep chamfered central mullion", first, last, profile, stone, bevel=.0038)
    else:
        profile = [(-h*.45, 0), (-h*.45, .010), (-h*.23, .026),
                   (h*.24, .026), (h*.45, .011), (h*.45, 0)]
        prism("Chamfered oak threshold", first, last, profile, stone, bevel=.004)
        for x,_ in repeats(w, 10, copies):
            rivet(x, 0, .026, .011, metal)


def steppe(name, w, h, copies, materials, bounds):
    body, fibre, metal = materials
    first, last = bounds
    if name == "eave_lashed_rope":
        block("Eave timber", first, last, -h*.44, h*.44, 0, .016, body, .004)
        turns = round(w/.042)
        slices = turns * (1 + copies*2) * 10
        for y in (-h*.17, h*.17):
            for strand in range(3):
                points = []
                for i in range(slices + 1):
                    x = first + (last - first) * i / slices
                    phase = tau*((x/w)*turns + strand/3)
                    points.append((x, y + .0042*cos(phase), .023 + .0042*sin(phase)))
                tube("Three-ply hemp", points, .0038, fibre)
        for x,_ in repeats(w, 15, copies):
            points = [(x+.022*(t-.5), h*.64*(t-.5), .016+.017*sin(pi*t)) for t in (0,.11,.24,.37,.5,.63,.76,.89,1)]
            tube("Binding over the paired ropes", points, .0032, fibre)
    elif name == "eave_rolled_felt":
        half_round("Rolled felt hem", first, last, h*.045, h*.31, .002, body, aspect=.56)
        half_round("Fold under the felt lip", first, last, -h*.22, h*.072, .002, body, aspect=.57)
        woven_stitches("Sewn hem", w, -h*.205, .009, 18, copies, fibre)
        woven_stitches("Sewn hem", w, h*.26, .025, 18, copies, fibre)
    elif name == "door_felt_strap":
        block("Felt surround", first, last, -h*.39, h*.39, 0, .008, body)
        section = [(-h*.30, .006), (-h*.30, .014), (-h*.19, .039),
                   (h*.19, .039), (h*.30, .016), (h*.30, .006)]
        prism("Folded shoulder of padded felt strap", first, last, section, fibre, bevel=.0028)
        for sign in (-1, 1):
            woven_stitches("Raised cord stitches", w, sign*h*.163, .038, 22, copies, body, size=.009)
        for x,_ in repeats(w, 10, copies):
            rivet(x, 0, .039, .009, metal)
    else:
        profile = [(-h*.48, 0), (-h*.48, .013), (-h*.34, .036), (h*.31, .036),
                   (h*.48, .015), (h*.48, 0)]
        prism("Chamfered larch beam", first, last, profile, body, bevel=.0047)
        for x,_ in repeats(w, 6, copies):
            for strand in range(4):
                points = []
                for i in range(27):
                    t = i/26
                    z = .014+.027*min(1, sin(pi*t)*2.0)
                    shift = .0014*sin(tau*7*t+strand*.75)
                    points.append((x+(strand-1.5)*.008+.024*(t-.5)+shift, h*.91*(t-.5), z))
                tube("Leather and cord tie", points, .0037, fibre)


def make_band(name, width, height, materials, copies=1):
    extent = (copies + .5)*width
    if name in WESTERN_STONE:
        block("Recessed mortar bed", -extent, extent, -height*.55, height*.55, -.016, -.008, materials[0], 0)
        for x, pitch in repeats(width, 4, copies):
            half = pitch / 2 - .004
            block("Half-metre square-dressed ashlar", x-half, x+half, -height*.53, height*.53,
                  -.009, 0, materials[0], .002)
    else:
        block("Continuous low substrate", -extent, extent, -height*.55, height*.55, -.016, 0, materials[0], 0)
    if name in SCULPTS["west_europe"]:
        western(name, width, height, copies, materials, (-extent, extent))
    elif name in SCULPTS["steppe_nomad"]:
        steppe(name, width, height, copies, materials, (-extent, extent))
    else:
        expansion_geometry(BANDS_BY_ID[name], width, height, copies, materials, (-extent, extent))
