"""Saddles, garment edges and the two riders' recognizable equipment."""

from math import cos, pi, sin, tau

import numpy as np
from mathutils import Vector

from heraldry import TEAM_MATERIAL, make_decal
from mesh import UV_SURFACE, surface_uv
from unit_mesh import UnitMesh
from villagers.body import shell
from villagers.cloth_fit import drape, panel_mesh
from villagers.soldier_surfaces import pack_soldier_cloth
from villagers.textiles import make_atlas
from villagers.workwear_maps import CELL, MARGIN, SIZE
from villagers.workwear_parts import surface_tree


OPEN = (False, False)


def fit_saddle(horse, bind):
    """Measure the back and shoulders at the saddle station, after the breed adjustment."""
    tree = surface_tree(horse)
    fore = bind["Front.L"][0].y
    rear = bind["Hind.L"][0].y
    y = fore + .43*(rear-fore)
    top, _, _, _ = tree.ray_cast(Vector((0,y,1.1)), Vector((0,0,-1)), 1.1)
    roof = top.z
    rails = [tree.ray_cast(Vector((side*.32,y,roof-.042)),Vector((-side,0,0)),.32)[0]
             for side in (-1,1)]
    half_width = (rails[1].x-rails[0].x)*.5
    return Vector(((rails[1].x+rails[0].x)*.5,y,roof+.025)), half_width


def measure_boots(parts):
    """Measure the tread cross section from each already-posed fitted leather boot."""
    stirrups = {}
    for side in ("L", "R"):
        boot = next(obj for obj in parts if obj.name.startswith(f"Boot · folded leather {side}"))
        coords = [vertex.co for vertex in boot.data.vertices]
        low_y, high_y = min(p.y for p in coords), max(p.y for p in coords)
        ball = low_y + .29*(high_y-low_y)
        sole_z = min(p.z for p in coords if abs(p.y-ball)<.016)
        sole = [p for p in coords if abs(p.y-ball)<.024 and p.z < sole_z+.027]
        low_x, high_x = min(p.x for p in sole), max(p.x for p in sole)
        stirrups[side] = Vector(((low_x+high_x)*.5,ball,sole_z-.0035)), (high_x-low_x)*.5
    return stirrups


def solid_parts(kit, west, scratch):
    groups = {"Leather and fittings": [], "Shield": [], "ManePennant": [], "Decal": []}
    for face, tag in zip(kit.faces, kit.face_materials, strict=True):
        groups[tag if tag in groups else "Leather and fittings"].append((face, tag))
    result = []
    for name, faces in groups.items():
        if not faces:
            continue
        source = sorted({i for face, _ in faces for i in face})
        offset = {old: new for new, old in enumerate(source)}
        obj = shell(kit.name + " · " + name, [kit.vertices[i] for i in source],
                    [tuple(offset[i] for i in face) for face, _ in faces])
        for bone, indices in kit.groups.items():
            contained = [offset[i] for i in indices if i in offset]
            if contained:
                obj.vertex_groups.new(name=bone).add(contained, 1.0, "REPLACE")
        region = name in ("Shield", "ManePennant")
        if name == "Decal":
            style = "west_europe" if west else "steppe_nomad"
            obj.data.materials.append(make_decal(style, scratch / f"{style}-mounted-emblem.png"))
            uv = obj.data.uv_layers.new(name=UV_SURFACE)
            for loop in obj.data.loops:
                uv.data[loop.index].uv = kit.decal_uv[source[loop.vertex_index]]
        else:
            labels = ["team" if region else tag for _, tag in faces]
            material, cells = make_atlas(obj.name, labels, team=region)
            if region:
                material.name = f"{TEAM_MATERIAL}_{name}"
            obj.data.materials.append(material)
            uv = surface_uv(obj)
            for face, label in zip(obj.data.polygons, labels, strict=True):
                offset_x, offset_y, scale = cells[label]
                face.use_smooth = label not in ("steel", "edge", "fitting")
                for i in face.loop_indices:
                    u, v = uv.data[i].uv
                    uv.data[i].uv = (offset_x + scale * min(.98,max(.02,.5+.76*u)),
                                     offset_y + scale * min(.98,max(.02,.16+.62*v)))
        result.append(obj)
    return result


