"""Dress cuts for the Xuanyao and Crescent infantry, in neutral human bind space."""
from math import cos, sin, tau

from mathutils import Vector

from task271_official_clothes import panel
from task271_official_gear import fabric_face
from villagers.workwear_parts import surface_tree


PIGMENTS = {
    "indigo_pao": ("495f81", "wool"),
    "nettle": ("82684c", "linen"),
    "ash_robe": ("aaa6a2", "linen"),
    "imperial_yellow": ("d8a43b", "linen"),
    "black_lacquer": ("3a3731", "wood"),
    "red_lacquer": ("a86148", "wood"),
    "sand_kaftan": ("bd9e69", "linen"),
    "lime_robe": ("f6efde", "linen"),
    "scholar_mantle": ("373b47", "wool"),
    "ring_mail": ("888986", "mail"),
    "team": ("e2e2e2", "wool"),
}

HEAVY = {"halberdier", "heavy_crossbowman", "pavise_warden", "repeater_crossbowman"}
LIGHT = {"spearman", "shield_swordsman", "hand_cannoneer"}
CIVIL = {"militia", "villager", "field_pioneer", "petard"}
COURT = {"monk", "king", "hospitaller_standard"}


def national_cloth(role, east):
    if east:
        return {"king": "imperial_yellow", "monk": "ash_robe"}.get(
            role, "nettle" if role in CIVIL else "indigo_pao")
    return "lime_robe" if role in COURT | {"archer", "villager"} else "sand_kaftan"


def tunic(rig, role, east, cloth, dye, rows, weights):
    color = national_cloth(role, east)
    trims = ["inkcloth", "brass" if role == "king" else color, *([color] * 7), "cream"]
    if not east:
        # The middle three gores form a separately dyed woven waist, not a cloak.
        width = 2 if role in {"shield_swordsman", "skirmisher", "militia"} else 3
        trims[4:4+width] = ["team"] * width
        trims[3] = "ochre"
        if width == 2:
            trims[6] = "lapis"
        if role == "monk":
            trims[7:9] = ["scholar_mantle", "scholar_mantle"]
    return panel("Vented pao" if east else "Belted kaftan",
                 rows, trims, rig, cloth, weights, dyed=dye, dye_tag="team")


def sleeves(role, east):
    color = national_cloth(role, east)
    if role in HEAVY | LIGHT:
        cuff = "black_lacquer" if east else "ring_mail"
    else:
        cuff = color
    return [color] * 5 + [cuff, "brass" if role == "king" else color, "inkcloth"]


def remove_headgear(kit):
    # Head vertices here belong to the issued hat, not the separate human face.
    head = set(kit.groups["Head"])
    keep = [(f, t) for f, t in zip(kit.faces, kit.face_materials, strict=True)
            if not head.intersection(f)]
    kit.faces[:] = [f for f, _ in keep]
    kit.face_materials[:] = [tag for _, tag in keep]


