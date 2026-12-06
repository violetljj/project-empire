"""Aegis mounted scout: chestnut courser, open kettle hat and a cross riding coat."""
import argparse
from math import cos, radians, sin
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures, verify_glb
from heraldry import TEAM_MATERIAL
from mesh import UV_SURFACE, activate, plain, tube
from task269_scout import CLIPS, rein_uv, scout_seat, seat_hock_weights
from task269_militia import strip_belt_lining
import task269_scout_motion
from unit_mesh import UnitMesh
from villagers import mounted_workwear as mount
from villagers import aegis_infantry as tailoring
from villagers.aegis_infantry_gear import war_hat
from villagers.body import head_proportions, merge, shell, transfer_weights
from villagers.mounted_workwear_tack import (
    OPEN, blanket, fit_saddle, leather_head, measure_boots, palm, solid_parts, strap,
)
from villagers.soldier_workwear import exposed_skin
from villagers.textiles import make_atlas
from villagers.workwear_parts import surface_tree

ID="v2_scout_cavalry_west_europe"
SPEED=2.90  # 145 millitiles/tick, no Steppe civilization bonus.
SCRATCH=HERE.parents[3]/"tmp/task-269/counterparts/scout"
BACK_HEIGHT=.5130774  # Top of the accepted steppe scout's horse at the saddle station.


def badge(name,patches,material,cloth):
    """Fit a cross to a curved coat or saddle panel, preserving the underlying skin."""
    points,faces,coords=[],[],[]
    for origin,horizontal,vertical,hit_point,width,height,bar in patches:
        # Three columns wrap around the crest of the chest; each horizontal arm
        # shares edges with the vertical stem rather than coplanar faces.
        xx=(-width,-bar,0,bar,width)
        zz=(-height,-bar,bar,height)
        used={}
        for row in range(3):
            for col in range(4):
                if row!=1 and col in (0,3):
                    continue
                face=[]
                for a,b in ((col,row),(col+1,row),(col+1,row+1),(col,row+1)):
                    if (a,b) not in used:
                        used[a,b]=len(points)
                        points.append(hit_point(origin+xx[a]*horizontal+zz[b]*vertical))
                        coords.append((.05+.90*a/4,.05+.90*b/3))
                    face.append(used[a,b])
                faces.append(face)
    obj=shell(name,points,faces)
    obj.data.materials.append(material)
    uv=obj.data.uv_layers.new(name=UV_SURFACE)
    for loop in obj.data.loops:
        uv.data[loop.index].uv=coords[loop.vertex_index]
    transfer_weights(cloth,obj)
    return obj


def surcoat_cross(coat,ivory):
    tree=surface_tree(coat)
    patches=[]
    # Both the advancing and returning scout show a high, broad four-arm cross.
    for degree in (34,204):
        angle=radians(degree)
        normal=Vector((sin(angle),-cos(angle),0))
        across=Vector((cos(angle),sin(angle),0))
        def hit(p,n=normal):
            q,face_normal,_,_=tree.ray_cast(p+.5*n,-n,1)
            return q+.011*face_normal
        patches.append((Vector((0,.025,1.365 if degree==34 else 1.346)),across,Vector((0,0,1)),
                        hit,.089 if degree==34 else .114,.088 if degree==34 else .134,.029))
    return badge("Aegis · ivory pilgrim crosses",patches,ivory,coat)


