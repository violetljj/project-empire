"""Tile courses, worked joins and relief motifs for the six expansion civilizations."""

from math import cos, pi, sin, tau

from trim_shapes import block, half_round, mesh, prism, repeats, rivet, tube


def stamp(name, outline, z0, z1, material, bevel=.002):
    vertices = [(x, y, z) for z in (z0, z1) for x, y in outline]
    n = len(outline)
    faces = [tuple(range(n))[::-1], tuple(range(n, 2*n))]
    faces.extend((i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n))
    return mesh(name, vertices, faces, material, bevel=bevel)


def stamp_scaled(name, points, x, y, width, height, depth, material):
    return stamp(name, [(x+px*width, y+py*height) for px, py in points], -.002, depth, material)


def ring(name, x, size, z0, z1, radii, bore, material, square_bore=False):
    n = len(radii)
    vertices = []
    for z in (z0, z1):
        for outer in (True, False):
            for i, r in enumerate(radii):
                a = tau*i/n
                u, v = cos(a), sin(a)
                inner = bore[i] if isinstance(bore, tuple) else bore
                if square_bore:
                    inner /= max(abs(u), abs(v))
                radius = size*(r if outer else inner)
                vertices.append((x+u*radius, v*radius, z))
    faces = []
    for i in range(n):
        j = (i+1) % n
        faces.extend(((i, j, 2*n+j, 2*n+i), (n+i, 3*n+i, 3*n+j, n+j),
                      (i, n+i, n+j, j), (2*n+i, 2*n+j, 3*n+j, 3*n+i)))
    return mesh(name, vertices, faces, material, bevel=.0014)


def rail(name, bounds, height, depth, section, material, bevel=.002):
    profile = [(section[0][0]*height, -.002), *((y*height, z*depth) for y, z in section),
               (section[-1][0]*height, -.002)]
    return prism(name, *bounds, profile, material, bevel=bevel)


def roof(band, h, pitch, x, materials):
    body, _, metal = materials
    z = band.depth
    if band.sculpt == "cap_and_pan":
        pan = [(-.49, .45), (-.37, .32), (-.25, .19), (0, .10), (.25, .19), (.37, .32), (.49, .45)]
        profile = [(x-.49*pitch, -.001)] + [(x+u*pitch, v*z) for u,v in pan] + [(x+.49*pitch, -.001)]
        prism("Concave fired pan", -h*.47, h*.48, profile, body, bevel=.0017, along_y=True)
        arch = [(x+pitch*(.48+.21*cos(pi*i/14)), z*(.31+.63*sin(pi*i/14))) for i in range(15)]
        prism("Half cylinder cap tile", -h*.43, h*.47, arch, body, smooth=True, along_y=True)
        lip = [(x+pitch*(.48+.23*cos(pi*i/14)), z*(.33+.67*sin(pi*i/14))) for i in range(15)]
        prism("Rounded eave-end lip on the cap tile", -h*.49, -h*.39, lip, body, smooth=True, along_y=True)
    elif band.sculpt == "folded_seam":
        profile = [(-.49, .06), (.25, .06), (.31, .25), (.32, .78), (.39, 1), (.47, .67), (.48, .06)]
        outline = [(x-.49*pitch, -.001), *((x+pitch*u,z*v) for u,v in profile), (x+.48*pitch, -.001)]
        prism("Folded sheet and raised standing seam", -h*.49, h*.49, outline, body, bevel=.0012, along_y=True)
        rivet(x+pitch*.24, -h*.31, z*.10, .006, metal)
    elif band.sculpt == "reed_bundle":
        for dx in (-.27, .0, .29):
            reed_x = x + dx*pitch
            tube("Natural bound reed", [(reed_x, -h*.48, z*.36), (reed_x+.003, 0, z*.42),
                                         (reed_x-.002, h*.44, z*.30)], .010, body)
    else:
        for layer in (0, 1):
            center = x + pitch*.36*layer
            y = (-.47+.42*layer)*h
            section = [(y, z*.31), (y, z*(.67+.22*layer)), (y+h*.41, z*(.18+.34*layer)),
                       (y+h*.51, z*.12)]
            prism("Split shingle with tapered overlap", center-pitch*.47, center+pitch*.47, section, body, bevel=.0022)