def headgear(kit, role, east):
    if role == "king" or (east and role in CIVIL - {"militia"}):
        return
    remove_headgear(kit)
    head = kit.brush("Head")
    if not east:
        # Dark helmet peak under sand wraps for armour; rounded white
        # cotton and a long shoulder-tail for the scholar and archer.
        mail = role in HEAVY | LIGHT
        tip = 1.89 if mail else 1.80
        head.loft(((0,.032,1.670,.122,.139),(0,.045,1.719,.143,.151),
                   (0,.043,1.758,.141,.147),(0,.037,tip,.055 if not mail else .023,.057)),
                  "ring_mail" if mail else "lime_robe", 18)
        for row, tag in enumerate(("lime_robe", "sand_kaftan", "lime_robe")):
            z = 1.685 + row*.025
            rings = [[(.145*cos(a),.037+.153*sin(a),z+.015*cos(a+row)+h)
                      for a in (tau*i/18 for i in range(18))] for h in (0,.022)]
            head.sections(rings, tag, (False,False))
        tail_length = .215 if role=="heavy_crossbowman" else .134 if role=="hospitaller_standard" else .06
        tail_width = .222 if role=="heavy_crossbowman" else .117 if role in {"king","spearman","hospitaller_standard"} else .040
        # The near tail drops past the ear; the second end folds behind.
        # Give each a bent centre fold, rather than an overlarge solid flag.
        near = ((.093,.015,1.750),(.152,.076,1.704),(.219,.062,1.574),
                (.315+tail_width,-.026,1.340-tail_length),(.250,-.134,1.361-tail_length),(.152,-.083,1.612),
                (.132,.012,1.575))
        head.plate([near[i] for i in (0,1,2,6,5)],(.007,0,0),"team")
        head.plate([near[i] for i in (2,3,4,5,6)],(.005,0,0),"team")
        head.plate([(.060,.137,1.733),(.117,.118,1.726),(.181,.184,1.514),
                    (.103,.191,1.469)], (0,.007,0), "team")
    elif role in HEAVY:
        peak = {"halberdier":1.91,"heavy_crossbowman":1.81,
                "pavise_warden":1.88,"repeater_crossbowman":1.84}[role]
        armor = "red_lacquer" if role == "halberdier" else "black_lacquer"
        head.loft(((0,.031,1.662,.132,.144),(0,.035,1.696,.150,.159),
                   (0,.041,1.753,.117,.122),(0,.047,peak,.035,.040)), armor, 18)
        head.loft(((0,.032,1.688,.151,.159),(0,.033,1.702,.147,.156)), "brass", 18, (False,False))
        for side in (-1,1):
            head.plate([(side*x,y,z) for x,y,z in ((.106,.015,1.733),(.122,.137,1.717),
                        (.125,.151,1.605),(.117,.032,1.590))], (side*.009,0,0), armor)
    else:
        # A recruit wears a wide pressed-fibre hat, an archer a low cap
        # that clears the bow string, and a monk a close undyed cowl.
        crown, brim, cloth = {
            "militia": (1.805,.181,"nettle"), "archer": (1.778,.129,"indigo_pao"),
            "skirmisher": (1.748,.152,"ochre"), "monk": (1.804,.123,"ash_robe"),
            "hospitaller_standard": (1.831,.126,"cream"),
            "hand_cannoneer": (1.77,.160,"inkcloth"),
            "spearman": (1.86,.136,"red_lacquer"),
            "shield_swordsman": (1.805,.136,"black_lacquer"),
        }[role]
        head.loft(((0,.03,1.678,brim*.92,.141),(0,.03,1.694,brim,.152),
                   (0,.04,1.716,.110,.130),(0,.055,crown,.047,.053)),cloth,18)


def laced_plates(kit, role, east, surface):
    if role not in HEAVY | LIGHT:
        return
    plate = kit.brush("Chest")
    lacquer = "red_lacquer" if role in {"halberdier", "spearman"} else "black_lacquer"
    armor = lacquer if east else "ring_mail"
    rows = 3 if role in HEAVY else 2
    for row in range(rows):
        top = 1.410-row*.074
        for left, right in ((-.167,-.087),(-.083,-.003),(.003,.083),(.087,.167)):
            def p(x,z):
                # The plate sits on the cut, not a fixed cylinder in front of it.
                hit,_,_,_=surface.ray_cast(Vector((x,-.5,z)), Vector((0,1,0)),1.)
                return hit + Vector((0,-.013-.003*row,0))
            shell = [p(left,top),p(right,top),p(right,top-.064),
                     p((left+right)/2,top-.080),p(left,top-.064)]
            plate.plate(shell,(0,.008,0),armor)
            l,r = shell[:2]
            hem = [l-Vector((0,.003,.002)),r-Vector((0,.003,.002)),
                   r-Vector((0,.003,.015)),l-Vector((0,.003,.015))]
            fabric_face(plate,hem,[(0,3,2,1)],"team" if east else "brass")


