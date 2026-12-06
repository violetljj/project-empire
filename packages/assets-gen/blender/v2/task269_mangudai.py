"""A felt-capped Mangudai on the dun steppe horse, with his recurve and riding livery."""
import argparse
from math import cos, pi, radians, sin, tau
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]
from finish import attach_geometry_ao, bake_scene_geometry, pack_png_textures, verify_glb
from heraldry import TEAM_MATERIAL
from mesh import activate, plain
from task269_core_archer import field_arrow
from task269_mangudai_motion import SHELF, animate
from task269_militia import strip_belt_lining
from task269_scout import CLIPS, riding_jerkin, seat_hock_weights
from task269_skirmisher_livery import chevrons
from unit_mesh import UnitMesh
from villagers import mounted_workwear as mount
from villagers.body import ease, merge, transfer_weights
from villagers.cloth_fit import panel_mesh
from villagers.mounted_workwear_tack import fit_saddle, helmets, horse_tack, measure_boots, palm, solid_parts
from villagers.steppe_bow_source import fitted_bow
from villagers.textiles import make_atlas
from villagers.workwear_parts import surface_tree


ID="v2_steppe_mangudai_steppe_nomad"


def set_dye(obj,dye,faces):
    if dye.name not in obj.data.materials:
        obj.data.materials.append(dye)
    slot=obj.data.materials.find(dye.name)
    for face in faces:
        face.material_index=slot


def uniform(donor,human,dye):
    parts=mount.wardrobe(donor,False)
    for p in parts:
        if p.name.startswith("Trousers"):
            mount.trim_faces(p,lambda v:v.z<.88)
            mount.reduce(p,125)
        elif p.name.startswith("Boot"):
            mount.reduce(p,141)
        elif "strap" in p.name:
            strip_belt_lining(p)
            mount.reduce(p,48)
        elif "sleeve" in p.name:
            mount.reduce(p,143)
    riding_jerkin(parts)
    cloak=next(p for p in parts if "riding skirts" in p.name)
    set_dye(cloak,dye,cloak.data.polygons)
    for p in parts:
        if "sleeve" not in p.name:
            continue
        side="L" if "L sleeve" in p.name else "R"
        start=donor.data.bones["Arm."+side].head_local
        limb=donor.data.bones["Fore."+side].head_local-start
        set_dye(p,dye,[f for f in p.data.polygons if (f.center-start).dot(limb)<.69*limb.length_squared])
    skin=mount.visible_skin(human,False)
    # The fitted high felt cap closes over the crown and occiput.
    mount.trim_faces(skin,lambda v:v.z<1.695 or v.y<-.047)
    mount.reduce(skin,516)
    neck=donor.data.bones["Head"].head_local
    sections=[]
    for drop,width,depth in ((-.069,.097,.093),(-.047,.084,.085),(-.015,.073,.077)):
        sections.append([neck+Vector((width*sin(a),-depth*cos(a),drop-.010*max(0,cos(a+.37))))
                         for a in (tau*i/14 for i in range(14))])
    collar=panel_mesh("Deel · upright dyed collar",sections,closed=True)
    collar.data.materials.append(dye)
    for f in collar.data.polygons:
        if f.normal.x*(f.center.x-neck.x)+f.normal.y*(f.center.y-neck.y)<0:
            f.flip()
    collar.data.update()
    transfer_weights(human,collar)
    return [*parts,skin,collar]


def horses_livery(horse,dye):
    # A rectangular split saddle rug, short of the knees and wolfs-tail.
    # The front and rear legs and the entire chest stay unarmoured.
    tree=surface_tree(horse)
    rows=[]
    for row in range(9):
        along=row/8
        line=[]
        for col in range(13):
            across=(col-6)/6
            height=.394+.014*cos(pi*along)
            y=-.134+.421*along+.028*abs(across)**2*(2*along-1)
            a=across*(.49*pi+.085*sin(pi*along))
            ray=Vector((sin(a),0,cos(a)))
            center=Vector((-.006,y,height))
            p=tree.ray_cast(center+.47*ray,-ray,.69)[0]
            if p is None:
                raise ValueError(f"Saddle rug extends beyond the pony: {row}, {col}")
            line.append(p+(.016+.0025*cos(tau*along*3)*abs(across))*ray)
        rows.append(line)
    rug=panel_mesh("Steppe · fitted felt saddle rug",rows)
    for f in rug.data.polygons:
        center=Vector((-.006,f.center.y,.40))
        if f.normal.dot(f.center-center)<0:
            f.flip()
    rug.data.update()
    set_dye(rug,dye,rug.data.polygons)
    # Keep the hem on the moving croup as well as on the Withers; a rigid rug
    # interpolated from a handful of old vertices would cut through the flank.
    transfer_weights(horse,rug)
    return rug


