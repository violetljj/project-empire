"""National court and devotional habits fitted to the anatomical villager base."""
from math import cos, pi, sin, tau
import bpy
from mathutils import Vector

from task269_b4 import build, finish_kit
from unit_mesh import UnitMesh
from villagers.aegis_infantry import wardrobe, use_team_material
from villagers.aegis_infantry_gear import palm
from villagers.body import head_proportions, merge, shell, transfer_weights
from villagers.mounted_workwear import reduce
from villagers.textiles import assign_atlas, make_atlas
from villagers.workwear import exposed_skin
from villagers.workwear_parts import surface_tree

SPEED = {"monk":1.44,"king":2.90}


def textile(name,rows,tag,material,rig,bone_at):
    cols = len(rows[0])
    vertices = [Vector(p) for row in rows for p in row]
    faces = [(r*cols+j,r*cols+j+1,(r+1)*cols+j+1,(r+1)*cols+j)
             for r in range(len(rows)-1) for j in range(cols-1)]
    # The front and lining sit on different physical surfaces: both remain visible
    # after material atlasing without relying on a double-sided render flag.
    inner = [p+Vector((-.011*p.x,-.010*(1 if p.y>.04 else -1),0)) for p in vertices]
    n = len(vertices)
    border = [*range(cols),*(r*cols+cols-1 for r in range(1,len(rows))),
              *range(n-2,n-cols-1,-1),*(r*cols for r in range(len(rows)-2,0,-1))]
    sides = [(a,b,b+n,a+n) for a,b in zip(border,border[1:]+border[:1])]
    faces = [*faces,*[tuple(i+n for i in reversed(f)) for f in faces],*sides]
    obj = shell(name,[*vertices,*inner],faces)
    for v in obj.data.vertices:
        name = bone_at(v.co)
        group = obj.vertex_groups.get(name) or obj.vertex_groups.new(name=name)
        group.add([v.index],1.,"REPLACE")
    surface,cells = material
    obj.data.materials.append(surface)
    assign_atlas(obj,[tag]*len(faces),None,"skirt",cells,[v.co for v in obj.data.vertices])
    obj.parent = rig
    return obj


def ceremonial_rod(kit,rig,east,king):
    hand = kit.brush("Hand.R")
    grip = palm("R")
    rig["right_grip_point"] = tuple(grip)
    axis = Vector((-.07,-.10,1)).normalized()
    low,cap = grip-(.15 if king else .43)*axis,grip+(.44 if king else .64)*axis
    hand.rod(low,cap,.022 if king else .017,.018,"ash",8)
    hand.rod(grip-.044*axis,grip+.061*axis,.024,.024,"hide",8,(False,False))
    hand.rod(cap-.047*axis,cap+.009*axis,.022,.028,"fitting",8)
    if king:
        hand.jewel(cap+.045*axis,(.056,.041,.061) if east else (.051,.048,.049),"fitting")
        hand.jewel(cap+.090*axis,(.019,.019,.035),"edge")
    else:
        # An open ring finial to distinguish it from a weapon, visible above the hood.
        for j in range(8):
            def point(k):
                a = tau*k/8
                return cap+Vector((.052*sin(a),.013*sin(a),.054*(1-cos(a))))
            hand.rod(point(j),point(j+1),.011,.011,"ash" if east else "fitting",5,(False,False))


def coronet(kit,east):
    head = kit.brush("Head")
    count = 20 if east else 24
    for z,step,radius in ((1.754,.032,.117),(1.751,.009,.12)):
        loops = []
        for k in (0,1):
            points=[]
            for j in range(count):
                a=tau*j/count
                peak = (.035 if east else .045) if j%4 in (0,1) else (.009 if j%2==0 else 0)
                points.append((radius*cos(a),.022+(radius+.012)*sin(a),
                               z+.008*sin(a)+(step+(peak if step>.01 else 0))*k))
            loops.append(points)
        head.sections(loops,"fitting",(False,False))
        if step>.01:
            inner=[Vector((.93*x,.022+.93*(y-.022),h-.003)) for x,y,h in loops[-1]]
            head.sections((loops[-1],inner,[(x,y,h-.022) for x,y,h in inner]),"fitting",(False,False))
    for j in range(5 if east else 6):
        a = tau*j/(5 if east else 6)-pi/2
        head.jewel((.122*cos(a),.022+.136*sin(a),1.777+.008*sin(a)),(.012,.011,.016),"steel")


