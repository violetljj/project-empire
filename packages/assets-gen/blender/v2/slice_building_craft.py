"""Working fields and timber fortifications for both Blackwood cultures."""

from math import cos, sin, tau
from random import Random

from building_fittings import banner, foundation, team_cloth
from mesh import beam, box, mesh, plain, profile_z, tube


def palisade(style, footprint, decals, gate, *, flagged=True):
    w,d = footprint
    oak = "wood_bark" if style == "west_europe" else "wood_old_planks"
    joist = "wood_old_planks" if style == "west_europe" else "wood_planed"
    foundation("Compacted palisade footing",footprint,.054,"earth_rammed")
    courses = (6, .60, 1.27) if gate else (7, 0, 1.11)
    count, offset, height = courses
    for i in range(count):
        x=w*((i+.5)/count-.5)
        z=height+.065*sin(i*2.7)
        if gate and i in (0,count-1):
            profile_z("Tall keyed timber jamb",[(.075,.06),(.075,z+.24),(.065,z+.27)],
                      oak,center=(x,0),sides=8,cap=True)
        position = (x,-.06 if gate else .05*sin(i*1.9))
        profile_z("Pointed hand-split log",[(.069,.055+offset*.22),(.069,z-.18),(.014,z)],
                  oak,center=position,sides=7,cap=True)
    for z in (.36,height-.25):
        bound=w*.485
        beam("Pinned oak tie beam",(-bound,-.11,z),(bound,-.11,z+.029),.072,.087,joist)
    if gate:
        box("Raised wooden portal lintel",(0,0,height+.24),(w*.99,d*.34,.142),joist,bevel=.02)
        beam("Heavy diagonal gate brace",(-w*.33,-.158,.27),(w*.34,-.158,height-.22),.067,.068,joist)
    if style == "steppe_nomad":
        for x in (-.29,.29):
            tube("Tied rawhide brace",[(x-.023,-.07,height-.14),(x-.07,-.17,height-.21),
                 (x+.044,-.17,height-.27),(x+.021,-.07,height-.36)],.023,"cloth_wool",sides=5)
    if flagged:
        banner(style,decals,(0,-.23,height+(.26 if gate else -.115)),.38,.44,support=joist)
    else:
        # The tie beam and the back of the centre log carry low-profile owner marks.
        for y in (-.162,.039):
            box("Palisade owner tab",(0,y,height-.25),(.132,.030,.155),team_cloth(),bevel=.009)


def grain(w, d, z, steppe):
    rng=Random(786 if steppe else 351)
    stems, heads, leaves = [], [], []
    stems_faces, head_faces, leaf_faces = [], [], []
    rows=7 if steppe else 8
    for i in range(rows):
        x=w*((i+.5)/rows-.5)*.86
        box("Raised planted soil furrow",(x,.052,.063),(w*.086,d*.84,.105),"terrain_dirt_road",bevel=.028)
        for j in range(16):
            y=d*((j+.5)/16-.5)*.79+.056
            for _ in range(2):
                px=x+rng.uniform(-.078,.078)
                py=y+rng.uniform(-.078,.078)
                top=z+rng.uniform(.17,.39)
                dx,dy=rng.uniform(-.074,.074),rng.uniform(-.046,.046)
                k=len(stems)
                stems.extend([(px-.009,py,z),(px+.009,py,z),(px+dx+.006,py+dy,top), (px+dx-.006,py+dy,top)])
                stems_faces.append((k,k+1,k+2,k+3))
                k=len(heads)
                heads.extend([(px+dx,py+dy,top-.015),(px+dx-.025,py+dy,top+.051),
                              (px+dx+.021,py+dy,top+.065),(px+dx+.018,py+dy,top+.12),
                              (px+dx,py+dy-.016,top+.053),(px+dx,py+dy+.015,top+.061)])
                head_faces.extend([(k,k+1,k+3,k+2),(k,k+4,k+3,k+5)])
                k=len(leaves)
                leaves.extend([(px,py,z+.11),(px+dx*.5,py+dy*.5,top-.045),
                               (px+dx*.5+.045,py+dy*.8+.08,top-.015)])
                leaf_faces.append((k,k+1,k+2))
    mesh("Branched grain stems",stems,stems_faces,plain("Oat stems",(.16,.19,.072),.90))
    mesh("Seed heads",heads,head_faces,"thatch_straw")
    mesh("Thin grain leaves",leaves,leaf_faces,plain("Fields ripening",(.276,.273,.091),.86))


def farm(style, footprint, decals):
    w,d=footprint
    steppe=style=="steppe_nomad"
    foundation("Ploughed soil plot",footprint,.055,"terrain_dirt_road" if steppe else "terrain_forest_floor")
    grain(w,d,.101,steppe)
    edge=w*.459
    if steppe:
        for x in (-edge,edge):
            beam("Scored side irrigation curb",(x,-d*.42,.074),(x,d*.44,.074),.071,.085,"earth_rammed")
    else:
        for x in (-edge,edge):
            for i in range(9):
                y=d*((i+.5)/9-.5)*.95
                profile_z("Field bank pebble",[(.079,.047),(.089,.101),(.063,.174)],
                          "stone_river",center=(x,y),sides=6,cap=True)
    banner(style,decals,(-w*.333,-d*.414,.927),.47,.57,floor=.055)