def harness_and_flag(kit, role, surface):
    # Harness spans the chest diagonally; the larger visible signal is the
    # pennon attached behind the right shoulder, leaving palms and tools alone.
    torso = kit.brush("Chest")
    width = .122 if role in HEAVY else .136
    strip = []
    for i in range(7):
        t = i/6
        z = 1.143+.295*t
        for x in (-.117+.204*t-width/2,-.117+.204*t+width/2):
            x=max(-.171,min(.171,x))
            p,_,_,_=surface.ray_cast(Vector((x,-.55,z)),Vector((0,1,0)),1.)
            if p is None:
                raise ValueError(f"Chest wrap misses {role} at {(x,z)}")
            strip.append(p+Vector((0,-.025 if role in HEAVY | LIGHT else -.008,0)))
    fabric_face(torso,strip,[(i,i+1,i+3,i+2) for i in range(0,12,2)],"team")
    if role in {"monk","hospitaller_standard","villager"}:
        # Officers and unarmed trades use a tied sash, not a military flag.
        waist = kit.brush("Spine")
        waist.loft(((0,.024,.941,.226,.171),(0,.023,1.016,.201,.159),
                    (0,.020,1.133 if role=="villager" else 1.109,.196,.164)), "team", 16, (False,False))
        sash_ends(kit,role if role!="hospitaller_standard" else "official")
        return
    base = Vector((.157,.145,1.17))
    tip = Vector((.263,.174,2.035 if role=="field_pioneer" else 1.988))
    scale = (1.29 if role in {"field_pioneer","king"} else 1.21 if role in {"petard","pavise_warden"}
             else 1.05 if role=="halberdier" else 1.0)
    torso.rod(base,tip,.011,.007,"ash",5)
    def point(u,v):
        return tip+Vector((u*.405*scale,.19*u+.031*sin(tau*u)*v,-.028*u-v*.473*scale))
    for i in range(4):
        u,v=i/4,(i+1)/4
        patch = [point(u,0),point(v,.06 if i==3 else 0),
                 point(v,.74 if i==3 else 1),point(u,1)]
        torso.plate(patch,(0,.004,0),"team")
    # The stitched charge is not recast by the seat color.
    for i in range(8):
        a = tau*i/8
        coords = [(.51,.46),(.51+.18*cos(a-.18),.46+.16*sin(a-.18)),
                  (.51+.25*cos(a),.46+.24*sin(a)),
                  (.51+.18*cos(a+.18),.46+.16*sin(a+.18))]
        for side in (-1,1):
            points = [point(u,v)+Vector((0,side*.009,0)) for u,v in coords]
            fabric_face(torso,points,[tuple(range(4))[::side]],"brass")


def replace_fittings(kit, role, east, bodice):
    surface = surface_tree(bodice)
    headgear(kit, role, east)
    laced_plates(kit, role, east, surface)
    if east:
        harness_and_flag(kit, role, surface)
    elif role not in {"shield_swordsman","skirmisher","militia"}:
        sash_ends(kit,role)
        if role=="heavy_crossbowman":
            # A slung leather buckler leaves the two-handed arbalest and the
            # forward part of the belt clear. The board is leather-bound.
            back=kit.brush("Chest")
            round_shield(back,Vector((.285,.164,1.228)),Vector((.8,-.6,0)),
                         Vector((.6,.8,0)),Vector((0,0,1)),.222)


def dye_fittings(obj, kit, dye):
    if "team" not in kit.face_materials:
        return
    obj.data.materials.append(dye)
    for face, tag in zip(obj.data.polygons,kit.face_materials,strict=True):
        if tag == "team":
            face.material_index = 1


def sash_ends(kit,role):
    waist=kit.brush("Spine")
    spread = (.124 if role=="hospitaller_standard" else .080 if role in {"king","heavy_crossbowman","villager"} else .050
              if role in {"monk","spearman","archer"} else 0)
    for side in (-1,1):
        outline=[(side*x,y,z) for x,y,z in ((.082,-.131,1.051),(.207,-.115,1.048),
                  (.236+spread,-.170,.793),(.171+spread,-.198,.679),(.086,-.201,.749))]
        waist.plate(outline,(0,.011,0),"team")
        selvedge=[(side*x,y,z) for x,y,z in ((.09,-.142,1.02),(.108,-.144,1.02),
                   (.132,-.179,.785),(.115,-.180,.787))]
        waist.plate(selvedge,(0,.004,0),"cream")


def round_shield(brush,centre,normal,right,up,extent=.266):
    # Round hide face over a light board: coloured field, undyed bound rim and
    # bronze boss. Fit to the same centre and original forearm binding.
    sections=[]
    for depth,radius in ((-.034,.249),(-.013,.266),(.013,.266),(.025,.246)):
        sections.append([centre+normal*depth+(radius*extent/.266)*(right*cos(a)+up*sin(a))
                         for a in (tau*i/20 for i in range(20))])
    brush.sections(sections,"hide",(False,False))
    for sign,ring in ((-1,sections[0]),(1,sections[-1])):
        plane = centre+normal*sign*.072
        for i in range(20):
            a,b=ring[i],ring[(i+1)%20]
            outline=[plane,a,b]
            if (a-plane).cross(b-plane).dot(normal)*sign<0:
                outline=[plane,b,a]
            fabric_face(brush,outline,[(0,1,2)],"team")
        boss=[[(centre+normal*sign*h+.049*r*(right*cos(a)+up*sin(a)))
               for a in (tau*i/12 for i in range(12))]
              for h,r in ((.066,1),(.088,.79),(.103,.25))]
        brush.sections(boss,"brass",(False,True))
