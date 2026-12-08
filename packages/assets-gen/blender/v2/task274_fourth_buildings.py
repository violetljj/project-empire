"""Purple court: sloped curtain walls and the cross-in-square church."""
from math import cos, pi, sin, tau

from building_fittings import banner, foundation, team_cloth
from mesh import beam, box, material, plain, profile_z, tube
from task241.identity_centers_forms import gable
from task263_eco import arched_panel, prism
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
            marble=plain("Hewn chalk blocks on the tower faces",(.61,.52,.40),.85)
            shadow=plain("Mortar between dressed stones",(.31,.27,.22),.92)
            for side in (-1,1):
                x=side*w*.316
                wall("Projecting tower masonry",x,y,.402,.574,.057,1.47,marble,taper=.020)
                box("Stone cape around tower",(x,y,1.484),(.468,.631,.091),pale,bevel=.009)
                for row in range(6):
                    z=.20+row*.215
                    box("Mortar bed of a cut-stone course",(x,y,z),(.410-row*.005,.585-row*.005,.014),shadow,bevel=0)
                    box("Staggered joint in a chalk block",(x+(.066 if row%2 else -.074),y-.283+row*.0028,z+.108),
                        (.012,.014,.198),shadow,bevel=0)
            # A plain processional cross rather than an unreadable printed face at RTS scale.
            box("Hanging field under the tower walk",(.19,y-.211,.938),(.40,.026,.46),team_cloth(),bevel=0)
            for width,height in ((.055,.287),(.195,.047)):
                box("Pale cross on the field",(.19,y-.229,.953),(width,.012,height),marble,bevel=0)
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
    for x,y,w,d in ((0,.15,1.40,1.54),(0,-.57,1.29,.80)):
        wall("Cross-in-square plaster cell",x,y,w,d,.099,.744,pale,taper=.025)
        for z in (.258,.623):
            box("Masonry stripe under white stucco",(x,y,z),(w+.009,d+.011,.045),mortar,bevel=.006)
        # Clipped roofs above each projecting arm keep one readable silhouette.
        gable("Red-tiled subsidiary vault",(x,y),w*1.092,d*1.115,.754,min(w,d)*.29,clay,upsweep=.035)
    # Paired conches on the transverse arm: low half-domes grow from curved
    # plaster walls, rather than blind square end blocks under a gabled roof.
    for side in (-1,1):
        x,y=side*.625,.11
        profile_z("Rounded outer transept wall",[(.476,.095),(.476,.68),(.489,.704)],
                  pale,center=(x,y),sides=16,cap=True)
        profile_z("Brick spring course of the conch",[(.493,.66),(.493,.708)],
                  mortar,center=(x,y),sides=16)
        cap=[(.510*cos(i*pi/12),.70+.339*sin(i*pi/12)) for i in range(6)]+[(.012,1.04)]
        profile_z("Red tile half dome of the transept",cap,clay,center=(x,y),sides=18,cap=True)
    profile_z("Twelve-sided drum above the crossing",[(.60,.90),(.60,1.397)],
              pale,center=(0,.13),sides=12,cap=True)
    profile_z("Woven band under the drum windows",[(.606,1.000),(.606,1.123)],
              team_cloth(),center=(0,.13),sides=12)
    for z in (1.00,1.124):
        profile_z("Slim brass binding on the woven band",[(.612,z-.008),(.612,z+.008)],gold,center=(0,.13),sides=12)
    for index in range(12):
        a=tau*(index+.5)/12
        along=(-sin(a),cos(a))
        # Centre all twelve openings on the flats, with the sill and a dark
        # glazed arch seated just in front of the solid face, no rotated offsets.
        for rad,width,bottom,spring,mat in ((.595,.095,1.143,1.273,gold),(.610,.071,1.156,1.271,ink)):
            origin=(rad*cos(a),.13+rad*sin(a))
            arched_panel("Recessed arched drum light",origin,along,bottom,spring,width,mat)
    crown=[(.656*cos(i*pi/16),1.397+.58*sin(i*pi/16)) for i in range(9)]
    profile_z("Twelve-panel rounded clay dome",crown,clay,center=(0,.13),sides=24,cap=True)
    for i in range(8):
        a=tau*i/8
        tube("Raised clay joints following the dome",[(r*cos(a),.13+r*sin(a),h+.009) for r,h in crown[:-1]],
             .014,mortar,sides=4)
    beam("Gilded finial over dome",(0,.13,1.965),(0,.13,2.18),.043,.048,gold,bevel=.005)
    beam("Cross arms above the roof",(-.074,.13,2.107),(.074,.13,2.107),.038,.038,gold,bevel=.004)
    prism("Deep arched west doorway",[(-.219,.11),(.219,.11),(.219,.440),(.149,.557),(0,.618),
                                    (-.149,.557),(-.219,.440)],(0,-.944),(1,0),.057,ink)
    for side in (-1,1):
        for j in range(3):
            box("Gold tesserae across portal band",(side*(.256+.038*j),-.970,.460+.037*j),
                (.043,.022,.035),gold,bevel=.004)
    banner("byzantine_med",work,(-.674,-.977,.67),.252,.322,support="wood_old_planks",floor=.105)


def track(fp,work):
    from mesh import mesh
    wood=material("wood_old_planks")
    w,d=fp
    foundation("Packed runway below all-timber track",fp,.052,material("terrain_talus"))
    # The central towpath is part of the station model, not a review-only prop.
    # Its flat tread shares the rail datum; its battered gravel shoulders reveal
    # the sleeper ends and build up a raised, drained trackbed.
    gravel=material("terrain_dirt_road")
    section=((-w*.196,.051),(-w*.177,.139),(-w*.150,.172),(-w*.136,.178),
             (w*.136,.178),(w*.150,.172),(w*.177,.139),(w*.196,.051))
    pts=[(x,y,z) for y in (-d*.5,d*.5) for x,z in section]
    n=len(section)
    faces=[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]
    faces.extend((j,j+1,n+j+1,n+j) for j in range(n-1))
    mesh("Compacted horse path level with rail crowns",pts,faces,gravel)
    for i in range(5):
        y=d*(i/4-.5)*.863
        box("Wide split wooden sleeper",(0,y,.086),(w*.741,.10,.073),wood,bevel=.008)
    for side in (-1,1):
        x=side*w*.222
        beam("Wooden flange rail, no metal running plate",(x,-d*.500,.142),(x,d*.500,.142),
             .073,.072,wood,bevel=.006)
        for y in (-d*.332,d*.34):
            box("Counter-wedged timber joint",(x,y,.156),(.092,.104,.041),wood,bevel=.004)
    banner("ironforge_guild",work,(w*.388,.32*d,.371),.123,.232,support="wood_old_planks",floor=.074)