def stitched_surface(objects,front):
    trees=[surface_tree(o) for o in objects]
    direction=1 if front else -1
    def point(x,z):
        origin=Vector((x,-direction*.6,z))
        ray=Vector((0,direction,0))
        hits=[p for tree in trees if (p:=tree.ray_cast(origin,ray,1.2)[0]) is not None]
        if not hits:
            raise ValueError(f"No garment beneath heraldic stitch at {x},{z}")
        return min(hits,key=lambda p:(p-origin).length_squared)-ray*.006
    return point


def pinned_cape(kit,east,king,front):
    brush = kit.brush("Chest")
    for side in (-1,1):
        brush.jewel((side*.115,-.112,1.458),(.023,.010,.022),"fitting")
    if king:
        # Embroidered badge on the near-facing breast, repeated at full size on the cape.
        if east:
            for z in (1.362,1.301):
                pts=[(-.072,z-.01),(0,z+.045),(.072,z-.01),(.068,z-.030),(0,z+.023),(-.068,z-.030)]
                brush.plate([front(x,h) for x,h in pts],(0,-.005,0),"linen_edge")
        else:
            for x0,x1,z0,z1 in ((-.013,.013,1.244,1.409),(-.063,.063,1.339,1.367)):
                brush.plate([front(x,z) for x,z in ((x0,z0),(x1,z0),(x1,z1),(x0,z1))],
                            (0,-.005,0),"linen_edge")
        # Gold shoulder chain; the garment's principal heraldry is on the back.
        for j in range(8):
            t=j/7
            p=(-.109+.218*t,-.124-.043*sin(pi*t),1.457-.051*sin(pi*t))
            brush.jewel(p,(.018,.008,.010),"fitting")


def mantle_badges(mantle,east,rig):
    """Stitch the three emblems to the actual curved mantle, sharing its barycentric skin."""
    mesh = mantle.data
    width = 19
    def place(col,z):
        c = min(width-2,max(0,int(col)))
        t=col-c
        row=[mesh.vertices[r*width+c].co.lerp(mesh.vertices[r*width+c+1].co,t) for r in range(7)]
        r=next(i for i in range(6) if row[i].z>=z>=row[i+1].z)
        point=row[r].lerp(row[r+1],(row[r].z-z)/(row[r].z-row[r+1].z))
        outward=Vector((point.x,point.y-.055,0)).normalized()
        return point+.009*outward,outward
    points,faces=[],[]
    def ribbon(c,h,w,height,top,bottom):
        first=len(points)
        count=9
        for i in range(count):
            x=-1+2*i/(count-1)
            for y in (bottom(x),top(x)):
                points.append(place(c+x*w,h+y*height)[0])
        for i in range(count-1):
            f=(first+2*i,first+2*i+1,first+2*i+3,first+2*i+2)
            a,b,d=(points[j] for j in f[:3])
            normal=(b-a).cross(d-a)
            _,outward=place(c,h)
            faces.append(f if normal.dot(outward)>0 else tuple(reversed(f)))
    # Rear field below the mantle collar, plus the two front-facing lower panels.
    # Split each curved stroke into eight spans so it does not cut through the wool.
    for c,z,w,height in ((9,1.045,1.32,.13),(1.48,.835,.98,.093),(16.52,.835,.98,.093)):
        if east:
            for offset in (.22,-.50):
                ribbon(c,z,w,height,lambda x,o=offset:o+.69-.71*abs(x),
                       lambda x,o=offset:o+.30-.71*abs(x))
        else:
            ribbon(c,z,w*.22,height,lambda x:1,lambda x:-1)
            ribbon(c,z,w,height,lambda x:.47,lambda x:.13)
    obj=shell("Ivory national needlework on three mantle panels",points,faces)
    mat,cells=make_atlas("Pale embroidery in relief",["hood"])
    obj.data.materials.append(mat)
    assign_atlas(obj,["hood"]*len(faces),None,"gear",cells,[v.co for v in obj.data.vertices])
    transfer_weights(mantle,obj)
    obj.parent=rig
    return obj