def outfit(human,dye,ivory):
    def chosen(n):
        return n.startswith(("Surcoat · slit","Surcoat · cinched","Gambeson · sewn padded body",
                             "Gambeson · L sleeve","Gambeson · R sleeve")) or (
            n.startswith("Trousers ·") and "tapered leg" in n)
    clothes=mount.append_objects("desktop/soldier-workwear.blend",chosen)
    clothes+=mount.append_objects("desktop/aegis-villager-workwear.blend",lambda n:n.startswith("Boot ·"))
    jacket=next(p for p in clothes if "padded body" in p.name)
    sleeves=[p for p in clothes if p.name.startswith("Gambeson") and p!=jacket]
    coat=next(p for p in clothes if p.name.startswith("Surcoat · slit"))
    donor,chest,neck,rib=tailoring.donor_stations(human,human.parent)
    tailoring.seat_sleeves(human.parent,donor,rib,sleeves,[])
    tailoring.seat_coat(coat,donor,chest,neck,[jacket,*sleeves])
    # The saddle cover has a different atlas layout from the original wardrobe.
    # Do not let its library-generated shader replace the hose, belt and quilt.
    for mat in coat.data.materials:
        if mat.name=="Soldier fitted cloth and iron":
            mat.name="Scout's fitted hose and quilt"
    for part in clothes:
        mount.detach(part)
        if part.name.startswith("Surcoat · slit"):
            mount.trim_faces(coat,lambda p:p.z>.776)
            mount.reduce(coat,455)
            coat.data.materials.append(dye)
            for poly in coat.data.polygons:
                poly.material_index=coat.data.materials.find(dye.name)
        elif part.name.startswith("Trousers"):
            mount.trim_faces(part,lambda p:.255<p.z<.875)
            mount.reduce(part,147)
        elif part.name.startswith("Boot"):
            mount.reduce(part,151)
        elif part==jacket:
            # Only the collar and armholes show the padded under-tunic. Leave
            # generous seam allowances where those edges flex with the rider.
            mount.trim_faces(part,lambda p:p.z>1.38 or (p.z>1.23 and abs(p.x)>.125))
            mount.reduce(part,122)
        elif "waist strap" in part.name:
            strip_belt_lining(part)
            mount.reduce(part,55)
        else:
            mount.reduce(part,176 if part.name.startswith("Gambeson") else 80)
        if part in sleeves:
            # The short sleeve of the livery continues over the quilt, leaving
            # the elbow and forearm undyed. Use the existing fitted geometry.
            side="L" if "L sleeve" in part.name else "R"
            shoulder=human.parent.data.bones["Arm."+side].head_local
            elbow=human.parent.data.bones["Fore."+side].head_local
            along=elbow-shoulder
            part.data.materials.append(dye)
            dyed=part.data.materials.find(dye.name)
            for f in part.data.polygons:
                if (f.center-shoulder).dot(along)<.57*along.length_squared:
                    f.material_index=dyed
    for v in human.data.vertices:
        v.co=head_proportions(v.co)
    human.data.update()
    skin=exposed_skin(human)
    mount.detach(skin)
    # The dome fully encloses the scalp; preserve the whole face, nape and hands.
    mount.trim_faces(skin,lambda p:p.z<1.709 or p.y<-.061)
    mount.reduce(skin,650)
    return [*clothes,skin,surcoat_cross(coat,ivory)]


def chestnut():
    horse,bind,point=mount.load_horse(True)
    saddle,_=fit_saddle(horse,bind)
    scale=BACK_HEIGHT/(saddle.z-.025)
    horse.data.transform(Matrix.Scale(scale,4))
    horse.data.update()
    bind={name:(p*scale,parent) for name,(p,parent) in bind.items()}
    # Repair the same sharp hock points as on the accepted scout. Apply the fit
    # in the donor pony's measurement frame, then return to this leaner build.
    target_scale=.538*scale
    def pony_point(p):
        x,y,z=p/target_scale
        return Vector((.522*1.14*x,.522*.95*y,.522*(z-.10*min(z,.86))))
    old=[v.co.copy() for v in horse.data.vertices]
    for v,p in zip(horse.data.vertices,old):
        v.co=pony_point(p)
    seat_hock_weights(horse)
    for v,p in zip(horse.data.vertices,old):
        v.co=p
    horse.data.update()
    return horse,bind,lambda p:point(p)*scale


def inlaid_saddle_crosses(rug,ivory):
    """Cut and dye the actual outside panels, not a separate planar overlay."""
    rug.data.materials.append(ivory)
    slot=rug.data.materials.find(ivory.name)
    edit=bmesh.new()
    edit.from_mesh(rug.data)
    bmesh.ops.triangulate(edit,faces=list(edit.faces))
    # The quarters are not quite symmetric on the authored horse. On each
    # flank the cross is cut in the same vertical plane as the hanging cloth.
    y,z=.207,.422
    width,height,bar=.048,.043,.012
    def panel(f):
        return abs(f.calc_center_median().x)>.066 and abs(f.normal.x)>.2
    for axis,middle,extent,other,other_mid,other_extent in (
        (1,y,width,2,z,height),(2,z,height,1,y,width)):
        normal=Vector((0,1,0) if axis==1 else (0,0,1))
        for distance in (-extent,-bar,bar,extent):
            level=middle+distance
            zone=[]
            # Outer edges terminate at the ends of the crossbars. Keeping the
            # cut local preserves the original saddle cloth away from the crest.
            limit=bar if abs(distance)==extent else other_extent
            for f in edit.faces:
                if not panel(f):continue
                line=[v.co[axis] for v in f.verts]
                span=[v.co[other]-other_mid for v in f.verts]
                if min(line)<level<max(line) and min(span)<limit and max(span)>-limit:
                    zone.append(f)
            if zone:
                geom={e for f in zone for e in f.edges}|{v for f in zone for v in f.verts}
                bmesh.ops.bisect_plane(edit,geom=[*zone,*geom],plane_co=normal*level,
                                       plane_no=normal,dist=.0000002)
    for f in edit.faces:
        if not panel(f):continue
        p=f.calc_center_median()
        a,b=abs(p.y-y),abs(p.z-z)
        if (a<=width and b<=bar) or (a<=bar and b<=height):
            f.material_index=slot
    edit.to_mesh(rug.data)
    edit.free()
    rug.data.update()