def caparison_hem(obj, team):
    """Leave the pleated lower panels and stitched hems in the natural wool."""
    mesh = obj.data
    uv = mesh.uv_layers[UV_SURFACE].data
    team_index = mesh.materials.find(team.name)
    undyed_depth = .24
    for face in mesh.polygons:
        if face.material_index != team_index:
            continue
        center = sum(uv[index].uv.x for index in face.loop_indices)/face.loop_total
        across = (center*SIZE - MARGIN)/(CELL-2*MARGIN)
        if min(across,1-across) < undyed_depth:
            face.material_index = 0

    wool = mesh.materials[0]
    wool.name = "Aegis caparison · undyed stitched wool panels"
    shader = wool.node_tree.nodes.get("Principled BSDF")
    image = shader.inputs["Base Color"].links[0].from_node.image
    rgba = np.empty((SIZE,SIZE,4),dtype=np.float32)
    image.pixels.foreach_get(rgba.ravel())
    coords = np.clip((np.arange(CELL,dtype=np.float32)-MARGIN+.5)/(CELL-2*MARGIN),0,1)
    across, along = np.meshgrid(coords,coords)
    hem = np.minimum(across,1-across)
    soil = .24*(1-np.clip(hem/.12,0,1))**1.7
    seam = np.exp(-((hem-.046)/.010)**2)
    thread = np.exp(-((hem-.058)/.005)**2)*(.50+.50*np.cos(tau*52*along))**3
    fold = .12*np.sin(9*pi*(1-along)+.23)+.046*np.sin(17*pi*(1-along)+.05)
    bloom = np.exp(-((hem-.023)/.017)**2)
    pigment = 1-soil-.27*seam+.20*thread+(.06+fold)*bloom+fold
    swatch = rgba[:CELL,:CELL,:3]
    swatch[:] = np.clip(swatch*pigment[...,None],0,1)
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    image.pack()


def blanket(horse, west):
    """A shaped wool caparison or rectangular felt saddle rug, supported along the back."""
    tree = surface_tree(horse)
    cross, length = (31, 15) if west else (17, 9)
    start_y, end_y = (-.227, .337) if west else (-.101, .203)
    rows, pins = [], {}
    for row in range(length):
        along = row / (length-1)
        y = start_y+(end_y-start_y)*along
        top, _, _, _ = tree.ray_cast(Vector((0, y, 1.05)), Vector((0, 0, -1)), 1.0)
        z_saddle = top.z + .011
        outer = max(abs(v.co.x) for v in horse.data.vertices if abs(v.co.y-y) < .047 and v.co.z > .34)
        width = outer + (.023 if west else .014)
        drape_low = (.305 + .052*abs(2*along-1)**2) if west else (.445 + .028*abs(2*along-1)**4)
        main_fold = .011 if west else .008
        minor_fold = .005 if west else .004
        crease = main_fold*sin(9*pi*along + .23) + minor_fold*sin(17*pi*along + .05)
        line = []
        for i in range(cross):
            # The cloth's exterior faces outward with the saddle rows running front to back.
            angle = pi*(.5-i/(cross-1))
            side = 1 if angle >= 0 else -1
            hang = abs(sin(angle))
            x = width*sin(angle) + side*hang**4*crease
            z = z_saddle - (z_saddle-drape_low)*(1-cos(angle))**.77 + .58*hang**3*crease
            if hang > .3:
                hit, _, _, _ = tree.ray_cast(Vector((side*.31, y, z)), Vector((-side, 0, 0)), .31)
                if hit is not None:
                    x = side*max(abs(x), abs(hit.x)+.012)
            panel_end = (.016 if west else .007)*(2*along-1)*hang**3
            line.append((x, y+panel_end-.009*sin(pi*along)*hang**3, z))
            if hang < .39:
                pins[row*cross+i] = 1 if hang < .26 else .72
        rows.append(line)
    textile = "surcoat" if west else "deel"
    cloth = drape("Aegis · full wool caparison" if west else "Steppe · woven saddle rug", rows, pins, textile,
                  mass=.39 if west else .47, bending=.70, layered=(horse,), facing=.0021, along=2, across=3 if west else 4)
    # The final lattice chords must clear the body, including the croup and scapula.
    # Re-seat the two tessellations along the same outer surface before baking folds.
    for panel in (cloth.high,cloth.game):
        for vertex in panel.data.vertices:
            x,y,z=vertex.co
            if abs(x) < (.092 if west else .057):
                top, _, _, _ = tree.ray_cast(Vector((x,y,1.05)),Vector((0,0,-1)),1.0)
                if top is not None:
                    vertex.co.z=max(z,top.z+(.019 if west else .010))
            else:
                side=1 if x>0 else -1
                edge, _, _, _ = tree.ray_cast(Vector((side*.32,y,z)),Vector((-side,0,0)),.32)
                if edge is not None:
                    vertex.co.x=side*max(abs(x),abs(edge.x)+(.022 if west else .014))
        panel.data.update()
    team = pack_soldier_cloth([("Horse blanket", [cloth])])
    if west:
        caparison_hem(cloth.game, team)
        team.name = f"{TEAM_MATERIAL}_Caparison"
    cloth.game.vertex_groups.new(name="Withers").add(range(len(cloth.game.data.vertices)), 1, "REPLACE")
    return cloth.game


