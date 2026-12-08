"""Runtime mechanism states, in the same local coordinates as the pilot buildings."""
from math import cos, sin, tau
from mathutils import Matrix

from building_fittings import banner, foundation
from mesh import beam, box, material, mesh, plain
from task271_desert_kit import wall
from task274_pilot_buildings import pyramid


def pyramid_base(footprint, work):
    # The common lower court, masonry, stair and railings survive every upgrade.
    # The small altar in the standalone art pilot is not an upgrade tier.
    pyramid(1, footprint, work, bare_base=True)


def waterwheel(wood, copper):
    x, y, z, radius = .598, .35, .466, .408

    def rim(angle):
        return x, y + radius * cos(angle), z + radius * sin(angle)

    for index in range(10):
        angle = tau * index / 10
        paddle = rim(angle)
        beam("Lapped waterwheel rim", paddle, rim(angle + tau / 10), .082, .059, wood, bevel=.006)
        beam("Wood spoke between axle and rim", (x, y, z), paddle, .053, .051, wood, bevel=0)
        box("Water paddle", paddle, (.202, .107, .079), wood, bevel=.005)
    beam("Through axle", (x - .25, y, z), (x + .27, y, z), .084, .081, copper, bevel=.008)


def hearth_ash(tap_x):
    # Slumped, asymmetric heap, with a lower apron spilling onto the forecourt.
    outline = ((-.11,-.07),(-.20,-.12),(-.24,-.23),(-.203,-.31),(-.27,-.42),
               (-.218,-.48),(-.135,-.52),(-.045,-.59),(.061,-.61),(.134,-.56),
               (.139,-.49),(.254,-.42),(.25,-.31),(.182,-.25),(.164,-.13),(.08,-.07))
    ash = plain("Mineral streak in charcoal ash", (.118, .109, .094), .99)
    soot = plain("Banked grey charcoal at the foot", (.053, .050, .045), 1.)
    points = []
    for radius, z, bias in ((1., .064, 0.), (.82, .112, .015), (.49, .174, .039), (.20, .193, .063)):
        for i, (dx, dy) in enumerate(outline):
            variation = (.013*sin(3*i+.3) + .009*sin(5*i)) if radius < 1 else 0
            points.append((tap_x+bias+radius*dx, -.299+radius*(dy+.299), z+variation))
    n = len(outline)
    faces = [(j*n+i, j*n+(i+1)%n, (j+1)*n+(i+1)%n, (j+1)*n+i)
             for j in range(3) for i in range(n)]
    faces.append(tuple(range(3*n,4*n)))
    pile = mesh("Shovelled ridge of cold hearth ash",points,faces,ash)
    pile.data.materials.append(soot)
    for face in pile.data.polygons:
        face.material_index = int(face.center.z < .106 or (face.center.z < .143 and face.index%5 == 0))

    # Four fractured lumps stand on the slope, each a whole piece of clinker,
    # not thin flakes. Bed their irregular lower rings into the powder.
    char = plain("Fractured almost-black furnace clinker", (.041,.036,.031), .96)
    fracture = plain("Rust-brown fractured clinker faces", (.14,.072,.039), .87)
    for i,(dx,dy,z,r) in enumerate(((-.09,-.24,.142,.077),(.116,-.32,.159,.069),
                                     (-.096,-.435,.112,.061),(.073,-.493,.107,.050))):
        points = []
        for ring,(radius,rise) in enumerate(((.81,0.),(1.,.49),(.49,1.15))):
            for j in range(6):
                a = tau*j/6+.74*i+.16*ring
                size = r*radius*(1+.11*sin(3*a+.5*i))
                points.append((tap_x+dx+size*cos(a),dy+.78*size*sin(a),
                               z+r*(rise+.13*sin(2*a))))
        faces = [tuple(range(5,-1,-1)),tuple(range(12,18))]
        faces += [(k+j,k+(j+1)%6,k+6+(j+1)%6,k+6+j) for k in (0,6) for j in range(6)]
        lump = mesh("Jagged broken clinker",points,faces,char)
        lump.data.materials.append(fracture)
        for face in lump.data.polygons:
            face.material_index=int(face.normal.z>.6 and face.index%2==0)


def foundry(footprint, work, *, cold):
    # Both forms share even the wheel and bellows pose. Only the mouth and
    # material lying on the apron change; no rescaling, shutters or brake bar.
    stone = material("stone_rough")
    wood = material("wood_old_planks")
    brick = plain("Old heat-cycled red brick", (.264, .091, .047), .81)
    copper = plain("Brazed winding copper at joints", (.405, .206, .090), .53, .38)
    hearth = plain("Soot on the unlit hearth", (.019, .014, .010), .99) if cold else plain(
        "Incandescent casting throat", (.98,.173,.021), .78)
    if not cold:
        shader = hearth.node_tree.nodes["Principled BSDF"]
        shader.inputs["Emission Color"].default_value = (1., .207, .012, 1.)
        shader.inputs["Emission Strength"].default_value = 3.
    foundation("Slag floor and recessed water race", footprint, .065, material("terrain_north_rock"))
    x, y = -.399, .29
    for course in range(5):
        bottom = .065 + course * .263
        width = .788 - course * .093
        wall("Battered furnace brickwork with banked joints", x, y, width, width * .84, bottom,
             bottom + .247, brick if course % 3 else stone, taper=.025)
        box("Drip course and smoke throat tie", (x, y, bottom + .244),
            (width * .98, width * .86, .051), stone, bevel=.009)
    # A full arched opening rather than a glowing flat rectangle. Its inset
    # coals remain visible under the arch at the 37 degree gameplay camera.
    profile = ((-.202,.109),(.202,.109),(.202,.296),(.129,.383),
               (.049,.419),(-.049,.419),(-.129,.383),(-.202,.296))
    verts = [(x+dx, face_y,z) for face_y in (-.063,-.114) for dx,z in profile]
    n = len(profile)
    faces = [tuple(range(n-1,-1,-1)), tuple(range(n,2*n))]
    faces += [(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)]
    mesh("Incandescent throat or unlit arch",verts,faces,hearth)
    for side in (-1,1):
        for i in range(2):
            box("Split stone jamb",(x+side*.218,-.103,.16+.087*i),(.069,.095,.093),stone,bevel=.007)
        for i in range(3):
            a=(i+.40)*.50
            box("Wedge around the hearth arch",(x+side*.219*cos(a),-.105,.285+.147*sin(a)),
                (.082,.112,.070),stone,bevel=.007,rotation=Matrix.Rotation(-side*a,3,"Y"))
    water = plain("Race channel", (.030, .116, .128), .34)
    box("Open wheel race", (.68, .12, .073), (.409, 1.62, .023), water, bevel=0)
    waterwheel(wood, copper)
    leather = plain("Bellows leather folds", (.123, .063, .038), .89)
    for i in range(4):
        wall("Separate-fold bellows body", .044 + i*.102, -.37, .091, .372, .202, .407 + .015*i,
             leather, taper=.018)
    for y0 in (-.548, -.201):
        beam("Upper bellows plank", (-.010, y0, .453), (.491, y0, .551), .064, .056, wood, bevel=.008)
    beam("Keeping rod between fork and bellows", (.35, .315, .489), (.33, -.254, .490),
         .037, .044, copper, bevel=.008)
    banner("ironforge_guild", work, (-.57,-.620,.79), .265,.327, support="wood_old_planks", floor=.067)
    if cold:
        hearth_ash(x)


def foundry_hot(footprint, work):
    foundry(footprint, work, cold=False)


def foundry_cold(footprint, work):
    foundry(footprint, work, cold=True)
