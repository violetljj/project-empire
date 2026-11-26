"""Build the heraldic siege miniatures for the siege and support collection."""

from functools import partial
from math import cos, pi, radians, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Matrix, Vector

from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from siege6_paint import finish_surface, palette
from unit_mesh import UnitMesh
from unit_motion import ground_fall


def rod(brush, start, end, radius, tag, sides=6, taper=None):
    brush.rod(start, end, radius, radius if taper is None else taper, tag, sides)


def beam(brush, a, b, width, depth, tag):
    a, b = Vector(a), Vector(b)
    axis = (b-a).normalized()
    u = axis.cross(Vector((0,0,1)))
    if u.length<.001:
        u = Vector((1,0,0))
    u.normalize()
    v = axis.cross(u).normalized()
    # A hand-planed arris catches a long highlight without changing the sill outline.
    cut = min(width,depth)*.16
    w,h = width/2,depth/2
    profile = ((w-cut,h),(-w+cut,h),(-w,h-cut),(-w,-h),(w,-h),(w,h-cut))
    brush.sections([[p+u*x+v*z for x,z in profile] for p in (a,b)],tag)


def thread(brush, points, radii, tag, sides=5):
    """Loft along the contour of an ornamental curl without internal segment caps."""
    path = list(map(Vector,points))
    rings = []
    for i,(center,r) in enumerate(zip(path,radii)):
        tangent = (path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
        side = tangent.cross(Vector((1,0,0)))
        if side.length<.001:
            side = tangent.cross(Vector((0,1,0)))
        side.normalize()
        up = tangent.cross(side)
        rings.append([center + r*(side*cos(tau*j/sides)+up*sin(tau*j/sides)) for j in range(sides)])
    brush.sections(rings,tag)


def pin(brush, x, y, z, radius, tag="gilt"):
    brush.jewel((x,y,z),(radius*.53,radius,radius),tag)


def lily(brush, origin, sideways, vertical, width, height):
    """Raised three-petal device from the brocade, readable after team recoloring."""
    p,u,v = map(Vector,(origin,sideways,vertical))
    for outline in (
        [(-.08,-.33),(-.11,.16),(0,.52),(.11,.16),(.08,-.33)],
        [(-.02,-.26),(-.26,-.13),(-.49,.09),(-.42,.25),(-.23,.20),(-.14,.02)],
        [(.02,-.26),(.26,-.13),(.49,.09),(.42,.25),(.23,.20),(.14,.02)],
        [(-.20,-.23),(.20,-.23),(.16,-.31),(-.16,-.31)]):
        points = [p+u*(x*width)+v*(z*height) for x,z in outline]
        brush.solid(points,[tuple(range(len(points)))],"gilt")


def wheels(mesh, x, front, rear, radius):
    for station,y in (("Front",front),("Rear",rear)):
        for label,side in (("L",-1),("R",1)):
            name = "Wheel"+station+label
            center=Vector((x*side,y,radius))
            mesh.bone(name,center,"Chassis")
            wheel=mesh.brush(name)
            def section(offset,r):
                return [(center.x+side*offset,y+r*cos(tau*i/12),radius+r*sin(tau*i/12)) for i in range(12)]
            # The continuous face has its own round, riveted iron rim painting.
            first=len(mesh.face_materials)
            wheel.sections([section(-.031,radius*.96),section(.024,radius),section(.038,.958*radius)],
                           "wrought")
            mesh.face_materials[first]=mesh.face_materials[-1]="wheel"
            for offset,base,cap,tag in ((.038,.054,.043,"wrought"),(.057,.039,.023,"gilt")):
                wheel.rod((center.x+side*offset,y,radius),(center.x+side*(offset+.019),y,radius),
                          base,cap,tag,7,(False,True))


def carriage(mesh, wide, front, rear, radius):
    mesh.bone("Root",(0,0,0))
    mesh.bone("Chassis",(0,0,radius),"Root")
    base=mesh.brush("Chassis")
    for side in (-1,1):
        x=wide*side
        beam(base,(x,front-.10,radius+.014),(x,rear+.105,radius+.037),.094,.107,"darkwood")
        for y in (front-.06,rear+.07):
            beam(base,(x,y-.021,radius+.025),(x,y+.021,radius+.025),.101,.116,"wrought")
    for y in (front,rear):
        beam(base,(-wide-.023,y,radius),(wide+.023,y,radius),.105,.075,"oak")
    wheels(mesh,wide+.075,front,rear,radius)


def hanging_standard(brush, side, x, y, top, width, drop):
    # Z-fold under the eaves. Independent continuous silk field and slim gold hem.
    grid=[]
    for i in range(5):
        t=i/4
        yy=y+(t-.5)*width
        hem=top-drop*(.72+.28*(1-abs(t*2-1)))
        xx=x+side*(.014*sin(pi*t)+.013*sin(3*pi*t))
        grid.append(((xx,yy,top),(xx+side*.009,yy,hem)))
    for i in range(4):
        a,b=grid[i],grid[i+1]
        outline=[a[0],b[0],b[1],a[1]]
        brush.solid(outline,[(0,1,2,3),(3,2,1,0)],"team")
        aa,bb=Vector(a[1]),Vector(b[1])
        off=Vector((side*.0015,0,.013))
        brush.solid([aa,bb,bb+off,aa+off],[(0,1,2,3),(3,2,1,0)],"gilt")
    for i in range(5):
        xx,yy,zz=grid[i][1]
        brush.jewel((xx,yy,zz-.010),(.007,.009,.023),"gilt")
    lily(brush,(x+side*.032,y+.003,top-drop*.43),(0,1,0),(0,0,1),width*.51,drop*.64)


def pennant(mesh, parent, pos, name, sign=1):
    pole=mesh.brush(parent)
    x,y,z=pos
    rod(pole,(x,y,z-.015),(x,y,z+.225),.012,"honey",6,.009)
    pole.jewel((x,y,z+.237),(.019,.019,.026),"gilt")
    mesh.bone(name,(x,y,z+.190),parent)
    cloth=mesh.brush(name)
    points=[(x,y,z+.201),(x+.017,y+sign*.068,z+.210),(x+.029,y+sign*.135,z+.187),
            (x+.020,y+sign*.115,z+.163),(x+.034,y+sign*.149,z+.139),
            (x+.015,y+sign*.066,z+.152),(x,y,z+.141)]
    order=[(0,1,5,6),(1,2,3,5),(5,3,4)]
    cloth.solid(points,order+[p[::-1] for p in order],"team")
    pin(cloth,x+.027,y+sign*.061,z+.183,.009)


def ram_carving(brush):
    # Oblong snout, flaring brows and pendent cheek plates in worn gunmetal.
    profile=[(-.420,.419,.077,.078),(-.479,.428,.103,.087),(-.551,.433,.101,.087),
             (-.617,.411,.072,.069),(-.666,.399,.059,.045)]
    rings=[]
    for y,z,w,h in profile:
        rings.append([(w*cos((i+.5)*tau/8),y,z+h*sin((i+.5)*tau/8)) for i in range(8)])
    brush.sections(rings,"wrought")
    for side in (-1,1):
        points=[(.046*side,-.492,.482),(.097*side,-.479,.525),(.138*side,-.498,.526),
                (.151*side,-.531,.493),(.142*side,-.534,.460),(.115*side,-.519,.455)]
        thread(brush,points,[.024,.031,.028,.023,.015,.006],"gilt",6)
        pin(brush,.088*side,-.572,.457,.015,"ink")
        pin(brush,.095*side,-.573,.460,.006,"ivory")
        brush.jewel((side*.030,-.665,.412),(.013,.006,.010),"ink")
        rod(brush,(side*.092,-.518,.443),(side*.079,-.585,.440),.009,"gilt",4,.004)
        brush.jewel((side*.093,-.554,.452),(.009,.029,.014),"gilt")
        brush.jewel((side*.098,-.559,.450),(.013,.011,.008),"ink")
        brush.jewel((side*.009,-.636,.441),(.012,.025,.004),"gilt")
    brush.jewel((0,-.552,.507),(.023,.038,.009),"gilt")


def roof_tiles(brush):
    # Thin scalloped plates follow the slope as on the blue wooden concept maquette.
    for side in (-1,1):
        def point(s,y,z=0):
            return (side*s,y,.854-.68*s+z)
        for row in range(3):
            a,b=row*.116,(row+1)*.116+.006
            for col in range(5):
                y=-.37+col*.165
                low,hi=y+.002,y+.164
                points=[point(a,low,.011*(2-row)),point(a,hi,.011*(2-row)),
                        point(b-.009,hi,.011*(2-row)),point(b,hi-.019,.011*(2-row)),
                        point(b,low+.015,.011*(2-row)),point(b-.009,low,.011*(2-row))]
                # The underlay closes all tile seams. Only the weather edge has thickness.
                ax=Vector((0,0,-.014))
                vertices=points+[Vector(points[j])+ax for j in (2,3,4,5)]
                brush.solid(vertices,[(0,1,2,3,4,5),(3,7,8,4)],
                            "shingle" if (col+row)%4 else "plum")
        for y in (-.38,.458):
            beam(brush,point(.004,y,.030),point(.367,y,.036),.032,.039,"trim")
            for t in (.22,.75):
                px,py,pz=point(.36*t,y-.012,.038)
                brush.jewel((px,py,pz),(.010,.006,.012),"gilt")
        roof=[point(0,-.375,-.025),point(0,.458,-.025),point(.354,.458,-.025),point(.354,-.375,-.025)]
        brush.plate(roof,(0,0,-.023),"darkwood")


def make_ram(mesh):
    carriage(mesh,.202,-.233,.292,.152)
    mesh.bone("Canopy",(0,.045,.325),"Chassis")
    roof=mesh.brush("Canopy")
    for side in (-1,1):
        for y in (-.274,.353):
            beam(roof,(side*.225,y+(.044 if y>0 else -.03),.190),(side*.180,y,.708),.066,.073,"oak")
        beam(roof,(side*.235,-.351,.595),(side*.235,.443,.595),.057,.072,"darkwood")
        hanging_standard(roof,side,side*.288,.045,.622,.398,.227)
    for y in (-.348,.421):
        beam(roof,(-.282,y,.620),(.282,y,.620),.047,.053,"oak")
        for side in (-1,1):
            rod(roof,(side*.236,y,.619),(0,y,.849),.023,"honey",4)
    roof_tiles(roof)
    roof.solid([(-.065,-.388,.807),(0,-.388,.843),(.065,-.388,.807),
                (.051,-.388,.738),(0,-.388,.697),(-.051,-.388,.738)],
               [(0,1,2,3,4,5)],"crest")
    beam(roof,(0,-.391,.868),(0,.477,.868),.042,.039,"gilt")
    pennant(mesh,"Canopy",(0,-.200,.882),"PennantFore")
    pennant(mesh,"Canopy",(0,.293,.882),"PennantAft")
    mesh.bone("Mask",(0,.012,.420),"Chassis")
    mask=mesh.brush("Mask")
    rod(mask,(0,.367,.418),(0,-.467,.418),.074,"oak",9,.086)
    for y in (-.414,-.264,.197,.321):
        rod(mask,(0,y-.017,.418),(0,y+.017,.418),.086,"wrought",9)
    ram_carving(mask)
    for y in (.18,-.21):
        for side in (-1,1):
            rod(roof,(side*.025,y,.669),(side*.063,y,.457),.012,"rope",5)


def make_mangonel(mesh):
    carriage(mesh,.192,-.319,.323,.156)
    base=mesh.brush("Chassis")
    for x in (-.102,0,.102):
        beam(base,(x,-.400,.191),(x,.412,.191),.096,.045,"oak" if x else "honey")
    mesh.bone("Crown",(0,.030,.223),"Chassis")
    crown=mesh.brush("Crown")
    for side in (-1,1):
        x=side*.175
        for y in (-.331,.331):
            beam(crown,(x,y,.215),(x,.032,.742),.076,.089,"oak")
            # Polished cuffs, inset dark paint and gilt pins break up the triangular frame.
            for t in (.12,.79):
                start=Vector((x,y,.215))
                end=Vector((x,.032,.742))
                beam(crown,start.lerp(end,t),start.lerp(end,t+.056),.083,.099,"wrought")
        beam(crown,(x,-.340,.260),(x,.351,.260),.057,.081,"trim")
        beam(crown,(x,-.160,.452),(x,.185,.452),.044,.059,"darkwood")
        hanging_standard(crown,side,x+side*.064,.029,.546,.191,.172)
        rod(crown,(side*.145,.032,.746),(side*.224,.032,.746),.070,"gilt",8)
        pin(crown,side*.232,.032,.746,.036,"wrought")
    mesh.bone("PaintedArm",(0,.032,.746),"Crown")
    arm=mesh.brush("PaintedArm")
    end_a=Vector((0,-.590,.572))
    end_b=Vector((0,.423,.854))
    beam(arm,end_a,end_b,.071,.076,"honey")
    for t in (.047,.12,.538,.68,.965):
        beam(arm,end_a.lerp(end_b,t-.020),end_a.lerp(end_b,t+.020),.082,.087,"gilt" if t not in (.12,.68) else "rope")
    mesh.bone("Reliquary",end_b,"PaintedArm")
    box=mesh.brush("Reliquary")
    for side in (-1,1):
        rod(box,(side*.045,.420,.854),(side*.090,.415,.728),.017,"wrought",5)
    box.loft([(0,.407,.473,.095,.088),(0,.407,.511,.137,.115),(0,.407,.681,.137,.111),
              (0,.407,.722,.100,.089)],"wrought",8)
    for z in (.502,.662):
        box.loft([(0,.407,z,.139,.116),(0,.407,z+.022,.139,.116)],"gilt",8,(False,False))
    for side in (-1,1):
        lily(box,(side*.128,.407,.593),(0,1,0),(0,0,1),.088,.095)
        for z in (.517,.676):
            for y in (.360,.449):
                pin(box,side*.129,y,z,.010)
    mesh.bone("Tassel",end_a,"PaintedArm")
    sling=mesh.brush("Tassel")
    for side in (-1,1):
        thread(sling,[(side*.012,-.586,.561),(side*.027,-.587,.500),(side*.051,-.573,.424),
                      (side*.067,-.568,.382)],[.010,.010,.009,.011],"rope")
    sling.loft([(0,-.565,.319,.032,.044),(0,-.566,.341,.071,.063),
                (0,-.568,.388,.076,.069)],"oxhide",8,(True,False))
    sling.loft([(0,-.568,.376,.075,.068),(0,-.568,.387,.079,.071)],"gilt",8,(False,False))
    sling.loft([(0,-.567,.353,.044,.039),(0,-.569,.382,.058,.054),
                (0,-.564,.415,.041,.035),(0,-.562,.425,.022,.018)],"stone",7)
    pennant(mesh,"Crown",(.176,.032,.735),"PennantFore")


def motion(rig, ram):
    scene=bpy.context.scene
    scene.render.fps=24
    rig.animation_data_create()
    wheel_names=[b.name for b in rig.pose.bones if b.name.startswith("Wheel")]
    flags=[b.name for b in rig.pose.bones if b.name.startswith("Pennant")]
    def start(name):
        rig.animation_data.action=None
        for bone in rig.pose.bones:
            bone.rotation_mode="XYZ"
            bone.matrix_basis=Matrix.Identity(4)
        action=bpy.data.actions.new(name)
        action.use_fake_user=True
        rig.animation_data.action=action
    def rotate(name,frame,x=0,y=0,z=0):
        bone=rig.pose.bones[name]
        bone.rotation_euler=tuple(radians(a) for a in (x,y,z))
        bone.keyframe_insert(data_path="rotation_euler",frame=frame,group=name)
    def move(name,frame,x=0,y=0,z=0):
        bone=rig.pose.bones[name]
        bone.location=(x,y,z)
        bone.keyframe_insert(data_path="location",frame=frame,group=name)
    def stretch(name,frame,x=1,y=1,z=1):
        bone=rig.pose.bones[name]
        bone.scale=(x,y,z)
        bone.keyframe_insert(data_path="scale",frame=frame,group=name)
    start("idle")
    for frame,f in ((1,0),(12,1),(24,-.42),(36,.68),(49,0)):
        for i,flag in enumerate(flags):
            rotate(flag,frame,4*f,(-1)**i*14*f,(-1)**i*9*f)
        if ram:
            move("Mask",frame,y=f*.012,z=f*.002)
        else:
            rotate("Tassel",frame,5*f,3.5*f)
            rotate("Reliquary",frame,-2.5*f)
    start("walk")
    for i in range(9):
        t=i*pi/4
        frame=1+3*i
        for name in wheel_names:
            rotate(name,frame,360*i/8)
        move("Chassis",frame,y=-.012*sin(t),z=.006*(1-cos(2*t)))
        for flag in flags:
            rotate(flag,frame,9+7*sin(t),3,13*sin(t))
        if ram:
            rotate("Canopy",frame,1.7*sin(2*t),1.4*sin(t))
            move("Mask",frame,y=.024*sin(t))
        else:
            rotate("Tassel",frame,12*sin(t),4*cos(t))
            rotate("Reliquary",frame,-5*sin(t))
    walk=rig.animation_data.action
    channels=walk.layers[0].strips[0].channelbag(rig.animation_data.action_slot)
    for curve in channels.fcurves:
        # glTF's LINEAR quaternion tracks choose the short arc through 180°.
        # Cubic Euler-to-quaternion tangents reverse a rolling wheel at that boundary.
        for point in curve.keyframe_points:
            point.interpolation="LINEAR"
    # The wheel silhouette is polygonal. Bake contact after setting the rolling
    # interpolation so the bake matches the rotations played by AnimationMixer.
    ground_fall(rig,25)
    if ram:
        start("attack")
        for frame,swing,lift,tilt in [(1,0,0,0),(8,.090,.019,1.3),(13,.109,.023,2.5),
                                      (16,-.125,.012,-3.6),(18,-.106,.010,1.6),(23,-.035,.003,-.8),(31,0,0,0)]:
            move("Mask",frame,y=swing,z=lift)
            rotate("Mask",frame,tilt)
            move("Chassis",frame,y=swing*.12)
            rotate("Canopy",frame,tilt*.56)
            for flag in flags:
                rotate(flag,frame,tilt*3,0,tilt*2)
    else:
        for clip in ("attack","fire"):
            start(clip)
            poses = [(1,0,0),(8,13,4),(15,20,7),(19,20,7),(23,-60,-25),
                     (26,-54,-41),(30,-38,-11),(38,-9,5),(44,0,0)]
            if clip=="fire":
                poses=[(1,0,0),(5,12,3),(9,-59,-25),(13,-54,-42),(18,-25,-6),(27,0,0)]
            for frame,arc,flutter in poses:
                rotate("PaintedArm",frame,arc)
                rotate("Tassel",frame,-arc+flutter)
                rotate("Reliquary",frame,-arc*.92)
                rotate("PennantFore",frame,-.24*arc,0,.36*arc)
        for name,factors in (("pack",[0,.12,.73,1,1]),("unpack",[1,.87,.31,0,0])):
            start(name)
            for frame,f in zip((1,7,17,26,31),factors):
                rotate("Crown",frame,10*f)
                stretch("Crown",frame,1,1-.22*f,1-.39*f)
                rotate("PaintedArm",frame,-24*f)
                rotate("Tassel",frame,49*f)
                rotate("Reliquary",frame,19*f)
                rotate("PennantFore",frame,56*f,4*f)
    start("death")
    for frame,f,bounce in ((1,0,0),(6,.09,0),(13,.44,.15),(19,.89,1),(23,1,.55),(28,.96,.75),(34,1,.76),(40,1,.76)):
        for name in wheel_names:
            side=1 if name.endswith("R") else -1
            rotate(name,frame,12*f,side*67*f)
        rotate("Chassis",frame,(5 if ram else 1.5)*bounce,(9 if ram else 2)*f)
        high="Canopy" if ram else "Crown"
        rotate(high,frame,(14 if ram else 4)*f,(-23 if ram else 12)*f)
        stretch(high,frame,1,1,1-(.51 if ram else .59)*f)
        move(high,frame,x=.037*f,z=-(.060 if ram else .030)*f)
        for flag in flags:
            rotate(flag,frame,32*f,46*f)
        if ram:
            rotate("Mask",frame,19*f,7*f)
            move("Mask",frame,y=-.082*f,z=-.11*f)
        else:
            rotate("PaintedArm",frame,-14*f)
            rotate("Tassel",frame,45*f)
            rotate("Reliquary",frame,21*f)
    ground_fall(rig,40)
    rig.animation_data.action=None
    for bone in rig.pose.bones:
        bone.matrix_basis=Matrix.Identity(4)
    scene.frame_set(1)


def build(name, create, animate, budget, outdir):
    reset_scene()
    mesh=UnitMesh(name)
    mesh.palette=palette()
    create(mesh)
    rig=mesh.assemble()
    obj=next(child for child in rig.children if child.type=="MESH")
    finish_surface(obj,mesh.face_materials)
    animate(rig)
    obj.data.calc_loop_triangles()
    tris=len(obj.data.loop_triangles)
    if tris > budget:
        raise ValueError(f"{name} exceeds siege art budget: {tris} / {budget}")
    export_glb(str(outdir/(name+".glb")),rigid_parts=True,export_animation_mode="ACTIONS",
               export_skins=True,export_force_sampling=False,export_vertex_color="MATERIAL")
    print(f"[blender-gen] {name}: {tris} triangles")


if __name__=="__main__":
    from imperial_siege import make_trebuchet
    from imperial_siege_motion import animate_trebuchet

    directory, only = generator_args()
    recipes = (
        ("battering_ram", make_ram, partial(motion, ram=True), 2000),
        ("mangonel", make_mangonel, partial(motion, ram=False), 2000),
        ("trebuchet", make_trebuchet, animate_trebuchet, 2400),
    )
    for name, create, animate, budget in selected_assets(recipes, only):
        build(name, create, animate, budget, directory)