def saddlecloth(horse,dye,ivory):
    rug=blanket(horse,False)
    rug.name="Aegis · squared scout saddle pad"
    # Let the outside panels hang behind the rider's calf, well clear of the foreleg.
    body=surface_tree(horse)
    for v in rug.data.vertices:
        x,y,z=v.co
        edge=max(0,min(1,(abs(x)-.065)/.06))
        along=max(0,min(1,(y+.10)/.30))
        v.co.y+=edge*(-.020+.155*along)
        v.co.z-=edge*(.085+.018*along)
        v.co.x+=edge*(.006 if x>0 else -.006)
        if abs(x)>.065:
            side=1 if x>0 else -1
            hit=body.ray_cast(Vector((side*.4,v.co.y,v.co.z)),Vector((-side,0,0)),.4)[0]
            if hit is not None:
                v.co.x=side*max(abs(v.co.x),abs(hit.x)+.019)
        else:
            top=body.ray_cast(Vector((v.co.x,v.co.y,1)),Vector((0,0,-1)),1)[0]
            if top is not None:v.co.z=max(top.z+.011,v.co.z)
    rug.data.update()
    rug.data.materials.append(dye)
    slot=rug.data.materials.find(dye.name)
    for face in rug.data.polygons:
        face.material_index=slot
    inlaid_saddle_crosses(rug,ivory)
    return [rug]


def field_tack(horse,point,saddle,width,boots,frames,dye,ivory):
    parts=saddlecloth(horse,dye,ivory)
    kit=UnitMesh("Aegis · unarmored saddle and bridle")
    seat=kit.brush("Withers")
    x,y,z=saddle
    seat.loft([(x,y,z-.019,width+.009,.12),(x,y,z-.006,width,.113),
               (x,y+.005,z+.011,.73*width,.095)],"hide",10,(False,True))
    for offset,up in ((-.072,.019),(.079,.030)):
        seat.loft([(x,y+offset,z,width*.81,.022),(x,y+offset,z+up,width*.61,.017)],"belt",8,(False,True))
    leather,_=make_atlas("Scout oiled bridle",("belt",))
    for s,name in ((-1,"R"),(1,"L")):
        floor,r=boots[name]
        r+=.006
        stirrup=kit.brush("Foot."+name)
        ring=[floor+Vector(p) for p in ((-r,0,0),(r,0,0),(r,.003,.019),(.006,.008,.049),
                                        (-.006,.008,.049),(-r,.003,.019))]
        for a,b in zip(ring,ring[1:]+ring[:1]):
            stirrup.rod(a,b,.0035,.0035,"steel",4,OPEN)
        anchor=Vector((x+s*.75*width,y-.022,z+.002))
        loop=floor+Vector((0,.008,.049))
        parts.append(strap("Hanging stirrup leather",(anchor,anchor.lerp(loop,.5)+Vector((s*.023,0,0)),loop),
                   (.015,.013,.011),({"Withers":1},{"Withers":.5,"Foot."+name:.5},{"Foot."+name:1}),leather))
    for bit in leather_head(kit,horse,point,False):
        grip=palm(frames,"L")+Vector((.004 if bit.x>0 else -.004,0,0))
        rein=tube("Sewn western rein",[bit,bit.lerp(grip,.51)+Vector((0,0,-.024)),grip],.0038,leather,sides=4)
        rein_uv(rein)
        head=rein.vertex_groups.new(name="HorseHead")
        hand=rein.vertex_groups.new(name="Hand.L")
        head.add(range(4),1,'REPLACE');head.add(range(4,8),.55,'REPLACE')
        hand.add(range(4,8),.45,'REPLACE');hand.add(range(8,12),1,'REPLACE')
        parts.append(rein)
    return parts+solid_parts(kit,True,SCRATCH)


