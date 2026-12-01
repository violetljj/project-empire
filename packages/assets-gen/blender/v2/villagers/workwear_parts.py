"""Six western workwear pieces cut for the anatomical A-pose donor."""

from math import cos, exp, pi, sin, tau

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from mesh import surface_uv
from unit_mesh import UnitMesh
from villagers.body import ease, shell
from villagers.cloth_fit import DrapedPanel, drape, panel_mesh


def interpolated(sections, subdivisions=2):
    rows = []
    for a, b in zip(sections[:-1], sections[1:], strict=True):
        for step in range(subdivisions):
            t = step / subdivisions
            rows.append(tuple(x + (y-x)*t for x, y in zip(a, b, strict=True)))
    rows.append(sections[-1])
    return rows


def rings(sections, columns, *, wrinkle=0, center_x=0):
    result = []
    for row, (z, width, front, back, center_y) in enumerate(sections):
        points = []
        for i in range(columns):
            a = pi + tau*i/columns
            ripple = wrinkle*(.65*sin(7*a+.18*row) + .35*sin(11*a-.29*row))
            points.append((center_x + (width+ripple)*sin(a),
                           center_y - ((front if cos(a)>0 else back)+ripple)*cos(a),
                           z + .57*ripple*cos(2*a)))
        result.append(points)
    return result


def hood(body):
    # Two sides join at the crown. The pinned opening runs over the brow and to the front throat.
    profile = interpolated(((1.788,.036,.037,.034,.10), (1.775,.071,.073,.067,.27),
                            (1.738,.104,.107,.091,.54), (1.686,.115,.126,.100,.85),
                            (1.630,.112,.120,.103,.83), (1.580,.103,.106,.105,.72),
                            (1.536,.126,.110,.120,.59), (1.512,.142,.116,.136,.48)))
    rows, anchors = [], {}
    cols = 33
    for row, (z,width,front,back,opening) in enumerate(profile):
        line = []
        for j in range(cols):
            a = opening + (tau-2*opening)*j/(cols-1)
            below = row/(len(profile)-1)
            gather = (.005*sin(5*a+.69*row) + .004*sin(9*a-.31*row))*below
            droop = .030*(1-cos(a))*.5*below**3
            line.append(((width+gather)*sin(a), .029 + .016*below - ((front if cos(a)>0 else back)+gather)*cos(a),
                         z-droop+.010*sin(a)*below))
            if row in (0,1) or j in (0,cols-1):
                anchors[row*cols+j] = 1 if row in (0,1) or row in (4,5,6,11) else .82
            elif j in (1,cols-2) and 4 <= row <= 11:
                anchors[row*cols+j] = .45
        rows.append(line)
    # A sewn closing dart, above and just behind the brow.
    rows[0] = [(.08*x, .046+.10*(y-.046), z+.004) for x,y,z in rows[0]]
    return [drape("Hood · linen crown and neck fall",rows,anchors,"hood",mass=.24,bending=.31,
                  layered=(body,),facing=.005)]


def mantle(body, shirt, sleeves):
    cols, height = 48, 9
    rows = []
    for row in range(height):
        t = row/(height-1)
        line = []
        for i in range(cols):
            a = pi+tau*i/cols
            side, front = sin(a), cos(a)
            ripple = (.008*sin(7*a-.4*t)+.004*sin(12*a+.9*t))*t
            # The shoulder points rise. The front and back hang lower between them.
            outer_z = 1.373 + .078*abs(side)**1.38 + .015*sin(a-.55)
            z = (1-t)*1.554 + t*outer_z + .012*sin(1.5*pi*t) + .006*t*sin(5*a)
            if row == height-1:
                z += .0048*sin(9*a+.7) + .0023*sin(13*a-.2)
            x = (.093+( .259-.093)*t + ripple)*side
            depth = .079 + (.219-.079)*t
            y = .020 - (depth + ripple)*front + .020*t*abs(side)
            line.append((x,y,z))
        rows.append(line)
    pins = {i:1 for i in range(cols)} | {cols+j:.45 for j in range(cols)}
    return [drape("Mantle · shoulder drape and dyed hem",rows,pins,"mantle",mass=.31,bending=.33,
                  closed=True,layered=(body,shirt,*sleeves),facing=.007,hem_team=True,retain=(7,))]


