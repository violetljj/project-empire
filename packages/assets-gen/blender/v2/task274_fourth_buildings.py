"""Purple court: sloped curtain walls and the cross-in-square church."""
from math import cos, pi, sin, tau

from building_fittings import banner, foundation
from mesh import beam, box, material, plain, profile_z, tube
from task241.identity_centers_forms import gable
from task263_eco import prism
from task271_desert_kit import wall


def triple_wall(fp,work):
    stone=material("stone_ashlar")
    cut=material("stone_limestone")
    pale=material("plaster_lime")
    brick=plain("Mineral-brick repair belt",(.32,.106,.061),.77)
    turf=material("terrain_talus")
    foundation("Rampart footing and drained forecourt",fp,.057,turf)
    w,d=fp
    for index,(height,y0,weight) in enumerate(((.33,-.372,.22),(.70,-.027,.31),(1.11,.306,.40))):
        y=y0*d
        wall("Splayed independent curtain",0,y,w*.967,weight,.062,height,stone,taper=.035)
        for z,m in ((height-.110,brick),(height+.017,cut)):
            box("Band on actual curtain wall",(0,y,z),(w*.967,weight+.031,.071),m,bevel=.010)
        for i in range(9):
            x=w*(i-4)/9
            box("Distinct merlon on the rampart walk",(x,y,height+.132),(.192,weight*.68,.167),pale,bevel=.009)
        if index==2:
            for side in (-1,1):
                x=side*w*.316
                wall("Projecting octagonal firing tower",x,y,.391,.574,.057,1.47,cut,taper=.049)
                box("Stone cape around tower",(x,y,1.484),(.468,.631,.091),pale,bevel=.009)
                box("Brick seam continuing through tower face",(x,y-.289,1.217),(.263,.028,.052),brick,bevel=.006)
            banner("byzantine_med",work,(.19,y-.296,.91),.38,.48,support="wood_old_planks",floor=.45)
    ditch=plain("Dark swept stone counterscarp",(.218,.219,.184),.83)
    box("Drain ledge inside the glacis",(0,-d*.168,.073),(w*.938,.152,.030),ditch,bevel=.005)


def monastery(fp,work):
    ash=material("stone_limestone")
    pale=material("plaster_lime")
    footing=material("stone_ashlar")
    clay=plain("Terra-cotta church roof",(.415,.118,.057),.74)
    mortar=plain("Raked brick joints",(.236,.087,.052),.83)
    gold=plain("Light-streaked gold mosaic",(.58,.333,.078),.48,.18)
    ink=plain("Shadowed recess beyond the portal",(.025,.017,.014),.97)
    foundation("Raised limestone courtyard",fp,.096,footing)
    for x,y,w,d in ((0,.15,1.45,1.59),(0,-.55,1.56,.76),(-.753,.083,.654,1.00),(.753,.083,.654,1.00)):
        wall("Cross-in-square plaster cell",x,y,w,d,.099,.744,pale,taper=.025)
        for z in (.258,.623):
            box("Masonry stripe under white stucco",(x,y,z),(w+.009,d+.011,.045),mortar,bevel=.006)
        # Clipped roofs above each projecting arm keep one readable silhouette.
        gable("Red-tiled subsidiary vault",(x,y),w*1.092,d*1.115,.754,min(w,d)*.29,clay,upsweep=.035)
    for s in (-1,1):
        profile_z("Slender apse below the main drum",[(.255,.096),(.255,.671),(.216,.780),(.041,.974)],
                  ash,center=(s*.51,.82),sides=10,cap=True)
    profile_z("Octagonal windowed pendentive drum",[(.58,.790),(.64,1.05),(.586,1.222),(.612,1.31)],
              ash,center=(0,.13),sides=12,cap=True)
    for index in range(12):
        a=tau*index/12
        x,y=.576*cos(a),.13+.576*sin(a)
        cut=box("Gold-sill narrow arched drum light",(x,y,1.190),(.029,.092,.154),ink,bevel=0)
        cut.rotation_euler.z=a
        rim=box("Gold tile moulding under light",(x,y,1.09),(.033,.110,.035),gold,bevel=0)
        rim.rotation_euler.z=a
    crown=[(.636*cos(i*pi/16),1.29+.58*sin(i*pi/16)) for i in range(9)]
    profile_z("Twelve-panel rounded clay dome",crown,clay,center=(0,.13),sides=24,cap=True)
    for i in range(8):
        a=tau*i/8
        tube("Raised clay joints following the dome",[(r*cos(a),.13+r*sin(a),h+.009) for r,h in crown[:-1]],
             .014,mortar,sides=4)
    beam("Gilded finial over dome",(0,.13,1.848),(0,.13,2.017),.041,.049,gold,bevel=.007)
    beam("Cross arms above the roof",(-.062,.13,1.948),(.062,.13,1.948),.031,.032,gold,bevel=.005)
    prism("Deep arched west doorway",[(-.219,.11),(.219,.11),(.219,.440),(.149,.557),(0,.618),
                                    (-.149,.557),(-.219,.440)],(0,-.944),(1,0),.057,ink)
    for side in (-1,1):
        for j in range(3):
            box("Gold tesserae across portal band",(side*(.256+.038*j),-.970,.460+.037*j),
                (.043,.022,.035),gold,bevel=.004)
    banner("byzantine_med",work,(-.674,-.977,.67),.252,.322,support="wood_old_planks",floor=.105)


def track(fp,work):
    wood=material("wood_old_planks")
    w,d=fp
    foundation("Packed runway below all-timber track",fp,.052,material("terrain_talus"))
    for i in range(5):
        y=d*(i/4-.5)*.863
        box("Wide split wooden sleeper",(0,y,.086),(w*.741,.10,.073),wood,bevel=.008)
    for side in (-1,1):
        x=side*w*.222
        beam("Wooden flange rail, no metal running plate",(x,-d*.494,.142),(x,d*.494,.142),
             .066,.072,wood,bevel=.010)
        for y in (-d*.332,d*.34):
            box("Counter-wedged timber joint",(x,y,.174),(.086,.104,.031),wood,bevel=.004)
    banner("ironforge_guild",work,(w*.288,.32*d,.371),.123,.232,support="wood_old_planks",floor=.074)