def habit(identity,base,rig,scratch):
    east,king = identity.endswith("steppe_nomad"), "_king_" in identity
    rig.data.pose_position="REST"
    for vertex in base.data.vertices:
        vertex.co = head_proportions(vertex.co)
    base.data.update()
    hat = "01 Cap" if east else "01 Hood"
    sections = (hat,"02 Mantle","03 Tunic","05 Belt and pouch","06 Boots")
    source = "steppe" if east else "aegis"
    parts = wardrobe(source+"-villager-workwear.blend",sections,rig)
    pieces = [o for group in parts.values() for o in group]
    skin = exposed_skin(base,steppe=east)
    skin.parent=rig
    if not any(m.type=="ARMATURE" for m in skin.modifiers):
        skin.modifiers.new("Human skin","ARMATURE").object=rig
    bpy.data.objects.remove(base,do_unlink=True)
    # Retain the original village cap/cowl, fitted tunic, trousers, boots and belt.
    # Lengthen the underlying skirt on its actual thigh weights, not a rigid cone.
    coat = max((o for o in parts["03 Tunic"] if "sleeve" not in o.name and "leg" not in o.name),
               key=lambda o: max(v.co.z for v in o.data.vertices)-min(v.co.z for v in o.data.vertices))
    home_cloth = make_atlas("Undyed oat felt" if east else "Warm, unbleached habit",["felt" if east else "linen"])[0]
    original_team = next(mat for o in pieces for mat in o.data.materials if mat.name.startswith("MAT_TEAM_COLOR"))
    for o in pieces:
        for i,m in enumerate(list(o.data.materials)):
            if m.name.startswith("MAT_TEAM_COLOR"):
                o.data.materials[i]=home_cloth
    for v in coat.data.vertices:
        if v.co.z<1.037:
            t = min(1.,(1.037-v.co.z)/.46)
            v.co.z -= (.21 if king else .235)*t
            v.co.x *= 1+.072*t
            v.co.y = .023+(v.co.y-.023)*(1+.075*t)
    coat.data.update()
    # Deploy team-colour on the woven stole and the returning hood edge, or the
    # broad royal mantle. The rest of the village cloth is deliberately neutral.
    tag = "team"
    dye,cells = make_atlas("Court dye swatch",["team"])
    dye.name = "Ceremonial dye reference"
    original_team.name="Unused workwear colour"
    dye.name = "MAT_TEAM_COLOR"
    for hood in parts[hat]:
        if king:
            continue
        i = len(hood.data.materials)
        hood.data.materials.append(dye)
        for f in hood.data.polygons:
            x,y,z=f.center
            if ((east and z<1.70) or (not east and y < -.055 and abs(x)>.069)):
                f.material_index=i
    extras=[]
    if east:
        # Continue the original felt cap below the nape, leaving the face open.
        # A turned, dyed lower edge distinguishes the monk's hood from a wool hat.
        rows = []
        for t in (0,.20,.66,1.):
            row=[]
            for j in range(15):
                a = pi*.78*(1-2*j/14)
                lower = 1.484+.032*abs(sin(a))
                z = (1.692-.023*abs(sin(a)))*(1-t)+lower*t
                row.append(((.104+.026*t)*sin(a),.024+(.113+.026*t)*cos(a),z))
            rows.append(row)
        tagname = "felt"
        lining = textile("Felt cap  -  nape curtain",rows,tagname,make_atlas("Oat wool nape",[tagname]),rig,lambda p:"Head")
        if not king:
            layer=len(lining.data.materials)
            lining.data.materials.append(dye)
            for f in lining.data.polygons:
                x,y,z = f.center
                if z<1.530 or (abs(x)>.084 and y<-.023):
                    f.material_index=layer
        extras.append(lining)

    def drape_bone(p):
        if p.z>1.20: return "Chest"
        if p.z>.96: return "Spine"
        return "Thigh.L" if p.x>0 else "Thigh.R"
    if king:
        rows=[]
        for z,rx,ry,cy in ((1.514,.135,.123,.027),(1.445,.244,.150,.031),(1.365,.286,.183,.039),
                             (1.166,.296,.193,.048),(.947,.308,.206,.062),(.687,.333,.226,.079),(.453,.351,.243,.094)):
            row=[]
            for j in range(19):
                a=pi*.84*(1-2*j/18)
                fold=.012*cos(7*a)*(1.52-z)
                row.append(((rx+fold)*sin(a),cy+(ry+fold)*cos(a),z+.047*(1-cos(a))*(1.52-z)))
            rows.append(row)
        mantle = textile("Royal mantle · faced and lined",rows,tag,(dye,cells),rig,drape_bone)
        extras.append(mantle)
    else:
        # Each band follows the garment from the nape over the shoulder, splitting
        # at the waist. The lower ends follow separate thighs through the stride.
        for side in (-1,1):
            rows=[]
            for z,y,x,w in ((1.401,.169,.092,.050),(1.489,.091,.119,.051),(1.515,.012,.123,.054),
                            (1.474,-.090,.119,.053),(1.382,-.153,.116,.051),(1.234,-.173,.102,.054),
                            (1.055,-.165,.099,.047),(.886,-.191,.106,.054),(.704,-.203,.122,.058),
                            (.568,-.217,.129,.063)):
                rows.append([(side*x+dx,y-.005*(1-abs(dx)/w),z) for dx in (-w*1.43,0,w*1.43)])
            extras.append(textile("Handwoven devotional stole",rows,tag,(dye,cells),rig,drape_bone))
    kit=UnitMesh("National court metalwork" if king else "Pilgrim's ringed staff")
    ceremonial_rod(kit,rig,east,king)
    pinned_cape(kit,east,king,stitched_surface([coat,*parts["02 Mantle"]],True) if king else None)
    if king:
        coronet(kit,east)
        embroidery = mantle_badges(mantle,east,rig)
        extras.append(embroidery)
    old_kit=finish_kit(kit,rig)
    extras.append(old_kit)
    # Budget only the source garment's obscured dense folds, not face or hands.
    for o in [*pieces,skin,*extras]:
        o.data.calc_loop_triangles()
    settled = sum(len(o.data.loop_triangles) for o in [skin,*extras])
    counts = [len(o.data.loop_triangles) for o in pieces]
    factor = min(1.,(5850-settled)/sum(counts))
    for o,count in zip(pieces,counts):
        reduce(o,max(10,int(count*factor)))
    if king:
        from task269_b6_motion import fit_royal_cloth
        from task271_royal import dress as national_regalia
        ornament=national_regalia(rig,coat,mantle,embroidery,old_kit,east)
        extras.extend(ornament)
        for item in [*pieces,*extras,skin]:
            item.data.calc_loop_triangles()
        dressed=sum(len(item.data.loop_triangles) for item in [*pieces,*extras])
        reduce(skin, min(len(skin.data.loop_triangles), 5940-dressed))
        ground = min(v.co.z for o in pieces for v in o.data.vertices)
        fit_royal_cloth(rig,coat,mantle,embroidery,ground)
        if not east:
            for side in ("L","R"):
                ornament[1].vertex_groups["Thigh."+side].name="RoyalMantle."+side
    model=merge([*pieces,*extras,skin])
    use_team_material(model)
    return model


def build_unit(identity,raw_dir,threads=2):
    role = "king" if "_king_" in identity else "monk"
    raw=build(identity,raw_dir,threads,habit,SPEED[role],role)
    if role=="king":
        from task271_foot_source import archived, copy_actions
        copy_actions(raw,archived(identity,raw_dir),replace={"death"})
    return raw