def bow_and_arrow(grips,bind,scratch):
    grip=grips["L"]
    # The mounted wardrobe carries the pre-5.x, occlusion-only group under
    # Blender's reserved glTF importer name. Keep it for the old materials;
    # allow the current importer to create its full group for the source bow.
    wardrobe_group=bpy.data.node_groups.get("glTF Material Output")
    if wardrobe_group and "Iridescence Factor" not in wardrobe_group.interface.items_tree:
        wardrobe_group.name="Mounted wardrobe AO"
    bow=fitted_bow(Vector())
    # Turn the existing nocks toward the archer's right hand; give the lower
    # siyah enough clearance outside the near shoulder of the mounted horse.
    orient=Matrix.Rotation(radians(-11),4,"Y") @ Matrix.Rotation(radians(88),4,"Z")
    bow.data.transform(Matrix.Translation(grip) @ orient @ Matrix.Scale(.46,4))
    bow.data.update()
    tips=[]
    targets={}
    for label,side in (("Upper",1),("Lower",-1)):
        end=max(side*v.co.z for v in bow.data.vertices)
        outer={tuple(v.co) for v in bow.data.vertices if end-side*v.co.z<.002}
        tip=sum((Vector(p) for p in outer),Vector())/len(outer)
        tips.append(tip)
        name=label+"Limb"
        bind[name]=(grip.lerp(tip,.19),"Hand.L")
        targets[name]=tip
        new=bow.vertex_groups.new(name=name)
        for v in bow.data.vertices:
            z=(v.co.z-grip.z)/(tip.z-grip.z)
            w=ease(.12,.86,z)
            if w>0:
                bow.vertex_groups["Hand.L"].add([v.index],1-w,"REPLACE")
                new.add([v.index],w,"REPLACE")
    mid=(tips[0]+tips[1])*.5
    rear=mid-grip
    rear.z=0
    rear.normalize()
    bowstring=UnitMesh("Mangudai · waxed double bowstring")
    for name,tip in zip(("UpperString","LowerString"),tips,strict=True):
        bind[name]=(tip,"Hand.L")
        targets[name]=mid
        bowstring.brush(name).rod(tip,mid,.0019,.0021,"linen",5,(False,False))
    direction=(grip+SHELF-mid).normalized()
    arrow=field_arrow(Vector(),direction)
    arrow.data.transform(Matrix.Translation(mid) @ Matrix.Scale(.46,4))
    bind["NockedArrow"]=(mid,"Hand.L")
    targets["NockedArrow"]=mid+.745*.46*direction
    return [bow,arrow,*solid_parts(bowstring,False,scratch)],mid,rear,targets


def rider_kit(frames,bind,dye,scratch):
    head=UnitMesh("Mangudai · raised felt cap and quiver harness")
    helmets(head,frames["Head"],False)
    chest=bind["Chest"][0]
    lower=chest+Vector((-.052,.107,-.105))
    mouth=chest+Vector((.083,.133,.113))
    axis=(mouth-lower).normalized()
    quiver=head.brush("Chest")
    quiver.rod(lower,mouth,.025,.044,"hide",8)
    quiver.rod(lower,lower+.018*axis,.028,.028,"fitting",8)
    quiver.rod(mouth-.049*axis,mouth+.003*axis,.046,.047,"belt",8,(False,True))
    quiver.rod(chest+Vector((.077,.007,.084)),mouth-.019*axis,.011,.009,"hide",5)
    for i,(x,y,z) in enumerate(((-.023,.009,.073),(-.006,-.01,.097),(.013,.008,.083),(.025,-.004,.060))):
        tip=mouth+Vector((x+.024,y,z))
        stem=(tip-lower).normalized()
        quiver.rod(tip-.101*stem,tip,.003,.002,"ash",5)
        quiver.plate([tip-.041*stem,tip+Vector((.008,0,-.012)),tip+Vector((.009,0,-.001)),tip],
                     (.0015,.003,0),"linen")
    # A continuous dyed cover below the exposed fletchings, with leather
    # revealed at the bearing surfaces and a woven tamga on the outer flap.
    cap=UnitMesh("Quiver · embroidered clan cover")
    cap.brush("Chest").rod(mouth-.086*axis,mouth-.009*axis,.041,.048,"team",8,(False,False))
    lid,=solid_parts(cap,False,scratch)
    set_dye(lid,dye,lid.data.polygons)
    lidtree=surface_tree(lid)
    radial=Vector((.79,-.60,-.09))
    radial=(radial-axis*axis.dot(radial)).normalized()
    across=axis.cross(radial).normalized()
    def face(x,z):
        pos=mouth-.046*axis+.022*x*across+.032*z*axis
        hit=lidtree.ray_cast(pos+.16*radial,-radial,.23)[0]
        return hit+.0024*radial
    mark=chevrons("Quiver · ivory clan marks",face,plain("Quiver embroidery",(.91,.83,.66)),bone="Chest")
    equipment=solid_parts(head,False,scratch)
    # A dyed folded strip continues across the brow; the high felt body and
    # fur ear pieces keep their original shape and dark material.
    brim=next(o for o in equipment if "Leather and fittings" in o.name)
    inv=frames["Head"].inverted()
    set_dye(brim,dye,[f for f in brim.data.polygons if 1.675<(inv@f.center).z<1.736])
    return [*equipment,lid,mark]