def strap(name, points, widths, weights, leather):
    """An anchored leather strip deforms between its ends instead of leaving the fitting."""
    rows = [[p + Vector((offset, 0, 0)) for offset in (-w/2, w/2)]
            for p, w in zip(points, widths, strict=True)]
    part = panel_mesh(name, rows)
    part.data.materials.append(leather)
    for row, pair in enumerate(weights):
        for bone, fraction in pair.items():
            group = part.vertex_groups.get(bone) or part.vertex_groups.new(name=bone)
            group.add([row*2, row*2+1], fraction, "REPLACE")
    return part


def leather_head(kit, horse, horse_point, west):
    head = kit.brush("HorseHead")
    tree = surface_tree(horse)
    nose = horse_point(Vector((0,-.848,1.108)))
    collar = []
    for y in (nose.y-.010, nose.y+.004):
        band = []
        for i in range(10):
            theta = tau*i/10
            radial = Vector((cos(theta), 0, sin(theta)))
            center = Vector((0, y, nose.z))
            hit, _, _, _ = tree.ray_cast(center+radial*.10, -radial, .13)
            band.append((hit if hit is not None else center + .041*radial) + .0038*radial)
        collar.append(band)
    head.sections(collar, "belt", OPEN)
    rings = []
    for sign in (-1,1):
        side = sign * .045
        cheek = horse_point(Vector((sign*.092,-.650,1.293)))
        top = horse_point(Vector((sign*.063,-.596,1.367)))
        bit = Vector((side, nose.y+.006, nose.z-.008))
        strip = [(point.x,point.y + offset,point.z + .35*offset)
                 for point in (top,cheek,bit) for offset in (-.004,.004)]
        head.solid(strip, ((0,1,3,2),(2,3,5,4)), "hide")
        head.jewel(bit, (.006,.006,.008), "fitting")
        rings.append(bit)
    if west:
        head.plate([horse_point(Vector(p)) for p in ((-.041,-.675,1.351),(0,-.700,1.365),
                    (.041,-.675,1.351),(.039,-.762,1.278),(0,-.795,1.233),(-.039,-.762,1.278))],
                   (0,-.004,.007), "helmet")
    return rings


