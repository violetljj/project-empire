"""The Aegis infirmary's crossbar banner, strapped wound-dressing case and stoneware flask."""

from math import cos, sin, tau

import bpy
from mathutils import Vector

from heraldry import TEAM_MATERIAL
from task264_medic_gear import HAND, POCKET_MOUTH, cut_panel, equipment_chart
from unit_mesh import UnitMesh
from villagers.body import shell
from villagers.textiles import assign_atlas, make_atlas


def infirmary_banner(kit, charts):
    staff = kit.brush("WorkTool")
    width = Vector((-.859,-.512,0)).normalized()
    facing = Vector((-width.y,width.x,0))
    up = Vector((.067,.016,1)).normalized()
    heel, crown = HAND-.815*up, HAND+1.417*up
    # A turned stave; the cast finial is a rounded bud, not a spear point.
    staff.rod(heel,crown,.034,.031,"ash",10)
    staff.rod(heel,heel+.051*up,.033,.036,"steel",10)
    staff.rod(HAND-.066*up,HAND+.096*up,.035,.034,"hide",10,(False,False))
    for z in (-.061,.084):
        center = HAND+up*z
        staff.rod(center,center+.013*up,.035,.035,"linen_edge",10,(False,False))
    # The off-centre hanging bar carries the fly clear of the bearer's hood.
    # It also leaves the slender stave distinct from the cloak at field size.
    bar = crown-.067*up+.080*width
    span = .304
    staff.rod(bar-span*width,bar+span*width,.020,.020,"ash",8)
    for sign in (-1,1):
        end = bar+sign*span*width
        staff.rod(end,end+sign*.020*width,.027,.016,"fitting",8)
    staff.rod(crown-.078*up,crown-.021*up,.040,.033,"fitting",10)
    staff.loft([(crown.x,crown.y,crown.z-.031,.021,.021),
                (crown.x,crown.y,crown.z-.010,.038,.038),
                (crown.x,crown.y,crown.z+.017,.035,.035),
                (crown.x,crown.y,crown.z+.039,.013,.013)],"fitting",10)

    # The central notch is cut from a pair of square tails. The wide cross is
    # sewn into both faces, sharing every fold with the field rather than floating.
    us = (0,.075,.238,.398,.5,.602,.762,.925,1)
    vs = (0,.12,.213,.414,.584,.817,1)
    columns = len(us)
    swatches = []
    vertices = []
    for v in vs:
        for u in us:
            notch = .105*max(0,1-abs((u-.5)/.102))
            bottom = -.613+.010*cos(tau*u)
            altitude = bottom*(1-v)-.024*v+notch*max(0,1-v/.213)**2
            fold = .013*sin(2.65*tau*u+.9*v)+.008*sin(1.5*tau*u-.65*v)
            vertices.append(bar+(u-.5)*.541*width+altitude*up+(.035+fold)*facing)
    count = len(vertices)
    vertices += [p-.007*facing for p in vertices]
    faces = []
    for j in range(len(vs)-1):
        for i in range(columns-1):
            k = j*columns+i
            u,v = (us[i]+us[i+1])*.5,(vs[j]+vs[j+1])*.5
            cross = .398<u<.602 and .213<v<.817 or .238<u<.762 and .414<v<.584
            swatch = "hood" if cross else "team"
            face = (k,k+1,k+columns+1,k+columns)
            faces.extend((tuple(reversed(face)),tuple(n+count for n in face)))
            swatches.extend((swatch,swatch))
    border = [*range(columns),*(j*columns+columns-1 for j in range(1,len(vs))),
              *range(count-2,count-columns-1,-1),*(j*columns for j in range(len(vs)-2,0,-1))]
    for a,b in zip(border,border[1:]+border[:1],strict=True):
        faces.append((b,b+count,a+count,a))
        swatches.append("linen_edge")
    start = cut_panel(staff,vertices,faces,"team")
    kit.face_materials[-len(faces):] = swatches
    for i in range(2*count):
        col,row = i%columns,(i%count)//columns
        charts[start+i] = (.025+.95*us[col],.025+.95*vs[row])
    for u in (-.215,0,.215):
        hanger = bar+u*width
        staff.rod(hanger+.023*up,hanger-.048*up+.028*facing,.012,.014,"belt",6)