def build(raw_dir,threads=2):
    raw_dir=Path(raw_dir).resolve()
    raw_dir.mkdir(parents=True,exist_ok=True)
    out=raw_dir/(ID+".glb")
    with TemporaryDirectory(dir=raw_dir,prefix="mangudai-") as tmp:
        scratch=Path(tmp)
        bpy.ops.wm.open_mainfile(filepath=str(mount.AUTHORING/"human-base-male.blend"),load_ui=False)
        scene=bpy.context.scene
        scene.render.threads_mode,scene.render.threads,scene.render.fps="FIXED",threads,30
        human=bpy.data.objects["Human base surface"]
        donor=human.parent
        donor.animation_data_clear()
        for o in list(scene.objects):
            if o not in (human,donor):
                bpy.data.objects.remove(o,do_unlink=True)
        dye,_=make_atlas("Kheshig wool",("team",))
        rider=uniform(donor,human,dye)
        bpy.data.objects.remove(human,do_unlink=True)
        horse,bind,point=mount.load_horse(False)
        seat_hock_weights(horse)
        for action in list(bpy.data.actions):
            bpy.data.actions.remove(action)
        mount.seat_rider(donor,False)
        saddle,width=fit_saddle(horse,bind)
        joints,frames=mount.bake_seat(donor,rider,saddle)
        bind.update(joints)
        tack=horse_tack(horse,point,saddle,width,measure_boots(rider),bind,frames,False,scratch)
        old=tack[0]
        tack[0]=horses_livery(horse,dye)
        bpy.data.objects.remove(old,do_unlink=True)
        # Keep the headstall's split pennant; its insignia is already repeated
        # on real cloth on the rider. Do not retain its old floating alpha quad.
        for obj in tack[:]:
            if " · Decal" in obj.name:
                tack.remove(obj)
                bpy.data.objects.remove(obj,do_unlink=True)
            elif "ManePennant" in obj.name:
                set_dye(obj,dye,obj.data.polygons)
        palms={side:palm(frames,side) for side in ("L","R")}
        skin=next(p for p in rider if p.name.startswith("Skin"))
        # Use a material point on the outward face of the curled finger, not
        # the palm's centre: the nocked shaft clears both hands while drawn.
        pad=palms["R"]+Vector((.0088,.0154,.0077))
        pinch=min(skin.data.vertices,key=lambda v:(v.co-pad).length_squared).co.copy()
        gear=rider_kit(frames,bind,dye,scratch)
        bow,mid,rear,tails=bow_and_arrow(palms,bind,scratch)
        parts=[*rider,*tack,*gear,*bow,horse]
        for mat in bpy.data.materials:
            if mat.name==TEAM_MATERIAL:
                mat.name="Unused original swatch"
        dye.name=TEAM_MATERIAL
        for obj in parts:
            obj.data.calc_loop_triangles()
            print(f"[mangudai] {obj.name}: {len(obj.data.loop_triangles)}",flush=True)
        model=merge(parts)
        model.name=ID
        mount.normalize_skin(model)
        edit=bmesh.new()
        edit.from_mesh(model.data)
        bmesh.ops.triangulate(edit,faces=[f for f in edit.faces if len(f.verts)>3])
        edit.to_mesh(model.data)
        edit.free()
        if len(model.data.polygons)>6000:
            raise ValueError(f"Mangudai costs {len(model.data.polygons)} triangles")
        for mat in model.data.materials:
            mat.use_backface_culling=True
        rig=mount.mount_rig(ID,bind,model)
        activate(rig)
        bpy.ops.object.mode_set(mode="EDIT")
        for name,tail in tails.items():
            rig.data.edit_bones[name].tail=tail
        bpy.ops.object.mode_set(mode="OBJECT")
        activate(model)
        ao=scratch/"rider-ao.png"
        bake_scene_geometry(model,ao,resolution=512,ao_strength=.65)
        attach_geometry_ao(model,ao)
        animate(rig,palms,mid,rear,pinch)
        activate(model,rig)
        pack_png_textures(1024)
        bpy.ops.export_scene.gltf(filepath=str(out),export_format="GLB",use_selection=True,
                                  export_vertex_color="NONE",export_tangents=True,export_yup=True,export_skins=True,
                                  export_force_sampling=True,export_animation_mode="ACTIONS")
        doc,report=verify_glb(out,6000)
        if {a["name"] for a in doc["animations"]}!=CLIPS:
            raise ValueError("Expected the original five mounted archer actions")
        print(f"[mangudai] {report}; seat={tuple(saddle)}; source bow tips={tails}",flush=True)
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--threads",type=int,default=2)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    build(args.output,args.threads)