def horse_tack(horse, horse_point, saddle, saddle_width, stirrups, bind, frames, west, scratch):
    cloth = blanket(horse, west)
    kit = UnitMesh("Worked leather saddle and bridle")
    kit.decal_uv = {}
    seat = kit.brush("Withers")
    z, y = saddle.z, saddle.y
    edge=saddle_width+.012
    x=saddle.x
    seat.loft([(x,y,z-.024,edge,.131),(x,y,z-.008,.89*edge,.119),(x,y+.009,z+.012,.71*edge,.103)], "hide", 10, (False,True))
    seat.loft([(x,y-.068,z+.003,.77*edge,.027),(x,y-.087,z+.027,.66*edge,.022)], "belt", 8, (False,True))
    seat.loft([(x,y+.090,z+.002,.72*edge,.021),(x,y+.092,z+.031,.61*edge,.019)], "belt", 8, (False,True))
    leather, _ = make_atlas("Stirrup and rein leather", ("belt",))
    straps = []
    for sign, side in ((-1,"R"),(1,"L")):
        floor, half_width = stirrups[side]
        allowance = half_width + .007
        stirrup = kit.brush(f"Foot.{side}")
        # A real opening above the tread leaves room for each rider's boot.
        ring = [(floor.x-allowance,floor.y,floor.z),(floor.x+allowance,floor.y,floor.z),
                (floor.x+allowance,floor.y+.005,floor.z+.035),(floor.x+.013,floor.y+.015,floor.z+.058),
                (floor.x-.013,floor.y+.015,floor.z+.058),(floor.x-allowance,floor.y+.005,floor.z+.035)]
        for a,b in zip(ring, ring[1:]+ring[:1], strict=True):
            stirrup.rod(a,b,.0035,.0035,"steel",4,OPEN)
        tied = Vector((floor.x,floor.y+.015,floor.z+.058))
        start = Vector((x+sign*.76*edge,y-.028,z+.004))
        turn = start.lerp(tied,.46)+Vector((sign*.025,.008,0))
        straps.append(strap(f"{side} saddle leather", (start,turn,tied), (.014,.012,.010),
                            ({"Withers":1},{"Withers":.55,f"Foot.{side}":.45},{f"Foot.{side}":1}), leather))
    for bit in leather_head(kit, horse, horse_point, west):
        if west:
            anchor = palm(frames, "L")
            bone = "Hand.L"
        else:
            anchor = Vector((.037 if bit.x>0 else -.037,y-.093,z+.015))
            bone = "Withers"
        arc = bit.lerp(anchor,.52)+Vector((.011 if bit.x>0 else -.011,.010,-.027))
        straps.append(strap("Leather rein",(bit,arc,anchor),(.006,.006,.005),
                            ({"HorseHead":1},{"HorseHead":.46,bone:.54},{bone:1}),leather))
    if not west:
        # A split wool pennant opens sideways behind the poll, clear of the eye and bow.
        tip = horse_point(Vector((0,-.560,1.361)))
        bind["Pennant"] = (tip, "HorseHead")
        pennant = kit.brush("Pennant")
        pennant.rod(tip, tip+Vector((0,.009,.184)), .0043,.003,"ash",5,OPEN)
        flag = [tip+Vector(p) for p in ((0,.006,.182),(.085,.120,.171),(.147,.191,.127),
                 (.111,.164,.103),(.137,.197,.057),(.082,.095,.068),(0,.007,.050))]
        pennant.solid(flag, ((0,1,5,6),(1,2,3,5),(3,4,5)), "ManePennant")
        mark = [tip+Vector(p) for p in ((.013,.022,.083),(.052,.074,.092),(.048,.067,.136),(.012,.018,.150))]
        decal(pennant, mark)
    return [cloth, *straps, *solid_parts(kit, west, scratch)]


def palm(frames, side):
    bind = (-.451,-.047,.889) if side=="R" else (.452,.022,.888)
    return frames[f"Hand.{side}"] @ Vector(bind)


def decal(brush, points):
    kit = brush.mesh
    start = len(kit.vertices)
    brush.solid(points, ((0,1,2,3),), "Decal")
    kit.decal_uv.update({start+i:uv for i,uv in enumerate(((0,0),(1,0),(1,1),(0,1)))})


