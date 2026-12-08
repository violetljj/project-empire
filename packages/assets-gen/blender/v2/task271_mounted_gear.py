"""Fitted riding dress, over-saddle textiles and heraldry for the second civic pair."""
from math import cos, sin, pi, tau

import bpy
from mathutils import Vector

import task269_mangudai as riding
from unit_mesh import UnitMesh
from villagers.body import transfer_weights
from villagers.textiles import make_atlas
from villagers.cloth_fit import panel_mesh
from villagers.mounted_workwear_tack import solid_parts
from villagers.workwear_parts import surface_tree


def riding_coat(donor, human, dye, east):
    # The base wardrobe supplies weighted boots, sleeves and split riding skirts.
    # The national overcoat is cut back to two vents; the oasis kaftan has a
    # longer shirttail and a wider woven belt than the eastern lacquered coat.
    parts = riding.uniform(donor, human, dye)
    clan_badge = next(item for item in parts if "double chevrons" in item.name)
    parts.remove(clan_badge)
    bpy.data.objects.remove(clan_badge, do_unlink=True)
    coat = next(item for item in parts if "riding skirts" in item.name)
    coat.name = "Split riding pao" if east else "Sultanate vented riding kaftan"
    for vert in coat.data.vertices:
        height = max(0, min(1, (1.01 - vert.co.z) / .25))
        vert.co.z -= height * (.052 if east else .103)
        vert.co.x *= 1 + height * (.06 if east else .12)
    coat.data.update()
    collar = parts[-1]
    if not east:
        for v in collar.data.vertices:
            v.co.z -= .017
    return parts


def national_rug(horse, seat, dye, east):
    tree = surface_tree(horse)
    rows = []
    for i in range(11):
        t = i / 10
        line = []
        for j in range(17):
            d = (j - 8) / 8
            angle = d * (1.79 + .11 * sin(pi*t))
            y = seat.y - .22 + .56*t + (.024 if east else .053)*abs(d)**2*(t-.5)
            center = Vector((seat.x, y, seat.z - .14))
            axis = Vector((sin(angle), 0, cos(angle)))
            hit = tree.ray_cast(center + .51*axis, -axis, .84)[0]
            if hit is None:
                raise ValueError(f"Saddle textile misses barrel at {i}, {j}")
            line.append(hit + (.019 + .002*sin(t*3*pi))*axis)
        rows.append(line)
    rug = panel_mesh("Brocade saddle square" if east else "Loom-woven saddle kilim", rows)
    rug.data.materials.append(dye)
    edge,_ = make_atlas("Ochre brocade binding" if east else "Kilim undyed border", ("fitting" if east else "linen",))
    rug.data.materials.append(edge)
    for f in rug.data.polygons:
        along, cross = divmod(f.index,16)
        # A narrow woven border frames a row of stepped lozenges at each hem.
        step = min(cross,15-cross)
        if step == 0 or (step == 2 and along in (1,4,7)) or (step == 1 and along in (0,2,3,5,6,8)):
            f.material_index = 1
        delta = f.center - Vector((seat.x, f.center.y, seat.z-.14))
        if f.normal.dot(delta)<0:
            f.flip()
    rug.data.update()
    transfer_weights(horse, rug)
    return rug


def panels(kit, frames, east, heavy, role, livery=False):
    head = kit.brush("Head")
    matrix = frames["Head"]
    def ring(z, w, d, slant=0):
        return [matrix @ Vector((w*cos(a), .018+d*sin(a), z+slant*cos(a)))
                for a in (tau*i/12 for i in range(12))]
    if livery and east and role=="carbine_dragoon":
        head.sections([ring(1.677,.155,.179,-.022),ring(1.695,.162,.181,-.020),
                       ring(1.716,.125,.146),ring(1.773,.119,.134),
                       ring(1.805,.093,.102)],"smoke",(True,True))
        head.sections([ring(1.690,.163,.183,-.020),ring(1.710,.143,.164,-.010)],
                      "felt",(False,False))
        return
    if livery and east and role in {"scout_cavalry","cavalry_archer"}:
        peak = 1.840
        head.sections([ring(1.680,.114,.130),ring(1.694,.151,.162),
                       ring(1.716,.131,.146),ring(peak,.064,.082)],
                      "steppe_tunic" if role=="scout_cavalry" else "smoke",(True,True))
        return
    if east:
        head.sections([ring(z,w,d) for z,w,d in ((1.674,.108,.118),(1.700,.123,.132),
                     (1.725,.104,.117),(1.794,.066,.080),(1.814,.019,.022))],
                     "helmet", (True,True))
        head.sections([ring(1.702,.121,.131),ring(1.716,.117,.129)],"fitting",(False,False))
        head.rod(matrix@Vector((0,.018,1.810)),matrix@Vector((0,.025,1.883)),
                 .009,.003,"fitting",6)
        if role=="hussar_raider":
            # Rank tassel bends backwards from the finial, clear of the face.
            for s in (-1,1):
                outline=[matrix@Vector((x*s,y,z)) for x,y,z in ((.01,.022,1.852),
                         (.025,.06,1.939),(.041,.173,1.982),(.014,.143,1.913))]
                head.plate(outline,(.002*s,0,0),"linen")
        if heavy:
            for side in (-1,1):
                flap=[matrix@Vector((side*x,y,z)) for x,y,z in
                      ((.092,-.034,1.701),(.105,.055,1.702),(.083,.074,1.515),(.081,-.014,1.530))]
                head.plate(flap,(.002*side,0,0),"mail")
    else:
        head.sections([ring(1.665,.097,.109),ring(1.740,.122,.131),
                       ring(1.796,.084,.101),ring(1.802,.034,.042)],"linen",(True,True))
        for level,slope in ((1.688,.019),(1.721,-.017),(1.751,.014)):
            head.sections([ring(level,.121,.129,slope),ring(level+.022,.122,.130,slope)],
                          "linen",(False,False))
        if heavy:
            head.sections([ring(1.759,.103,.119),ring(1.794,.087,.102),
                           ring(1.845,.027,.040),ring(1.868,.009,.013)],"fitting",(False,True))
        tail=[matrix@Vector(p) for p in ((.048,.088,1.738),(.107,.074,1.713),
                              (.100,.125,1.508),(.058,.146,1.478))]
        head.plate(tail,(.002,0,0),"ManePennant" if livery else "linen")
        if livery:
            second=[matrix@Vector(p) for p in ((.064,.063,1.748),(.138,.036,1.708),
                              (.326,.041,1.477),(.197,-.071,1.460))]
            head.plate(second,(.006,0,0),"ManePennant")


