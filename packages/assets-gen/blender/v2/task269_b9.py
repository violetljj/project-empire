"""Attach the historical regiment colours to the approved, anatomically authored unit recipes."""
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory

from mathutils import Vector
import numpy as np

from glb_source import blender_to_gltf, gltf_to_blender
from regiment_flags import bind_point, copy_primitive, joint_names, palette_material, parts, region
from regiment_rig import node_matrices, retain_streams, skinned_points, source_keys, weapon_axis
from single_mesh import Glb
from task269_b9_budget import reserve
from task269_b9_socket import add_holder, saddle_site
from task269_sources import _read_blob


RELEASE="251bcb38c9b7d96e9115015b819ab9e63c3487ab"
CLOTH="MAT_TEAM_COLOR"
THIN_MATERIALS={CLOTH}  # Only the flag's copy has doubleSided=true, never the surcoat.
WEST_SPEAR="v2_standard_bearer_spearman_west_europe"
EAST_RIDER="v2_standard_bearer_light_cavalry_steppe_nomad"
EAST_HOUSEHOLD="v2_standard_bearer_heavy_cavalry_steppe_nomad"
RECIPES={
    WEST_SPEAR:("v2_spearman_west_europe","task269_core_spearman"),
    "v2_standard_bearer_spearman_steppe_nomad":("v2_spearman_steppe_nomad","task269_line_spearman_steppe"),
    "v2_standard_bearer_archer_west_europe":("v2_archer_west_europe","task269_archer_west"),
    EAST_RIDER:("v2_scout_cavalry_steppe_nomad","task269_scout"),
    "v2_standard_bearer_heavy_cavalry_west_europe":("v2_knight_west_europe","task269_core_knight"),
    EAST_HOUSEHOLD:("v2_knight_steppe_nomad","task269_b7"),
}
EQUIPMENT={"SquadFlag","FlagDecals","HoistBindings","StandardStaff"}


def source_flag(key,scratch):
    path=scratch/(key+"-standard.glb")
    path.write_bytes(_read_blob(RELEASE,f"packages/client/public/assets/models/v2/{key}.glb"))
    return Glb(path)


def attachment(identity,donor,target,layout,site=None):
    if "_spearman_" in identity or ("_heavy_cavalry_" in identity and "HoistBindings" in layout):
        points=gltf_to_blender(donor.array(layout["HoistBindings"]["attributes"]["POSITION"]))
        points=np.unique(np.round(points,6),axis=0)
        axis=np.linalg.svd(points-points.mean(0),full_matrices=False)[2][0]
        if axis[2]<0:axis=-axis
        ds=(points-points.mean(0))@axis
        top=points[ds>ds.max()-.014].mean(0)
        shaft=weapon_axis(target)
        dest=shaft.tip-shaft.axis*(.096 if "_spearman_" in identity else .091)
        rotation=Vector(axis).rotation_difference(shaft.axis).to_matrix()
        return shaft.bone,(np.array(rotation),top,np.array(dest),.88 if identity.endswith("nomad") else 1.)
    if "_archer_" in identity:
        # Both hands remain free for the approved bow trajectory.
        joint="Chest"
        a,b=bind_point(donor,joint),bind_point(target,joint)
        return joint,(np.eye(3),np.array(a.translation),np.array(b.translation),1.)
    # Carry the scout colour behind the outside shoulder. Its staff is tied to
    # the saddle frame, not the wrist of the old procedural rider.
    points=gltf_to_blender(donor.array(layout["StandardStaff"]["attributes"]["POSITION"]))
    old=points[points[:,2]<points[:,2].min()+.009].mean(0)
    seat=bind_point(target,"Pelvis").translation
    colour=gltf_to_blender(donor.array(layout["SquadFlag"]["attributes"]["POSITION"]))
    crown=skinned_points(target,"Head")[:,2].max()
    new=Vector((seat.x-.119,seat.y+.105,crown+.164-(colour[:,2].max()-old[2])))
    if site is not None:
        root=site[0]
        new=Vector((root.x-.042,root.y+.039,crown+.189-(colour[:,2].max()-old[2])))
    return "Withers",(np.eye(3),old,np.array(new),1.)