def helmets(kit, transform, west):
    head = kit.brush("Head")
    if west:
        neck = kit.brush("Neck")
        mail = ((1.434,.104,.099),(1.468,.093,.096),(1.521,.084,.098),(1.572,.092,.102))
        neck.sections([[transform@Vector((w*cos(a),.037+d*sin(a),z))
                        for a in (tau*i/10 for i in range(10))] for z,w,d in mail], "mail", OPEN)
        # Nearly square iron cylinder with a recessed visor slit and a softer crown shoulder.
        profiles = ((1.536,.107,.126),(1.632,.117,.133),(1.651,.119,.133),(1.671,.118,.132),
                    (1.744,.116,.128),(1.788,.108,.115),(1.814,.082,.088),(1.824,.037,.046))
        rings = []
        for z,w,d in profiles:
            rings.append([transform @ Vector((w*cos(a),.019+d*sin(a),z))
                          for a in (tau*(i+.5)/12 for i in range(12))])
        head.sections(rings[:3], "helmet", (True,False))
        # The slot is a true inset under the front of the upper plate.
        slit = [(1.651,.115,.106),(1.671,.115,.106)]
        inset = [[transform@Vector((w*cos(a),.019+d*sin(a),z)) for a in (tau*(i+.5)/12 for i in range(12))]
                 for z,w,d in slit]
        head.sections([rings[2],inset[0]], "steel", OPEN)
        head.sections(inset, "sole", OPEN)
        head.sections([inset[1],rings[3]], "edge", OPEN)
        head.sections(rings[3:], "helmet", (False,True))
        for x in (-.068,.068):
            point = transform @ Vector((x,-.090,1.619))
            head.jewel(point, (.0045,.004,.0045), "fitting")
    else:
        sections = ((1.659,.019,.115,.121),(1.687,.023,.127,.130),(1.721,.027,.126,.126),
                    (1.738,.035,.110,.114),(1.790,.045,.087,.088),(1.849,.061,.054,.054),
                    (1.895,.073,.024,.023),(1.904,.077,.007,.009))
        rings = [[transform @ Vector((w*cos(a), y+d*sin(a), z+(.003 if row<4 else 0)*sin(5*a)))
                  for a in (tau*i/10 for i in range(10))] for row,(z,y,w,d) in enumerate(sections)]
        head.sections(rings[:4], "hide", (False,False))
        head.sections(rings[3:], "lining", (False,True))
        for side in (-1,1):
            strip = [transform @ Vector((side*x,y,z)) for x,y,z in ((.095,.063,1.713),(.097,.116,1.697),
                     (.071,.126,1.544),(.104,.072,1.542),(.110,.065,1.621))]
            head.plate(strip, (.003,0,0), "lining")


def pauldrons(kit, bind):
    """Steel shoulder lames seated directly over the posed mail's joint line."""
    for sign,side in ((-1,"R"),(1,"L")):
        brush=kit.brush(f"Arm.{side}")
        origin=bind[f"Arm.{side}"][0]
        elbow=bind[f"Fore.{side}"][0]
        axis=(elbow-origin).normalized()
        out=Vector((sign,0,0))
        out=(out-axis*out.dot(axis)).normalized()
        up=axis.cross(out)
        if up.z<0:
            up=-up
        profiles=((-.026,.030,.023),(-.002,.046,.041),(.022,.046,.037),(.041,.033,.028))
        rings=[]
        for distance,width,rise in profiles:
            base=origin+distance*axis
            line=[]
            for i in range(7):
                angle=-.74+3.68*i/6
                line.append(base + cos(angle)*out*width + sin(angle)*up*rise)
            rings.append(line)
        faces=[(r*7+i,r*7+i+1,(r+1)*7+i+1,(r+1)*7+i)
               for r in range(3) for i in range(6)]
        brush.solid([p for ring in rings for p in ring],faces,"helmet")
        edges=[(p,q) for p,q in zip(rings[2],rings[3],strict=True)]
        rows=[p*.26+q*.74 for p,q in edges]+rings[3]
        brush.solid([p+.0018*up for p in rows], [(i,i+1,i+8,i+7) for i in range(6)],"steel")


