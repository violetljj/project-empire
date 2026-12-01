"""The five fitted soldier garments on the shared anatomical donor."""

from math import cos, exp, pi, sin, tau

import bmesh
from mathutils import Vector

from heraldry import make_decal
from mesh import UV_SURFACE
from villagers.body import ease
from villagers.cloth_fit import DrapedPanel, drape, panel_mesh
from villagers.workwear import cut_skirt_vents, weight_hem
from villagers.workwear_parts import interpolated, rings, surface_tree


def gambeson(body):
    sections = ((1.550,.103,.097,.087,.033),(1.492,.165,.120,.103,.030),
                (1.413,.216,.141,.125,.023),(1.320,.198,.172,.134,.023),
                (1.223,.177,.148,.120,.023),(1.143,.173,.151,.118,.029),
                (1.064,.178,.145,.126,.032),(.982,.201,.153,.139,.034),
                (.916,.228,.164,.146,.033),(.859,.237,.172,.151,.032),
                (.804,.240,.172,.151,.033))
    columns = 36
    levels = interpolated(sections)
    rows = rings(levels, columns, wrinkle=.006)
    for row, ring in enumerate(rows):
        for i, (x, y, z) in enumerate(ring):
            a = pi + tau*i/columns
            loft = (.008+.004*sin(.26*row))*cos(14*a+.17*sin(.32*row))
            ring[i] = (x+loft*sin(a), y-loft*cos(a), z)
    pins = belt_pins(columns, neck_rows=2)
    pins.update({12*columns+i:.55 for i in range(columns)})
    torso = drape("Gambeson · sewn padded body", rows, pins, "quilt",
                  mass=.35, bending=.66, closed=True, layered=(body,),
                  facing=.007, along=3)
    sleeve = ((-.23,.057,.066),(.04,.086,.094),(.33,.083,.087),(.59,.078,.077),
              (.94,.069,.067),(1.13,.065,.063),(1.47,.051,.055),(1.67,.052,.052),
              (1.83,.046,.044))
    return [torso, *(arm_panel(body, side, sleeve, "quilt", "Gambeson", (body,))
                      for side in ("L","R"))]


def mail(body, padding):
    # Shorter than the padding. The elbow can move inside the linen sleeve.
    sections = ((1.527,.115,.108,.101,.031),(1.475,.192,.143,.120,.029),
                (1.411,.234,.168,.153,.025),(1.318,.218,.197,.158,.022),
                (1.226,.193,.175,.143,.025),(1.145,.194,.175,.141,.029),
                (1.064,.202,.169,.151,.030),(.982,.223,.176,.164,.030),
                (.918,.250,.192,.177,.032),(.862,.256,.185,.177,.033))
    columns = 36
    rows = rings(interpolated(sections), columns, wrinkle=.007)
    pins = belt_pins(columns, neck_rows=2)
    pins.update({12*columns+i:.68 for i in range(columns)})
    shirt = drape("Mail · ring hauberk body", rows, pins, "mail",
                  mass=.60, bending=.92, closed=True, layered=(body,padding[0].high),
                  facing=.0045, along=3)
    sleeves = ((-.23,.065,.078),(.10,.109,.118),(.32,.109,.111),
               (.56,.106,.109),(.76,.105,.112),(.96,.111,.111))
    arms = [arm_panel(body, side, sleeves, "mail", "Mail", (body,lining.high))
            for side,lining in zip(("L","R"),padding[1:],strict=True)]
    return [shirt,*arms]


def surcoat(body, hauberk, decal_path):
    sections = ((1.515,.142,.129,.119,.029),(1.482,.218,.141,.128,.026),
                (1.406,.255,.189,.173,.020),(1.322,.235,.216,.177,.022),
                (1.229,.214,.191,.161,.026),(1.122,.214,.190,.160,.029),
                (1.054,.223,.188,.169,.030),(.972,.250,.201,.181,.030),
                (.894,.265,.210,.183,.028),(.794,.272,.214,.185,.026),
                (.682,.284,.215,.186,.027),(.618,.289,.214,.182,.028))
    columns = 40
    rows = rings(interpolated(sections), columns, wrinkle=.007)
    skirt_folds(rows, columns, waist=12, depth=.021)
    for row in (0,1):
        for i,(x,y,z) in enumerate(rows[row]):
            a = pi+tau*i/columns
            rows[row][i] = (x,y,z-(1-.6*row)*.028*cos(a)**2)
    pins = belt_pins(columns, neck_rows=2)
    pins.update({12*columns+i:.92 for i in range(columns)})
    coat = drape("Surcoat · slit dyed wool", rows, pins, "surcoat",
                 mass=.38, bending=.47, closed=True, layered=(body,hauberk[0].high),
                 facing=.007)
    cut_skirt_vents(coat.game)
    for obj in (coat.game,coat.high):
        open_armholes(obj)
    belt = waist_belt(coat.game, 1.048, "Surcoat")
    cross = chest_emblem(coat.game,decal_path)
    return [coat,belt],cross