def sleeve(body, side):
    arm = body.parent.data.bones
    shoulder = arm[f"Arm.{side}"].head_local
    elbow = arm[f"Fore.{side}"].head_local
    wrist = arm[f"Hand.{side}"].head_local
    # The linen tucks under the wool at the elbow on a shared, sewn mesh.
    stations = ((-.15,.088,.090),(.03,.095,.096),(.24,.092,.090),(.47,.081,.082),
                (.66,.077,.076),(.73,.075,.074),(.79,.063,.063),(.99,.053,.053),
                (1.28,.049,.047),(1.46,.046,.045),(1.54,.052,.050),(1.62,.045,.044))
    direction = (wrist-shoulder).normalized()
    front = (Vector((0,-1,0)) - direction*direction.dot(Vector((0,-1,0)))).normalized()
    across = front.cross(direction).normalized()
    cols = 27
    rows = []
    for k,(t,width,depth) in enumerate(interpolated(stations)):
        if t <= 1:
            center = shoulder.lerp(elbow,t)
        else:
            center = elbow.lerp(wrist,t-1)
        ring = []
        for i in range(cols):
            a = pi+tau*i/cols
            wrinkle = .0055*sin(5*a+1.7*k)*max(0,t)
            # The two compression ridges bend around the elbow into the sleeve seam.
            pinch = .048*sin(a+.38)
            bunched = .023*exp(-((t-.90-pinch)/.059)**2) + .020*exp(-((t-1.13+pinch)/.073)**2)
            wrinkle += bunched*(.57+.43*max(0,cos(a-.65)))
            ring.append(center + (width+wrinkle)*sin(a)*across + (depth+wrinkle)*cos(a)*front)
        rows.append(ring)
    pins = {i: 1 for i in range(cols)} | {cols+i:.60 for i in range(cols)}
    pins.update({12*cols+i:.32 for i in range(cols)})
    return drape(f"Tunic · wool and rolled linen sleeve {side}",rows,pins,"sleeve",
                 mass=.24,bending=.28,closed=True,layered=(body,),facing=.0047,
                 retain=(10,12,13,14,20),along=3,across=3)


def hose(body, direction):
    cols = 20
    sections = interpolated(((.654,.074,.069,.064,.046),
                             (.584,.072,.068,.069,.050),(.481,.069,.069,.082,.056),
                             (.368,.065,.064,.073,.067),(.246,.054,.054,.056,.061)))
    rows = rings(sections,cols,wrinkle=.0038,center_x=.140*direction)
    pins = {i:1 for i in range(cols)}
    return drape(f"Tunic · lower hose {'L' if direction>0 else 'R'}",rows,pins,"hose",mass=.26,bending=.31,
                 closed=True,layered=(body,),facing=0,along=3,across=3)


def tunic(body):
    # Flared skirt sewn to a shoulder and waist block rather than copied from the torso.
    sections = interpolated(((1.536,.103,.084,.094,.033),(1.487,.153,.116,.111,.029),
                             (1.411,.207,.166,.132,.028),(1.311,.185,.171,.145,.019),
                             (1.173,.171,.158,.128,.023),(1.054,.185,.166,.143,.027),
                             (.978,.202,.164,.148,.024),(.883,.227,.178,.168,.021),
                             (.773,.254,.195,.191,.018),(.676,.276,.197,.203,.017),
                             (.624,.283,.210,.202,.021),(.592,.282,.208,.202,.025)))
    cols = 40
    rows = rings(sections,cols,wrinkle=.016)
    waist = 10
    waist_z = sections[waist][0]
    for row in range(waist+1,len(sections)):
        z,width,front,back,center_y = sections[row]
        hang = (waist_z-z)/(waist_z-sections[-1][0])
        depth = .043*ease(0,.16,hang)*(1-.70*hang)
        for i in range(cols):
            a = pi+tau*i/cols
            # The fixed waist gathers fan out as the skirt widens and the folds relax.
            fan = 6*a+.6+1.20*hang*sin(a-.30)
            gather = depth*(.78*cos(fan)+.22*cos(2*fan+.65))
            hem = .0048*sin(9*a+.15)+.0025*sin(13*a+.70) if row == len(sections)-1 else 0
            radius = front if cos(a)>0 else back
            rows[row][i] = ((width+gather)*sin(a),center_y-(radius+gather)*cos(a),z+hem)
    pins = {i:1 for i in range(cols)} | {cols+i:.60 for i in range(cols)}
    pins.update({waist*cols+i:.95 for i in range(cols)})
    shirt = drape("Tunic · rust wool body and gathered skirt",rows,pins,"rust",mass=.33,bending=.38,
                  closed=True,layered=(body,),facing=.0068)
    return [shirt,sleeve(body,"L"),sleeve(body,"R"),hose(body,-1),hose(body,1)]


