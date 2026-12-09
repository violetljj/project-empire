"""Hammered harness and work protection on the guild's existing human and rider binds."""
from math import cos, sin, tau

from mathutils import Matrix, Vector


PIGMENTS = {
    "coal_wool": ("534d4a", "wool"), "blued": ("677576", "iron"),
    "planished": ("bac0bb", "iron"), "turned_edge": ("c9c9b9", "iron"),
}

# Military harness trades protection on the weapon side for room to lift an
# arm. Civilian caps and the sovereign's crown keep their existing profiles.
MORIONS = {"halberdier", "spearman", "pavise_warden"}
SALLET = {"heavy_crossbowman", "shield_swordsman", "hospitaller_standard", "hand_cannoneer"}
BREAST = MORIONS | SALLET | {"king", "petard"}


def morion(kit, high):
    head = kit.brush("Head")
    rings = []
    for rx, ry, z, turn in ((.182,.195,1.661,.075),(.164,.181,1.677,.065),
                            (.138,.15,1.717,.012),(.124,.144,1.767,0),
                            (.070,.103,1.817,0),(.020,.034,1.834,0)):
        rings.append([(rx*cos(a),.038+ry*sin(a),z+turn*sin(a)**4)
                      for a in (tau*i/16 for i in range(16))])
    head.sections(rings,"planished")
    head.sections([[(x*1.008,y,z+.003) for x,y,z in rings[1]],
                   [(x*1.01,y,z+.030) for x,y,z in rings[1]]],"team",(False,False))
    crest = .118 if high else .068
    head.plate([(0,-.103,1.733),(0,-.069,1.802),(0,.005,1.833+crest),
                (0,.098,1.833+crest*.80),(0,.153,1.812),(0,.164,1.748),
                (0,.065,1.797)],(.033,0,0),"blued")


def sallet(kit, broad):
    head=kit.brush("Head")
    depth=.212 if broad else .179
    rings=((0,.074,1.647,.154,depth),(0,.070,1.675,.157,depth+.006),
           (0,.054,1.700,.146,.168),(0,.052,1.759,.137,.154),
           (0,.052,1.803,.096,.119),(0,.057,1.829,.036,.068))
    head.loft(rings,"planished",16)
    head.loft(((0,.070,1.667,.162,depth+.009),(0,.070,1.697,.161,depth+.009)),
              "team",16,(False,False))
    for side in (-1,1):
        head.plate([(side*x,y,z) for x,y,z in ((.103,-.107,1.703),(.149,-.036,1.710),
                   (.144,.061,1.677),(.106,.055,1.584),(.085,-.052,1.558))],
                   (.009*side,0,0),"blued")
        head.jewel((side*.148,-.028,1.696),(.008,.016,.016),"brass")


def arm_piece(brush, matrix, start, end, cuts, tone, trim):
    a,b=Vector(start),Vector(end)
    axis=(b-a).normalized()
    front=Vector((0,-1,0))
    front=(front-axis*front.dot(axis)).normalized()
    side=axis.cross(front)
    rings=[]
    for t,r in cuts:
        mid=a.lerp(b,t)
        row=[]
        for j in range(12):
            angle=tau*j/12
            rib = r if j%2 else r*1.055
            row.append(matrix@(mid+rib*(front*cos(angle)+side*sin(angle))))
        rings.append(row)
    brush.sections(rings,tone)
    # A rolled lower edge catches the key light at game pitch.
    mid=a.lerp(b,cuts[-1][0])
    edge=[[p.lerp(matrix@mid,-.023) for p in ring] for ring in rings[-2:]]
    brush.sections([[p.lerp(q,.76) for p,q in zip(*edge)],edge[1]],trim,(False,False))


def shoulder(kit,side,start,end,matrix,large,metal,edge):
    brush=kit.brush("Arm."+side)
    span=.132 if large else .104
    arm_piece(brush,matrix,start,end,((-.18,.054),(-.11,span*.82),(.04,span),
              (.26,span*1.02),(.43 if large else .31,span*.78)),metal,edge)
    if large:
        arm_piece(brush,matrix,start,end,((.38,.099),(.45,.102),(.58,.085)),metal,edge)


def bracer(kit,side,start,end,matrix,metal,edge):
    arm_piece(kit.brush("Fore."+side),matrix,start,end,((.19,.068),(.26,.081),(.68,.069),
              (.80,.062)),metal,edge)


def collar(kit, matrix, metal):
    collar=kit.brush("Chest")
    rings=[]
    for rx,ry,height,drop in ((.095,.097,1.514,.008),(.116,.110,1.493,.015),
                             (.195,.146,1.451,.038),(.197,.148,1.443,.042)):
        rings.append([matrix@Vector((rx*cos(a),.025+ry*sin(a),height-drop*max(-sin(a),0)))
                      for a in (tau*j/16 for j in range(16))])
    collar.sections(rings,metal,(False,False))