def trousers(body):
    columns = 28
    hip_sections = ((1.037,.181,.133,.121,.031),(.995,.193,.139,.129,.033),
                    (.916,.223,.127,.143,.035),(.851,.224,.128,.134,.036),
                    (.821,.218,.124,.128,.037))
    hip_rows = rings(interpolated(hip_sections), columns, wrinkle=.004)
    hip = drape("Trousers · gathered waist and seat", hip_rows, belt_pins(columns), "trousers",
                mass=.28, bending=.42, closed=True, layered=(body,),facing=.005,along=3)
    legs = []
    bones = body.parent.data.bones
    for side in ("L","R"):
        thigh = bones[f"Thigh.{side}"].head_local
        knee = bones[f"Shin.{side}"].head_local
        ankle = bones[f"Foot.{side}"].head_local
        stations = ((.861,.122,.103,.108),(.811,.113,.109,.105),(.714,.097,.103,.094),
                    (.629,.091,.093,.088),(.538,.083,.088,.085),(.481,.081,.081,.084),
                    (.400,.075,.066,.084),(.322,.066,.062,.077),(.234,.060,.059,.071))
        rows = []
        for row,(z,w,front,back) in enumerate(interpolated(stations)):
            segment = thigh.lerp(knee,(thigh.z-z)/(thigh.z-knee.z)) if z>=knee.z else \
                      knee.lerp(ankle,(knee.z-z)/(knee.z-ankle.z))
            ring = rings(((z,w,front,back,segment.y),), columns,center_x=segment.x)[0]
            fold = .013*exp(-((z-.532)/.075)**2)*cos(row*.64)
            rows.append([(x+fold*sin(pi+tau*i/columns),y-fold*cos(pi+tau*i/columns),pz)
                         for i,(x,y,pz) in enumerate(ring)])
        leg = drape(f"Trousers · {side} tapered leg",rows,belt_pins(columns),"trousers",
                    mass=.30,bending=.38,closed=True,layered=(body,),facing=.005,along=3,
                    retain=(10,12))
        legs.append(leg)
    return [hip,*legs]


def deel(body, leggings):
    sections = ((1.554,.104,.094,.092,.033),(1.483,.186,.123,.103,.028),
                (1.406,.219,.155,.128,.021),(1.315,.217,.166,.136,.018),
                (1.220,.203,.161,.127,.022),(1.129,.196,.154,.126,.026),
                (1.051,.193,.149,.133,.031),(.973,.221,.177,.162,.033),
                (.891,.250,.197,.179,.030),(.779,.269,.203,.179,.028),
                (.625,.289,.209,.187,.026),(.486,.299,.217,.199,.025))
    columns = 40
    rows = rings(interpolated(sections),columns,wrinkle=.006)
    skirt_folds(rows,columns,waist=12,depth=.027)
    for row in (0,1,2):
        for i,(x,y,z) in enumerate(rows[row]):
            forward = max(0,cos(pi+tau*i/columns))
            rows[row][i] = (x,y,z-.030*forward*(1-.35*row))
    pins = belt_pins(columns, neck_rows=2)
    pins.update({12*columns+i:.88 for i in range(columns)})
    coat = drape("Deel · wool wrap and riding skirts",rows,pins,"deel",
                 mass=.43,bending=.53,closed=True,layered=(body,*(piece.high for piece in leggings)),facing=.0073)
    cut_skirt_vents(coat.game)
    sleeve = ((-.23,.058,.067),(.04,.090,.101),(.31,.087,.093),(.58,.080,.083),
              (.82,.073,.079),(1.05,.066,.070),(1.29,.061,.060),(1.55,.054,.055),
              (1.72,.051,.05),(1.87,.046,.046))
    arms = [arm_panel(body,side,sleeve,"deel","Deel",(body,)) for side in ("L","R")]
    # Woven binding follows the wrap seam. The wool body stays a natural fixed dye.
    seam = ((-.085,1.507),(-.040,1.457),(.002,1.421),(.051,1.379),(.104,1.334),
            (.143,1.291),(.152,1.219),(.147,1.152),(.144,1.079))
    facing = placket(coat.game,seam)
    return [coat,*arms,facing,waist_belt(coat.game,1.049,"Deel")]


def belt_pins(columns, neck_rows=1):
    return {row*columns+i: 1 if row==0 else .67 for row in range(neck_rows)
            for i in range(columns)}