def infirmary_case(kit):
    bag = kit.brush("Spine")
    across = Vector((.52,.854,0)).normalized()
    front = Vector((across.y,-across.x,0))
    up = Vector((0,0,1))
    mouth = POCKET_MOUTH

    def local(x,y,z):
        return mouth+across*x+front*y+up*z

    corners = ((-.91,-1),(.91,-1),(1,-.58),(1,.66),(.84,1),(-.86,1),(-1,.67),(-1,-.63))
    layers = [[local(x*w,y*d,z) for x,y in corners] for w,d,z in
              ((.116,.063,-.262),(.142,.082,-.239),(.154,.085,-.072),(.146,.076,-.006))]
    bag.sections(layers,"hide")
    bag.sections([layers[-1],[local(x*.143,y*.077,.010) for x,y in corners]],"belt",(False,False))
    # Dressed linen showing at the lip makes this immediately different from a cartridge pouch.
    flap = [local(-.124,.071,-.010),local(.127,.071,-.010),local(.124,.094,-.105),
            local(.077,.099,-.140),local(-.067,.099,-.147),local(-.131,.092,-.107)]
    bag.plate(flap,.009*front,"boot_edge")
    for x in (-.090,.093):
        bag.plate([local(x-.011,.098,-.070),local(x+.011,.098,-.070),
                   local(x+.011,.093,-.178),local(x-.011,.093,-.178)],.008*front,"belt")
        bag.jewel(local(x,.103,-.119),(.014,.012,.016),"fitting")
    roll_axis = (.82*front+.39*across+.22*up).normalized()
    for x,z,r,length in ((-.057,.040,.042,.162),(.059,.037,.045,.153)):
        mid = local(x,-.003,z)
        a,b = mid-roll_axis*length*.5,mid+roll_axis*length*.5
        bag.rod(a,b,r*.94,r,"hood",11)
        bag.rod(a.lerp(b,.34),a.lerp(b,.51),r+.003,r+.002,"apron",10,(False,False))
        bag.rod(b,b+.003*roll_axis,r*.61,r*.61,"apron",10,(False,True))
        bag.rod(b+.003*roll_axis,b+.004*roll_axis,r*.28,r*.28,"hood_lining",9,(False,True))

    # A stoppered stoneware flask strapped to the opposite hip has a shoulder,
    # a short neck and a cork rather than the profile of a scabbard.
    x,y = -.215,-.086
    bag.loft([(x,y,.805,.040,.041),(x,y,.837,.066,.061),(x,y,.953,.060,.054),
              (x,y,.979,.033,.032),(x,y,.998,.025,.026)],"hood_lining",9)
    bag.loft([(x,y,.858,.067,.062),(x,y,.882,.066,.062)],"belt",9,(False,False))
    bag.loft([(x,y,.988,.031,.031),(x,y,1.004,.032,.032)],"fitting",9,(False,False))
    bag.loft([(x,y,1.002,.023,.023),(x,y,1.025,.025,.024)],"ash",8)
    for x,y in ((.172,-.112),(-.175,-.070)):
        bag.plate([(x-.016,y,1.070),(x+.017,y,1.070),(x+.026,y-.026,.952),
                   (x-.010,y-.028,.952)],(0,.008,0),"belt")


def gear(rig):
    kit = UnitMesh("Aegis infirmary accoutrements")
    charts = {}
    infirmary_banner(kit,charts)
    infirmary_case(kit)
    obj = shell(kit.name,kit.vertices,kit.faces)
    for bone,ids in kit.groups.items():
        obj.vertex_groups.new(name=bone).add(ids,1.0,"REPLACE")
    material,cells = make_atlas(kit.name,set(kit.face_materials)-{"team"})
    obj.data.materials.append(material)
    obj.data.materials.append(bpy.data.materials[TEAM_MATERIAL])
    cells["team"] = (0,0,1)
    uv = [[charts[i] for i in face] if tag=="team" else equipment_chart(face,kit.vertices)
          for face,tag in zip(kit.faces,kit.face_materials,strict=True)]
    assign_atlas(obj,kit.face_materials,uv,None,cells)
    for polygon,tag in zip(obj.data.polygons,kit.face_materials,strict=True):
        if tag=="team":
            polygon.material_index = 1
    obj.data.set_sharp_from_angle(angle=.85)
    return [obj]