def apron(body, shirt):
    cols, height = 29, 23
    fabric = surface_tree(shirt.game)
    seam_y = []
    for i in range(cols):
        x = .011 + .145*(2*i/(cols-1)-1)
        waist,_,_,_ = fabric.ray_cast(Vector((x,-.45,1.037)),Vector((0,1,0)),.55)
        seam_y.append(waist.y-.012)
    rows = []
    for row in range(height):
        t = row/(height-1)
        line = []
        for i in range(cols):
            u = 2*i/(cols-1)-1
            width = .145 + .087*t**.79 - .011*t*t
            fan = 3.35*pi*u+.39+.57*t+.24*u*t
            depth = .013+.027*exp(-((t-.25)/.21)**2)
            gathered = -.207-.045*t+.060*u*u-depth*cos(fan)+.0066*cos(2*fan-.60)
            drop = ease(0,.24,t)
            y = (1-drop)*seam_y[i]+drop*gathered
            z = 1.037 - .471*t + t*t*(.022*u-.011*cos(3*u))
            if row == height-1:
                z += .0054*sin(8*pi*u+.6) + .0025*sin(13*pi*u-.3)
            line.append((.011 + width*u + .029*t*sin(1.8*u),y,z))
        rows.append(line)
    pins = {i:1 for i in range(cols)} | {cols+i:.82 for i in range(cols)}
    return [drape("Apron · gathered linen front",rows,pins,"apron",mass=.23,bending=.25,
                  layered=(body,shirt.high),facing=.0062,along=3)]


def surface_tree(obj):
    return BVHTree.FromPolygons([vertex.co for vertex in obj.data.vertices],
                                [face.vertices for face in obj.data.polygons])