def arm_panel(body, side, stations, surface, title, collisions):
    bones = body.parent.data.bones
    shoulder,elbow,wrist = (bones[f"{name}.{side}"].head_local for name in ("Arm","Fore","Hand"))
    axis = (wrist-shoulder).normalized()
    front = (Vector((0,-1,0))-axis*axis.dot(Vector((0,-1,0)))).normalized()
    across = front.cross(axis).normalized()
    inward = -1 if side=="L" else 1
    seam = shoulder+Vector((.095*inward,0,-.012))
    columns = 24
    rows = []
    pins = {}
    for row,(t,w,d) in enumerate(interpolated(stations)):
        if t<0:
            # The root is stitched inside the body panel; the cap only emerges over the shoulder.
            center = shoulder.lerp(seam,t/stations[0][0])
        else:
            center = shoulder.lerp(elbow,t) if t<=1 else elbow.lerp(wrist,t-1)
        ring = []
        if t<=.05:
            # Keep the sewn cap on its cut line. The unsupported sleeve still hangs under gravity.
            pins.update({row*columns+i:1 for i in range(columns)})
        if surface=="mail" and t>=.85:
            # The turned mail cuff must have room for the padded sleeve through the elbow.
            pins.update({row*columns+i:.92 for i in range(columns)})
        for i in range(columns):
            a = pi+tau*i/columns
            crease = .012*exp(-((t-.98-.052*sin(a))/.082)**2)
            crease += .009*exp(-((t-1.18+.067*sin(a))/.113)**2)
            relief = crease+.0035*sin(7*a+1.4*row)
            radial = (w+relief)*sin(a)*across+(d+relief)*cos(a)*front
            cap = max(0,radial.z-.56*radial.y)/.095 * exp(-((t-.08)/.25)**2)
            # Bring the upper/front cap into the torso's shoulder line, with ease below the arm.
            ring.append(center+radial+cap*Vector((.057*inward,-.014,.056)))
        rows.append(ring)
    sleeve = drape(f"{title} · {side} sleeve",rows,pins,surface,
                   mass=.51 if surface=="mail" else .30,bending=.80 if surface=="mail" else .51,
                   closed=True,layered=collisions,facing=.006,along=3)
    return sleeve


def skirt_folds(rows, columns, *, waist, depth):
    for row in range(waist+1,len(rows)):
        t = (row-waist)/(len(rows)-1-waist)
        space = depth*ease(0,.21,t)*(1-.46*t)
        for i,(x,y,z) in enumerate(rows[row]):
            a = pi+tau*i/columns
            pleat = space*(.80*cos(6*a+.55+t*sin(a))+.20*cos(12*a+.62))
            rows[row][i] = (x+pleat*sin(a),y-pleat*cos(a),z)


def open_armholes(obj):
    edit = bmesh.new()
    edit.from_mesh(obj.data)
    side = edit.loops.layers.uv[UV_SURFACE]
    openings = []
    for face in edit.faces:
        z = face.calc_center_median().z
        u = sum(loop[side].uv.x for loop in face.loops)/len(face.loops)
        reach = .75+.16*abs((z-1.389)/.104)
        if 1.293<z<1.495 and abs(sin(pi+tau*u))>reach:
            openings.append(face)
    bmesh.ops.delete(edit,geom=openings,context="FACES")
    edit.to_mesh(obj.data)
    edit.free()


def front_hit(surface, x, z, clearance):
    coord,_,_,_ = surface.ray_cast(Vector((x,-.60,z)),Vector((0,1,0)),.63)
    if coord is None:
        raise ValueError(f"Garment front does not cover sewn trim at ({x:.3f}, {z:.3f})")
    return (x,coord.y-clearance,z)


def placket(coat, seam):
    surface = surface_tree(coat)
    rows = [[front_hit(surface,x+dx,z,.010) for dx in (-.018,0,.018)] for x,z in seam]
    trim = panel_mesh("Deel · narrow dyed cross-over placket",rows)
    return DrapedPanel(None,trim,"deel_binding",.0045)


def waist_belt(coat, z, label):
    surface = surface_tree(coat)
    rows = []
    for height in (z+.025,z+.008,z-.023):
        center = Vector((0,.030,height))
        ring = []
        for i in range(24):
            a = pi+tau*i/24
            outward = Vector((sin(a),-cos(a),0))
            point,_,_,_ = surface.ray_cast(center+.55*outward,-outward,.55)
            if point is None:
                raise ValueError(f"{label} belt does not cross the garment at {height:.3f}")
            ring.append(point+outward*.017)
        rows.append(ring)
    belt = panel_mesh(f"{label} · cinched leather waist strap",rows,closed=True)
    return DrapedPanel(None,belt,"belt",.0055)


def chest_emblem(coat, path):
    surface = surface_tree(coat)
    rows = [[front_hit(surface,(i/6-.5)*.208,1.442-.215*j/6,.006)
             for i in range(7)] for j in range(7)]
    patch = panel_mesh("Aegis · old ivory cross decal", rows)
    patch.data.materials.append(make_decal("west_europe",path))
    return patch


def split_weights(groups):
    for label, panels in groups:
        if label in ("03 Surcoat","05 Steppe deel"):
            weight_hem(panels[0].game)