def join(band, h, pitch, x, materials):
    body, detail, metal = materials
    z = band.depth
    kind = band.sculpt
    if kind == "tiered_corbel":
        for span, toe, end, low, high in ((.27,-.40,.36,0,.29), (.39,-.12,.43,.27,.67), (.44,.13,.49,.64,1)):
            block("Interlocked bracket tier", x-span*pitch, x+span*pitch, toe*h, end*h, low*z, high*z, body)
    elif kind == "forked_rafters":
        block("Tarred rafter heel", x-pitch*.29, x+pitch*.29, -h*.41, h*.39, 0, z*.51, body)
        for dx in (-.14, .14):
            tube("Split wooden rafter end", [(x+pitch*dx,-h*.40,z*.38),(x+pitch*dx,h*.39,z*.76)], .012, body, sides=6)
    elif kind == "tapered_corbel":
        points = ((-.40,.40),(-.32,-.31),(-.18,-.47),(.18,-.47),(.32,-.31),(.40,.40))
        stamp_scaled("Tapered structural bracket", points, x, 0, pitch, h, z, detail if band.accent else body)
    elif kind == "recessed_reveal":
        for side in (-1, 1):
            cx = x+side*pitch*.42
            block("Deep dressed reveal", cx-pitch*.057, cx+pitch*.057, -.43*h, .29*h, -.001, z, body, .004)
        block("Shadowed head lintel", x-.47*pitch, x+.47*pitch, .29*h, .45*h, -.001, z, body, .004)
    elif kind in ("voussoirs", "alternating_quoins", "masonry_teeth"):
        face = detail if band.accent and round((x + band.width/2)/pitch - .5) % 2 == 0 else body
        span = .31 if kind == "masonry_teeth" else .46
        points = ((-span,-.39),(span,-.39),(span*.86,.37),(-span*.86,.37))
        stamp_scaled("Chamfered course block", points, x, 0, pitch, h, z, face)
    elif kind in ("forged_strap", "long_hinge"):
        face = detail if band.accent else metal
        if kind == "long_hinge":
            points = ((-.45,-.11),(.21,-.11),(.46,0),(.21,.11),(-.45,.11))
            stamp_scaled("Forged hinge leaf", points, x, 0, pitch, h, z*.70, metal)
        for y in (-h*.21, h*.21):
            rivet(x, y, z-.006, .010, face)
    elif kind in ("square_lattice", "riveted_grid"):
        block("Straight muntin", x-pitch*.087, x+pitch*.087, -.43*h, .43*h, -.001, z*.93, body)
        if kind == "riveted_grid":
            for y in (-h*.34, h*.34):
                rivet(x, y, z-.006, .006, metal)
    else:
        for sign in (-1, 1):
            tube("Cross-lapped carved screen", [(x-pitch*.45,-h*.39*sign,z*.66),(x+pitch*.45,h*.39*sign,z*.66)], .010, body, sides=4)