def equipment(frames):
    kit=UnitMesh("Aegis · open scout kettle hat")
    war_hat(kit)
    for i in kit.groups["Head"]:
        kit.vertices[i]=frames["Head"]@kit.vertices[i]
    helmet=solid_parts(kit,True,SCRATCH)
    for piece in helmet:
        mount.reduce(piece,194)
    with bpy.data.libraries.load(str(mount.AUTHORING/"sources/aegis-sword/fitted.blend"),link=False) as (_,dst):
        dst.objects=["Rodin Aegis sword"]
    sword,=dst.objects
    bpy.context.scene.collection.objects.link(sword)
    mount.detach(sword)
    grip=Vector(sword["grip_point"])-.015*Vector(sword["grip_axis"])
    # Keep the authored straight ridge, quillons and laced handle; only the
    # overall size and reach differ from a foot soldier's sword.
    orient=Vector(sword["grip_axis"]).rotation_difference(Vector((-.34,-.36,.87)).normalized())
    sword.data.transform(Matrix.Translation(palm(frames,"R"))@orient.to_matrix().to_4x4()
                         @Matrix.Scale(.415,4)@Matrix.Translation(-grip))
    return [*helmet,sword]


def build(raw_dir,threads=2):
    raw_dir=Path(raw_dir)
    raw_dir.mkdir(parents=True,exist_ok=True)
    SCRATCH.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(mount.AUTHORING/"human-base-male.blend"),load_ui=False)
    scene=bpy.context.scene
    scene.render.threads_mode='FIXED';scene.render.threads=threads
    human=bpy.data.objects["Human base surface"];donor=human.parent
    donor.animation_data_clear()
    for o in list(scene.objects):
        if o not in (donor,human):
            bpy.data.objects.remove(o,do_unlink=True)
    dye,_=make_atlas("Roadwarden blue cloth",("team",),team=True)
    dye.name="Roadwarden dye in assembly"
    ivory=plain("Aegis ivory cross embroidery",(.94,.88,.73),.90)
    rider=outfit(human,dye,ivory)
    bpy.data.objects.remove(human,do_unlink=True)
    horse,bind,point=chestnut()
    for act in list(bpy.data.actions):bpy.data.actions.remove(act)
    scout_seat(donor)
    saddle,width=fit_saddle(horse,bind)
    human_bind,frames=mount.bake_seat(donor,rider,saddle)
    bind.update(human_bind)
    tack=field_tack(horse,point,saddle,width,measure_boots(rider),frames,dye,ivory)
    parts=[*rider,*tack,*equipment(frames),horse]
    for mat in bpy.data.materials:
        if mat.name==TEAM_MATERIAL:mat.name="Original (unselected) team swatch"
    dye.name=TEAM_MATERIAL
    for part in parts:
        part.data.calc_loop_triangles()
        print(f"[roadwarden] {part.name}: {len(part.data.loop_triangles)}",flush=True)
    obj=merge(parts);obj.name=ID
    mount.normalize_skin(obj)
    edit=bmesh.new();edit.from_mesh(obj.data)
    bmesh.ops.triangulate(edit,faces=[f for f in edit.faces if len(f.verts)>3])
    edit.to_mesh(obj.data);edit.free()
    if len(obj.data.polygons)>6000:raise ValueError(f"{ID}: {len(obj.data.polygons)} triangles")
    for mat in obj.data.materials:mat.use_backface_culling=True
    rig=mount.mount_rig(ID,bind,obj)
    activate(obj)
    mask=SCRATCH/"seated-geometry.png"
    bake_scene_geometry(obj,mask,resolution=512,ao_strength=.70)
    attach_geometry_ao(obj,mask)
    task269_scout_motion.motions(rig,speed=SPEED)
    activate(obj,rig)
    pack_png_textures(1024)
    dst=raw_dir/(ID+".glb")
    bpy.ops.export_scene.gltf(filepath=str(dst),export_format="GLB",use_selection=True,export_vertex_color="NONE",
                              export_tangents=True,export_yup=True,export_skins=True,
                              export_force_sampling=True,export_animation_mode="ACTIONS")
    doc,r=verify_glb(dst,6000)
    if {a["name"] for a in doc["animations"]}!=CLIPS:raise ValueError(f"{ID}: expected five clips")
    print(f"[roadwarden] saddle={tuple(saddle)} pelvis={tuple(bind['Pelvis'][0])} triangles={r['triangles']}")
    return dst


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output",type=Path,default=SCRATCH)
    cli.add_argument("--threads",type=int,default=2)
    args=cli.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    build(args.output,args.threads)