def guidon(kit, bind, east, heavy, livery=False):
    # Back-mounted square command silk in the east; a narrow caravan swallowtail
    # in the oasis. The rod is on the rider, not anchored to the animal's spine.
    brush=kit.brush("Chest")
    base=bind["Chest"][0]+Vector((-.086,.079,-.048))
    top=base+Vector((-.025,.033,.48 if east else .39))
    span=Vector((.274,.34,0)) if livery else Vector((.084,.247 if east else .184,0))
    down=Vector((0,0,-.345 if livery else -.235 if east else -.164))
    brush.rod(base,top+Vector((0,0,.019)),.006,.0045,"ash",6)
    brush.rod(top,top+span,.004,.003,"fitting",5)
    def point(u,v):
        if east:
            # Leave the central embroidered panel taut; only the free fly curls.
            curl=max(0.,(u-.80)/.20)
            return top+u*span+v*down+Vector((.012*curl*v,0,-.014*u))
        return top+u*span+v*down+Vector((.015*sin(1.5*pi*u)*(.5+.5*v),0,-.020*u*u))
    for i in range(4):
        a,b=i/4,(i+1)/4
        pa=.82 if not east and i==3 else 1
        pb=.60 if not east and i==3 else 1
        brush.plate([point(a,0),point(b,0),point(b,pb),point(a,pa)],(.001,0,0),"ManePennant")
    # Embroidery on both exposed sides without duplicating the character mesh.
    for sign in (-1,1):
        lift=Vector((.0047*sign,0,0))
        if east:
            center=point(.48,.48)+lift
            for i in range(8):
                a=tau*i/8
                # Fan triangles meet at the broad central disk; each ray crosses
                # one cloth segment at most, so the device stays outside the folds.
                ray = point(.48+.29*cos(a),.48+.32*sin(a))+lift
                left = point(.48+.14*cos(a-pi/8),.48+.16*sin(a-pi/8))+lift
                right = point(.48+.14*cos(a+pi/8),.48+.16*sin(a+pi/8))+lift
                # One consistently wound face per side, not the solid helper:
                # its centroid normal heuristic is undefined for a flat quad.
                corners=[center,left,ray,right]
                if (left-center).cross(ray-center).x*sign<0:
                    corners.reverse()
                start=len(kit.vertices)
                kit.vertices.extend(corners)
                indices=tuple(range(start,start+4))
                kit.groups.setdefault("Chest",[]).extend(indices)
                kit.faces.append(indices)
                kit.face_materials.append("fitting")
        else:
            for i in range(10):
                a,b=pi/3+4*pi/3*i/10,pi/3+4*pi/3*(i+1)/10
                def stitch(t,inner):
                    return point(.46+(.19 if inner else .23)*cos(t)+(.066 if inner else 0),
                                 .48+(.22 if inner else .26)*sin(t))+lift
                brush.solid([stitch(a,False),stitch(b,False),stitch(b,True),stitch(a,True)][::sign],[(0,1,2,3)],"linen")


def fittings(frames,bind,dye,scratch,east,heavy,role,livery=False):
    kit=UnitMesh("Guard headwear and command silk")
    panels(kit,frames,east,heavy,role,livery)
    if east and livery and role=="scout_cavalry":
        from task274_cavalry_repair import scout_flag
        scout_flag(kit,bind)
    elif east and livery and role=="carbine_dragoon":
        from task274_cavalry_repair import dragoon_guidon
        dragoon_guidon(kit,bind)
    elif east or not livery:
        guidon(kit,bind,east,heavy,livery)
    if livery:
        from task274_mounted_livery import rider_gear
        rider_gear(kit,frames,east,heavy,role)
    result=solid_parts(kit,False,scratch)
    for part in result:
        if part.name.endswith("ManePennant"):
            riding.set_dye(part,dye,part.data.polygons)
    return result