def knight_kit(kit, bind, palms):
    pauldrons(kit,bind)
    right = kit.brush("Hand.R")
    handle = palms["R"]
    axis = Vector((-.07,-.61,.78)).normalized()
    a,b = handle-.255*axis,handle+.453*axis
    right.rod(a,b,.011,.006,"ash",7)
    right.rod(handle-.022*axis,handle+.047*axis,.014,.012,"belt",7,OPEN)
    right.rod(b-.046*axis,b+.017*axis,.009,.007,"helmet",7,OPEN)
    end=b+.096*axis
    side=Vector((.015,0,0))
    right.plate([b-side,b+side,b+.040*axis+.69*side,end,b+.040*axis-.69*side],(0,.009,.005),"edge")
    left = kit.brush("Fore.L")
    center = palms["L"]+Vector((.038,-.052,.018))
    outline = ((-.093,.108),(-.051,.119),(.049,.119),(.090,.103),(.079,.011),(.051,-.070),
               (0,-.121),(-.053,-.067),(-.078,.011))

    def surface(u,v,back=0):
        return center+Vector((u,.26*u+.018*(u/.093)**2+back,v))

    left.sections([[surface(x,y,offset) for x,y in outline] for offset in (.012,-.002)], "hide", (True,False))
    left.sections([[surface(x*k,y*k,-.004) for x,y in outline] for k in (1,.91)], "fitting", OPEN)
    front = [surface(x*.91,y*.91,-.004) for x,y in outline]
    left.solid([*front,surface(0,0,-.005)], [(i,(i+1)%len(front),len(front)) for i in range(len(front))], "Shield")
    for x in (-.043,.043):
        left.rod(surface(x,-.036,.011),surface(x,.044,.015),.009,.009,"belt",5,OPEN)
    # Split the decal along the ridge so the cross sits on the curved shield.
    points = [surface(x,z,-.008) for z in (-.057,.077) for x in (-.056,0,.056)]
    start = len(kit.vertices)
    left.solid(points, ((0,1,4,3),(1,2,5,4)), "Decal")
    kit.decal_uv.update({start+i:(i%3/2,i//3) for i in range(6)})


def bow_kit(kit, bind, palms):
    grip = palms["L"]
    bind["BowGrip"] = (grip, "Fore.L")
    brush = kit.brush("BowGrip")
    chord = ((.022,.211,.0035),(.064,.175,.007),(.046,.115,.011),(0,0,.014),
             (.046,-.115,.011),(.064,-.175,.007),(.022,-.211,.0035))
    points = [grip+Vector((-.66*dy,dy,z)) for dy,z,_ in chord]
    rings = []
    for i,(point,(_,_,radius)) in enumerate(zip(points,chord,strict=True)):
        tangent = (points[min(i+1,6)]-points[max(i-1,0)]).normalized()
        lat = tangent.cross(Vector((0,1,0))).normalized()
        depth = lat.cross(tangent).normalized()
        rings.append([point+radius*(lat*cos(a)+.69*depth*sin(a)) for a in (tau*j/6 for j in range(6))])
    brush.sections(rings, "ash")
    brush.rod(grip-Vector((0,0,.031)),grip+Vector((0,0,.032)),.013,.013,"hide",6,OPEN)
    for tip, shoulder in ((0,1),(6,5)):
        a=points[tip]
        brush.rod(a,a.lerp(points[shoulder],.40),.004,.006,"linen",6)
    for name,point in zip(("UpperString","LowerString"),(points[0],points[-1]),strict=True):
        bind[name]=(point,"BowGrip")
        kit.brush(name).rod(point,palms["R"],.002,.0022,"linen",3,OPEN)
    armor = kit.brush("Chest")
    chest = bind["Chest"][0]
    a=chest+Vector((-.041,.112,-.092))
    b=chest+Vector((-.091,.107,.099))
    armor.rod(a,b,.024,.034,"hide",8)
    armor.rod(a.lerp(b,.89),b,.037,.038,"fitting",8,OPEN)
    for i in range(3):
        offset=Vector(((i-1)*.015,.004 if i==1 else -.008,0))
        tip=b+Vector(((i-1)*.026,0,.083+.020*(i==1)))
        armor.rod(a.lerp(b,.62)+offset,tip,.0024,.0024,"ash",4,OPEN)
        armor.plate([tip+Vector(p) for p in ((0,0,-.036),(.014,0,-.021),(.010,0,-.004),(0,0,-.009))],
                    (0,.0023,0),"linen")


def rider_kit(bind, frames, west, scratch):
    kit=UnitMesh("Rider's helm and weapons")
    kit.decal_uv={}
    palms={side:palm(frames,side) for side in ("L","R")}
    helmets(kit,frames["Head"],west)
    if west:
        knight_kit(kit,bind,palms)
        # Flag motion belongs to this named existing slot even on an unflagged lance.
        bind["Pennant"]=(palms["R"],"Hand.R")
    else:
        bow_kit(kit,bind,palms)
    return solid_parts(kit,west,scratch),palms