def saddle_socket(target,donor,source,out,fit,anchor=None):
    # The longer accepted rider does not have the old Pennant mount. Extend the
    # same tapered pole down into his saddlebags while leaving the flag head fixed.
    faces=donor.array(source["indices"])
    p=gltf_to_blender(donor.array(source["attributes"]["POSITION"])[np.unique(faces)])
    fitted=(p-fit[1])@fit[0].T*fit[3]+fit[2]
    lower=p[:,2] < p[:,2].min()+.012
    if anchor is None:
        anchor=bind_point(target,"Pelvis").translation+Vector((-.119,.105,-.031))
    fitted[lower]+=np.asarray(anchor)-fitted[lower].mean(0)
    out["attributes"]["POSITION"]=target.accessor(blender_to_gltf(fitted).astype("<f4"),5126,"VEC3",bounds=True)


def mounted_flag_faces(donor,part,role):
    """Retain the old drape and swallowtail samples while matching decal and cloth diagonals."""
    original=donor.array(part["indices"]).reshape(-1,3)
    if role not in ("SquadFlag","FlagDecals"):return original
    pos=donor.array(part["attributes"]["POSITION"])
    uv=donor.array(part["attributes"]["TEXCOORD_0"]).round(5)
    vertices=pos[original]
    normal=np.cross(vertices[:,1]-vertices[:,0],vertices[:,2]-vertices[:,0])
    sides=(normal@normal[0])>=0
    final=[]
    for sign in np.unique(sides):
        original_side=original[sides==sign]
        used=np.unique(original_side)
        xbreaks,ybreaks=(np.unique(uv[used,k]) for k in (0,1))
        by_uv={tuple(uv[i]):i for i in used}
        xindices,yindices=((0,2,3,4,6),(0,1,3,5,6)) if role=="SquadFlag" else ((0,1,2),(0,2,4))
        vertices=lambda x,y:by_uv[(xbreaks[x],ybreaks[y])]
        for x,xx in zip(xindices,xindices[1:]):
            for y,yy in zip(yindices,yindices[1:]):
                a,b,c,d=vertices(x,y),vertices(xx,y),vertices(xx,yy),vertices(x,yy)
                if role=="SquadFlag" and xx==6 and yy-y==2:
                    notch=vertices(xx,(y+yy)//2)
                    final.extend(((a,b,notch),(a,notch,c)))
                else:
                    final.append((a,b,c))
                final.append((a,c,d))
        # The rear crest has the opposite winding, even though its UV image reads the same.
        count=2*(len(xindices)-1)*(len(yindices)-1)+(2 if role=="SquadFlag" else 0)
        n=np.cross(pos[final[-count][1]]-pos[final[-count][0]],pos[final[-count][2]]-pos[final[-count][0]])
        if n@normal[sides==sign].mean(0)<0:
            final[-count:]=[(a,c,b) for a,b,c in final[-count:]]
    return np.array(final,dtype="<u2")


def finish_scout_plant(glb):
    """Cancel 0.72 mm at either end of the right hind plant, without retiming the pony."""
    clip=next(a for a in glb.document["animations"] if a["name"]=="walk")
    leg=next(i for i,n in enumerate(glb.document["nodes"]) if n.get("name")=="Hind.R.lower")
    curves={c["target"]["path"]:clip["samplers"][c["sampler"]] for c in clip["channels"] if c["target"]["node"]==leg}
    timeline=curves["rotation"]["input"]
    times=glb.array(timeline).ravel()
    # World glTF X/Z direction of the measured same-point drift, not the ankle centre.
    along=Vector((-.00288031,0,.02032219)).normalized()
    weights=(-1,-.7,0,.7,1,.6,0,0,0,0,0,-.65,-1)
    values=[]
    for t,w in zip(times,weights,strict=True):
        pose=source_keys(glb,"walk",float(t))
        worlds,parents=node_matrices(glb.document,pose)
        local=worlds[parents[leg]].to_3x3().inverted()@(along*.00072*w)
        values.append(np.asarray(pose[leg]["translation"])+np.asarray(local))
    new={**curves["translation"],"input":timeline,
         "output":glb.accessor(np.asarray(values,dtype="<f4"),5126,"VEC3")}
    channel=next(c for c in clip["channels"] if c["target"]=={"node":leg,"path":"translation"})
    channel["sampler"]=len(clip["samplers"])
    clip["samplers"].append(new)


def fit_standard(identity,body_path,raw_dir):
    raw_dir=Path(raw_dir)
    target=Glb(body_path)
    keep=list(parts(target))
    old_key=identity
    if identity.endswith("steppe_nomad"):
        old_key=WEST_SPEAR if "_spearman_" in identity else EAST_RIDER
    donor=source_flag(old_key,raw_dir)
    colour=source_flag(EAST_RIDER,raw_dir) if identity!=old_key and "_spearman_" in identity else donor
    layout={region(p):p for p in parts(donor) if region(p) in EQUIPMENT}
    if len(layout)!=3:
        raise ValueError(f"{identity}: incomplete source standard: {list(layout)}")
    site=saddle_site(target) if identity==EAST_HOUSEHOLD else None
    bone,fit=attachment(identity,donor,target,layout,site)
    names=joint_names(target)
    holder=names.index(bone)
    body_count=sum(target.source_accessors[p["indices"]]["count"]//3 for p in keep)
    face_map={role:(mounted_flag_faces(donor,p,role) if "cavalry" in identity
                    else donor.array(p["indices"]).reshape(-1,3)) for role,p in layout.items()}
    extra=sum(len(faces)*(2 if role=="SquadFlag" else 1) for role,faces in face_map.items())
    retain_streams(target)
    socket=None
    if site is not None:
        pole=gltf_to_blender(donor.array(layout["StandardStaff"]["attributes"]["POSITION"]))
        top=pole[pole[:,2]>pole[:,2].max()-.007].mean(0)
        axis=Vector((top-fit[1])@fit[0].T*fit[3]+fit[2])-site[0]
        socket=add_holder(target,site,axis,holder)
        extra+=target.document["accessors"][socket["indices"]]["count"]//3
    if identity==EAST_RIDER:
        finish_scout_plant(target)
    keep=reserve(target,keep,body_count+extra-6000,names)
    for role,p in layout.items():
        palette=colour if role in ("SquadFlag","FlagDecals") else donor
        if role=="FlagDecals":
            name="MAT_HERALDRY_"+("STEPPE_NOMAD" if identity.endswith("nomad") else "WEST_EUROPE")
        else:
            name=donor.document["materials"][p["material"]]["name"]
        mat=palette_material(palette,target,name)
        material=target.document["materials"][mat]
        material["doubleSided"]=role=="SquadFlag"
        if role=="SquadFlag":
            # The archived geometry already contains one decal on each physical side.
            # Only the folded cloth itself needs the extra outward-wound render surface.
            material["name"]=CLOTH
        detail=copy_primitive(donor,p,target,faces=face_map[role],fit=fit,rigid=holder,material=mat)
        if role=="StandardStaff" and bone=="Withers":
            saddle_socket(target,donor,p,detail,fit,site[0] if site is not None else None)
        keep.append(detail)
    if socket is not None:
        keep.append(socket)
    mesh=target.document["meshes"][0]
    mesh.update(name=identity,primitives=keep)
    next(n for n in target.document["nodes"] if "mesh" in n)["name"]=identity
    path=raw_dir/(identity+".glb")
    target.write(path)
    print(f"[standard] {identity}: base={body_count}, old flag including backs={extra}, binds to {bone}",flush=True)
    return path


def build_unit(identity,raw_dir,threads=2):
    raw_dir=Path(raw_dir).resolve()
    raw_dir.mkdir(parents=True,exist_ok=True)
    base,module=RECIPES[identity]
    recipe=import_module(module)
    with TemporaryDirectory(dir=raw_dir,prefix="regiment-") as temp:
        scratch=Path(temp)
        if module=="task269_scout":
            # The older scout recipe takes its textile cache from a module setting.
            previous=recipe.SCRATCH
            try:
                recipe.SCRATCH=scratch
                body=recipe.build(scratch,threads=threads)
            finally:
                recipe.SCRATCH=previous
        elif module=="task269_b7":
            body=recipe.build_unit(base,scratch,threads=threads)
        else:
            body=recipe.build(scratch,threads=threads)
        return fit_standard(identity,body,raw_dir)