def belt_and_pouch(body, shirt, apron_panel):
    cols = 40
    fabric = [surface_tree(piece.game) for piece in (shirt,apron_panel)]

    def cloth_radius(center,out):
        start = center+.55*out
        hits = [surface.ray_cast(start,-out,.55)[0] for surface in fabric]
        return max((hit-center).dot(out) for hit in hits if hit is not None)

    belt_rows = []
    waist_rows = (1.054,1.041,1.025,1.011,.998)
    for z in waist_rows:
        center = Vector((0,.024,z))
        ring = []
        for i in range(cols):
            a = pi+tau*i/cols
            out = Vector((sin(a),-cos(a),0))
            # A leather wrap sits against the set tunic and over the gathered apron edge.
            ring.append(center+(cloth_radius(center,out)+.0175)*out)
        belt_rows.append(ring)
    belt_pins = {row*cols+i:1 if row in (0,4) else .92 for row in range(5) for i in range(cols)}
    belt = drape("Belt · split leather strap",belt_rows,belt_pins,"belt",mass=.38,bending=.73,
                 closed=True,layered=(body,shirt.high,apron_panel.high),facing=.0047,along=4,retain=(2,))
    # Retopology must leave room for the leather facing against the reduced tunic.
    samples = cols//2
    for vertex in belt.game.data.vertices:
        z = waist_rows[2*(vertex.index//samples)]
        center = Vector((0,.024,z))
        direction = Vector((vertex.co.x,vertex.co.y-.024,0)).normalized()
        vertex.co = center+(cloth_radius(center,direction)+.020)*direction
    belt.game.data.update()
    strap_center = belt.game.data.vertices[samples+samples//2].co
    pouch_loop = belt.game.data.vertices[samples+samples//2+3].co
    center_x = pouch_loop.x+.019
    # Set the hanging leather outside the gathered linen before starting collision.
    pocket_profile = []
    for z,width,depth,back in ((1.014,.046,.023,.028),(.976,.065,.035,.031),(.918,.070,.041,.030),
                               (.863,.056,.032,.024),(.849,.041,.025,.019)):
        front = min(
            (vertex.co.y for panel in (shirt.high,apron_panel.high) for vertex in panel.data.vertices
             if abs(vertex.co.x-center_x)<width+.009 and abs(vertex.co.z-z)<.023),
            default=pouch_loop.y,
        )
        y = min(pouch_loop.y-.026,front-back-.011)
        pocket_profile.append((z,width,depth,back,y))
    pocket_rows = rings(interpolated(pocket_profile),20,center_x=center_x,wrinkle=.004)
    pocket = drape("Belt · sewn leather pouch",pocket_rows,{i:1 for i in range(20)},"pouch",mass=.34,
                   bending=.55,closed=True,layered=(body,apron_panel.high),facing=.0042,along=3,across=3)
    flap_rows = []
    mouth_front = pocket_profile[0][4]-pocket_profile[0][2]
    pouch_front = pocket_profile[2][4]-pocket_profile[2][2]
    for r in range(9):
        t = r/8
        y = (1-t)*mouth_front+t*pouch_front-.015
        flap_rows.append([(center_x + (.060-.009*t*t)*u, y+.008*u*u,
                           1.014-.093*t+.023*u*u*t**2) for u in (2*j/14-1 for j in range(15))])
    flap_pins = {i:1 for i in range(15)} | {15+i:.68 for i in range(15)}
    flap = drape("Belt · folded pouch flap",flap_rows,flap_pins,"pouch",mass=.35,bending=.62,
                 layered=(body,pocket.high),facing=.0048)
    strap_start = pouch_loop + Vector((.010,-.005,.004))
    strap_end = Vector((center_x,pocket_profile[0][4]+.005,1.004))
    strap_mid = strap_start.lerp(strap_end,.55) + Vector((0,0,.008))
    hanger = panel_mesh("Belt · leather pouch loop",
                        [[p+Vector((dx,0,0)) for dx in (-.011,.011)]
                         for p in (strap_start,strap_mid,strap_end)])
    kit = UnitMesh("Belt · forged brass fittings")
    metal = kit.brush("Spine")
    z,y = strap_center.z,strap_center.y-.003
    for a,b in (((-.034,y,z-.020),(.035,y,z-.020)),((-.034,y,z+.020),(.035,y,z+.020)),
                ((-.034,y,z-.020),(-.034,y,z+.020)),((.035,y,z-.020),(.035,y,z+.020)),
                ((-.028,y-.003,z),(.029,y-.003,z))):
        metal.rod(a,b,.0063,.006,"fitting",6)
    button = flap.game.data.polygons[3*7+3].center
    metal.jewel((button.x,button.y-.003,button.z),(.011,.007,.011),"fitting")
    fittings = shell(kit.name,kit.vertices,kit.faces)
    surface_uv(fittings)
    return [belt,pocket,flap,DrapedPanel(None,hanger,"belt",.004),
            DrapedPanel(None,fittings,"brass",0)]


def boots(body):
    # Fit the smaller lasts beneath the unchanged leg rig. The covered feet are discarded.
    vertices = []
    for vertex in body.data.vertices:
        x,y,z = vertex.co
        lateral = .160 if x>0 else -.158
        taper = .70+.30*ease(.08,.44,z)
        sole_height = .76+.24*ease(.055,.235,z)
        vertices.append((lateral+(x-lateral)*taper,.033+(y-.033)*taper,z*sole_height))
    last = shell("Reduced boot lasts",vertices,[face.vertices[:] for face in body.data.polygons])
    result = []
    for side in (-1,1):
        label = "L" if side>0 else "R"
        cols = 24
        sections = interpolated(((.296,.066,.065,.069,.066),(.283,.071,.070,.073,.064),
                                 (.230,.061,.064,.072,.065),(.174,.055,.060,.069,.059),
                                 (.128,.052,.064,.062,.051),(.091,.061,.095,.067,.041),
                                 (.064,.070,.124,.075,.032),(.034,.072,.136,.085,.028)))
        sections.extend(((.028,.074,.139,.088,.027),(.019,.075,.141,.091,.026),
                         (.008,.072,.135,.087,.026)))
        rows = rings(sections,cols,wrinkle=.0041,center_x=.160*side)
        pins = {i:.85 for i in range(cols)}
        pins.update({row*cols+i:1 for row in range(len(rows)-4,len(rows)) for i in range(cols)})
        boot = drape(f"Boot · folded leather {label}",rows,pins,"boot",mass=.43,bending=.70,
                      closed=True,layered=(last,),facing=.0055,sole=True)
        result.append(boot)
    bpy.data.objects.remove(last,do_unlink=True)
    return result