def relief(band, h, pitch, x, materials):
    body, detail, _ = materials
    face = detail if band.accent else body
    z = band.depth
    kind = band.sculpt
    size = min(h*.39, pitch*.43)
    if kind == "pierced_star":
        bore = .36 if band.accent else (.58, .33)*8
        ring("Eight-point cast or sawn aperture", x, size, -.002, z, (1, .65)*8, bore, face)
    elif kind == "linked_discs":
        ring("Linked carved marble disc", x, size, -.002, z, (1,)*32, .51, face)
        block("Disc link", x+.82*size, x+.51*pitch, -h*.11, h*.11, -.002, z*.60, body)
    elif kind == "sun_disk":
        ring("Circular sun disk with deep centre", x, size*.71, -.002, z, (1,)*32, .41, face)
        for i in range(4):
            u, v = cos(pi*i/2), sin(pi*i/2)
            section = ((.61,-.155),(1.01,-.155),(1.01,.155),(.61,.155))
            outline = [(x+size*(u*a-v*b), size*(v*a+u*b)) for a, b in section]
            stamp("Square ray of the sun disc", outline, -.002, z*.93, face)
    elif kind == "forged_sprocket":
        ring("Eight-tooth maker mark with square bore", x, size, -.002, z, (1, 1, .73, .73)*8, .36, face, square_bore=True)
    elif kind == "mosaic_border":
        half_x, half_y = pitch*.055, h*.052
        for j, radius in enumerate((0, 1, 2, 3, 4)):
            for i in range(-radius, radius+1):
                px, py = x+i*pitch*.1095, (j-2)*h*.14
                tile = face if abs(i) in (radius, 0) else body
                block("Square tessera in radiating fan", px-half_x, px+half_x, py-half_y, py+half_y,
                      0, z*(.69+.15*((i-j)%3)), tile, .0015)
    elif kind == "wolf_jaw":
        points = ((-.45,.07),(-.19,.12),(-.02,.39),(.11,.26),(.42,.19),(.16,-.02),(.36,-.08),
                  (.13,-.21),(-.07,-.07),(-.35,-.09))
        stamp_scaled("Notched carved wolf head", points, x, 0, pitch, h, z, face)
    elif kind == "cloud_hook":
        for side in (-1, 1):
            spiral = []
            for i in range(30):
                t = i/29
                a = tau*.85*t
                r = 1-.78*t
                spiral.append((x+pitch*side*(.21+.22*r*cos(a)), h*side*.28*r*sin(a), z*.67))
            tube("Modeled rising cloud volute", spiral, min(.012, z*.28), face)
        block("Cloud bridge", x-pitch*.13, x+pitch*.13, -h*.055, h*.055, -.002, z*.88, face)
    else:
        path = ((-.49,-.18),(-.29,-.18),(-.29,.26),(.22,.26),(.22,-.08),(-.08,-.08),(-.08,.08),(.06,.08))
        if kind == "stepped_chevron":
            path = ((-.49,-.24),(-.34,-.24),(-.34,-.08),(-.18,-.08),(-.18,.08),(0,.08),(0,.26),
                    (.16,.26),(.16,.08),(.33,.08),(.33,-.08),(.49,-.08))
        tube("Cut geometric fret", [(x+u*pitch,v*h,z*.68) for u,v in path], min(.011, z*.29), face, sides=4)


SECTIONS = {
    "stepped_lintel": ((-.49,.12),(-.37,.12),(-.37,.38),(-.20,.38),(-.20,.66),(-.02,.66),
                       (-.02,1),(.48,1)),
    "heavy_rebate": ((-.49,.30),(-.31,.30),(-.31,.71),(-.15,1),(.38,1),(.49,.82)),
    "rounded_drip": ((-.48,.09),(-.40,.30),(-.27,.22),(-.17,.30),(-.12,.69),(.03,1),(.31,.94),(.48,.64)),
    "double_bead": ((-.49,.41),(-.39,.56),(-.27,.38),(-.14,.24),(.14,.24),(.27,.39),(.39,.56),(.49,.41)),
}
ROOFS = {"cap_and_pan", "folded_seam", "reed_bundle", "riven_shingle"}
JOINS = {"tiered_corbel", "tapered_corbel", "forked_rafters", "recessed_reveal", "voussoirs", "alternating_quoins",
         "masonry_teeth", "forged_strap", "long_hinge", "square_lattice", "riveted_grid", "diamond_lattice"}


def expansion_geometry(band, width, height, copies, materials, bounds):
    body, detail, metal = materials
    z = band.depth
    kind = band.sculpt
    if kind in SECTIONS:
        rail("Dressed full-length profile", bounds, height, z, SECTIONS[kind], body)
        if kind == "double_bead":
            for y in (-height*.26, height*.26):
                half_round("Marble half-round bead", *bounds, y, .018, z*.49, body, aspect=1.16)
        return

    if kind in ("square_lattice", "riveted_grid", "diamond_lattice", "reed_bundle"):
        for y in (-.34, .34):
            material = detail if band.accent else body
            block("Binding rail", *bounds, height*y-.008, height*y+.008, -.001, z*.96, material)
    elif kind == "forged_strap":
        plate = detail if band.accent else metal
        block("Forged strip with bevel", *bounds, -height*.32, height*.32, -.001, z*.73, plate)
    elif kind in ("tiered_corbel", "tapered_corbel", "masonry_teeth", "forked_rafters"):
        rail("Lintel above projecting blocks", bounds, height, z, ((.29,.20),(.34,.74),(.49,.74)), body)

    builder = roof if kind in ROOFS else join if kind in JOINS else relief
    for x, pitch in repeats(width, band.motifs, copies):
        builder(band, height, pitch, x, materials)
