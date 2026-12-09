"""Unowned roadside relay for TASK-286. Reference: the neutral market's lime, tile and oak."""
from math import cos, pi, sin

from building_fittings import foundation
from mesh import beam, box, material, mesh, plain, profile_z
from task241.identity_centers_forms import gable


def lantern_tower(x, y, wood, plaster, ashlar, tiles):
    box("Fieldstone plinth", (x, y, .145), (.73, .69, .21), ashlar)
    box("Limewashed relay chamber", (x, y, .56), (.69, .65, .74), plaster)
    box("Dressed lantern sill", (x, y, .948), (.78, .74, .095), ashlar)
    front = y - .331
    box("Broad plank entrance", (x, front, .35), (.24, .026, .44), wood)
    box("Lintel above the yard door", (x, front-.015, .589), (.31, .069, .061), ashlar)
    box("Worn threshold", (x, front-.082, .109), (.31, .18, .11), ashlar)
    for side in (-1, 1):
        box("Door jamb", (x+side*.143, front-.012, .36), (.041, .062, .41), ashlar, bevel=.004)
    box("Shutter in the east wall", (x+.35, y-.044, .664), (.029, .117, .211), wood)
    box("Stone drip above the shutter", (x+.365, y-.044, .779), (.068, .163, .035), ashlar)
    for sx in (-1, 1):
        for sy in (-1, 1):
            xx, yy = x+sx*.282, y+sy*.255
            beam("Lantern post", (xx, yy, .97), (xx, yy, 1.45), .073, .073, wood, bevel=.004)
            beam("Carpenter's knee brace", (xx, yy, 1.29), (xx-sx*.13, yy, 1.435),
                 .043, .047, wood, bevel=.003)
    box("Heavy oak plate under the tiled hood", (x, y, 1.455), (.82, .77, .072), wood)
    # The four faces meet on real hip ridges; the open lantern stage remains visible below.
    corners = [(x+sx*.464, y+sy*.433, 1.492) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    crown = (x, y, 1.835)
    mesh("Four-sided russet pantile hood", [*corners, crown],
         [(0,3,2,1),(0,1,4),(1,2,4),(2,3,4),(3,0,4)], tiles)
    for corner in corners:
        beam("Rounded hip tile", corner, crown, .038, .038, tiles, bevel=.007)
    copper = plain("Dulled copper of the relay lantern", (.25,.123,.048), .49, .52)
    profile_z("Finial over hip junction", [(.024,1.824),(.039,1.85),(.028,1.875),(.005,1.886)],
              copper, center=(x,y), sides=8, cap=True)
    # Move the lamp off the camera diagonal so it is not hidden by a corner post.
    x, y = x-.13, y-.12
    beam("Lamp chain", (x,y,1.44), (x,y,1.25), .020, .020, copper, bevel=0)
    amber = plain("Oiled amber lantern horn", (.82,.438,.106), .56)
    profile_z("Hanging coach lantern", [(.061,1.055),(.099,1.084),(.106,1.213),(.061,1.25)],
              amber, center=(x,y), sides=8, cap=True)
    for radius, z in ((.099,1.082),(.108,1.210)):
        profile_z("Rolled lantern rim", [(radius,z),(radius,z+.019)], copper,
                  center=(x,y), sides=8, cap=True)
    for i in range(4):
        a=i*pi/2+.35
        beam("Lantern cage spar", (x+.097*cos(a),y+.097*sin(a),1.10),
             (x+.104*cos(a),y+.104*sin(a),1.22), .013, .013, copper, bevel=0)


def horse_stalls(wood, plaster, ashlar, tiles):
    # Real open, shaded stalls. The couriers' crossbar and boarded partitions
    # end below the eaves instead of filling the openings with a facade.
    box("Stable foot course", (.398,.804,.155), (.99,.14,.22), ashlar)
    box("Limewashed back of the horse stalls", (.398,.805,.433), (.97,.13,.51), plaster)
    gable("Tiled horse-byre roof", (.398,.547), 1.103,.746,.715,.23,tiles)
    for x in (-.104, .419, .901):
        beam("Stable-front oak post", (x,.238,.053), (x,.238,.712), .068,.066,wood, bevel=.005)
        beam("Low stall divider", (x,.242,.292), (x,.738,.292), .075,.089,wood, bevel=.004)
    box("Stable-front eave plate", (.396,.215,.674), (1.076,.075,.072), wood)
    for x in (.155,.657):
        box("Low oak stall bar", (x,.236,.318), (.406,.061,.078), wood, bevel=.006)
    beam("Clay ridge cap", (-.161,.547,.946),(.95,.547,.946),.043,.042,tiles,bevel=.008)


def fingerpost(x, y, wood, ashlar):
    # Both signs face the road; their wide arrowheads project outside the
    # narrow upright even in the game's (28,-28,30) camera.
    profile_z("Chiselled socket for the milepost",[(.131,.053),(.139,.109),(.103,.227)],
              ashlar, center=(x,y), sides=6, cap=True)
    beam("Ancient route sign upright",(x,y,.16),(x,y,1.08),.084,.081,wood,bevel=.007)
    skin = plain("Honey-oiled road sign faces",(.40,.225,.087),.88)
    for direction, z, length in ((1,.931,.353),(-1,.762,.327)):
        edge = [(-.044,-.066),(length-.065,-.066),(length+.012,0),
                (length-.065,.069),(-.044,.069)]
        verts=[]
        for depth in (-.026,.026):
            verts.extend((x+direction*u*.79+depth*.61,y+direction*u*.61-depth*.79,z+h)
                         for u,h in edge)
        faces=[tuple(range(4,-1,-1)),tuple(range(5,10))]
        faces += [(i,(i+1)%5,5+(i+1)%5,5+i) for i in range(5)]
        mesh("Broad arrow board pegged to milepost",verts,faces,skin,bevel=.005)


def build(footprint, work):
    wood = material("wood_old_planks")
    plaster = material("plaster_lime")
    ashlar = material("stone_ashlar")
    tiles = material("tile_terracotta")
    foundation("Rutted earth of the relay yard",footprint,.055,material("earth_rammed"))
    lantern_tower(-.51,.14,wood,plaster,ashlar,tiles)
    horse_stalls(wood,plaster,ashlar,tiles)
    fingerpost(.66,-.39,wood,ashlar)
    for x in (-.89,-.29):
        beam("Hitching post", (x,-.671,.049), (x,-.671,.394), .088,.087,wood,bevel=.008)
        profile_z("Worn iron hitching collar",[(.059,.298),(.059,.326)],
                  material("metal_iron"),center=(x,-.671),sides=8)
    beam("Hitching rail",(-.94,-.67,.291),(-.246,-.67,.291),.075,.095,wood,bevel=.006)
    # A hollow watering trough, cut from limestone, beside the sign.
    water = plain("Roadside trough water",(.10,.17,.146),.26)
    box("Water in the hollow trough",(.39,-.775,.15),(.59,.134,.10),water)
    for side in (-1,1):
        box("Weathered trough side",(.39,-.775+side*.099,.153),(.68,.064,.202),ashlar,bevel=.018)
        box("Capstone across trough end",(.39+side*.314,-.775,.153),(.067,.187,.204),ashlar)