def powder_kit(kit,matrix,metal,cord):
    # A sealed, flattened flask and a hanging skein at the belt. These are
    # solid costume props; the cord follows the hip, never the barrel.
    hip=kit.brush("Spine")
    def rings(levels,material):
        hip.sections([[matrix@Vector((x+rx*cos(a),y+ry*sin(a),z)) for a in
                       (tau*j/10 for j in range(10))] for x,y,z,rx,ry in levels],material)
    rings(((.190,-.070,.837,.040,.025),(.197,-.080,.865,.068,.034),
           (.194,-.080,.944,.064,.037),(.177,-.071,.989,.025,.023)),metal)
    rings(((.177,-.071,.982,.028,.027),(.171,-.068,1.021,.018,.018)),"fitting")
    strand=[(-.110,-.122,1.033),(-.145,-.127,.975),(-.184,-.119,.872),
            (-.183,-.125,.828),(-.156,-.141,.820),(-.135,-.142,.869),
            (-.124,-.139,.954),(-.111,-.126,1.026)]
    for a,b in zip(strand,strand[1:]):
        hip.rod(matrix@Vector(a),matrix@Vector(b),.009*matrix.to_scale().x,
                .009*matrix.to_scale().x,cord,6)


def back_pavise(kit):
    # A small, convex slung pavise behind the loader, with a peaked shoulder
    # and spine. The horizontal prod remains the silhouette on the hand side.
    back=kit.brush("Chest")
    outer=[(-.013,1.601),(.195,1.676),(.381,1.621),(.354,1.228),
           (.271,.995),(.080,1.010),(.018,1.236)]
    rim=[(x,.178+.056*(1.61-z),z) for x,z in outer]
    center=(.177,.300,1.357)
    for i in range(len(rim)):
        back.plate([rim[i],rim[(i+1)%len(rim)],center],(0,.016,0),"blued")
    for i,p in enumerate(rim):
        back.rod(p,rim[(i+1)%len(rim)],.008,.008,"turned_edge",5)


def foot_harness(kit,role,rig):
    unit=Matrix.Identity(4)
    bones=rig.data.bones
    shoulders={
        "field_pioneer":("L",), "halberdier":("L","R"), "hand_cannoneer":("R",),
        "heavy_crossbowman":("L",), "hospitaller_standard":("L",), "king":("L","R"),
        "militia":("L",), "pavise_warden":("R",), "petard":("L",),
        "shield_swordsman":("L","R"), "skirmisher":("L",), "spearman":("L","R"),
        "villager":("L",),
    }
    large=role in {"halberdier","pavise_warden","shield_swordsman","hospitaller_standard","king"}
    for s in shoulders.get(role,()):
        shoulder(kit,s,bones["Arm."+s].head_local,bones["Fore."+s].head_local,
                 unit,large,"planished","turned_edge")
    if role in {"archer","skirmisher","field_pioneer","militia","heavy_crossbowman"}:
        bracer(kit,"L",bones["Fore.L"].head_local,bones["Hand.L"].head_local,
               unit,"planished","turned_edge")
    if role in BREAST | {"monk","archer"}:
        collar(kit,unit,"planished")
    if role=="heavy_crossbowman":
        back_pavise(kit)
    if role in {"hand_cannoneer","petard"}:
        powder_kit(kit,unit,"brass","flax")
    if role=="archer":
        # A contrasting long feather identifies the bow side of the trio.
        kit.brush("Head").plate([(.069,.076,1.747),(.105,.111,1.789),
           (.219,.207,1.858),(.273,.273,1.872),(.238,.265,1.826),(.160,.178,1.799)],
           (.006,.006,0),"cream")


def rider_harness(kit,role,frames,bind):
    scale=frames["Chest"].to_scale().x
    # The archived rider exposes head/chest frames only. Fit every circular
    # arm shell directly between the measured shoulder, elbow and wrist.
    for side in ("L","R"):
        a,b,c=[bind[j+"."+side][0] for j in ("Arm","Fore","Hand")]
        if role in {"knight","hussar_raider"} or side=="L":
            shoulder(kit,side,(0,0,0),(b-a)/scale,Matrix.Translation(a)@Matrix.Scale(scale,4),
                     role=="knight","steel","edge")
        if role=="scout_cavalry" and side=="R":
            bracer(kit,side,(0,0,0),(c-b)/scale,Matrix.Translation(b)@Matrix.Scale(scale,4),"steel","edge")
    if role!="scout_cavalry":
        collar(kit,frames["Chest"],"steel")
    if role=="carbine_dragoon":
        hip=frames["Chest"].copy()
        hip.translation+=bind["Spine"][0]-(hip@Vector((.001,.034,1.041)))
        powder_kit(kit,hip,"fitting","linen")
