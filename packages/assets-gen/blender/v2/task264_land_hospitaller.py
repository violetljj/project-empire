"""Build the dismounted Khanate medical standard-bearer and its six desktop VAT clips."""

from math import cos, pi, sin, tau
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parents[1] / "vat")]
from finish import verify_glb
from single_mesh import combine
from task264_land_output import publish
from unit_ground_actions import ground_stance
from unit_mesh import UnitMesh
from unit_motion import Pose, idle
from units_build import bake_vat, bind_parts, export_rigged, validate_unit
from units_geometry import arms, band, headgear, keep_human_proportions, legs, torso
from units_motion import collapse, ground_collapse, place_hand, walking
from units_surface import PIGMENTS, apply_body_atlas, apply_team_uv, team_surface


ID = "v2_hospitaller_standard_steppe_nomad"
STYLE = "steppe_nomad"
CLOTH = {**PIGMENTS, "ochre_coat": ("b38648","cloth"), "linen_roll": ("d8c9a5","cloth")}
MOVES = {
    "idle": "The bearer breathes and watches the line, keeping the treatment standard upright.",
    "walk": "Walk with a planted stride, steadying the standard and its horsehair tassel.",
    "gather": "Look down and reach into the dressing bag.",
    "build": "Lean forward and extend the free hand to tend a patient.",
    "attack": "Raise an empty palm to summon the wounded to the standard.",
    "death": "The bearer collapses sideways; the standard comes to rest on the ground.",
}


def medic_kit(chest):
    # A broad cross-body sling takes the weight of the pair of soft panniers.
    band(chest,[(-.103,-.043,.507),(-.075,-.087,.493),(-.026,-.106,.448),
                (.044,-.105,.398),(.111,-.072,.349),(.154,-.017,.327)],.026,"hide")
    band(chest,[(-.102,.044,.506),(-.062,.097,.473),(.026,.097,.410),
                (.111,.064,.349),(.154,.012,.327)],.024,"belt")
    # Slumped body and a separate pale envelope flap give a legible edge even
    # in profile. The rolled dressings above it identify the cargo at distance.
    chest.loft([(.140,.014,.203,.043,.056),(.147,.013,.212,.067,.079),
                (.152,.009,.238,.072,.087),(.149,.004,.283,.070,.089),
                (.145,.007,.305,.057,.079)],"hide",12)
    flap=[(.102,-.066,.300),(.129,-.081,.314),(.177,-.077,.310),
          (.198,-.061,.291),(.197,-.077,.266),(.169,-.085,.248),
          (.126,-.089,.255),(.108,-.079,.275)]
    chest.plate(flap,(0,.006,0),"oat")
    band(chest,[(.151,-.083,.308),(.151,-.091,.284),(.153,-.091,.255),
                (.154,-.081,.240)],.015,"belt")
    chest.jewel((.153,-.094,.267),(.011,.004,.008),"fitting")
    # Each end is a rolled strip of linen around a visible small hollow.
    for x,y,z,r in ((.153,-.031,.320,.027),(.166,.022,.332,.031)):
        a=Vector((x-.047,y,z))
        b=Vector((x+.055,y+.003,z+.011))
        axis=(b-a).normalized()
        chest.rod(a,b,r,r,"linen_roll",10)
        chest.rod(a.lerp(b,.40),a.lerp(b,.53),r+.002,r+.002,"cuff",10,(False,False))
        chest.rod(b,b+axis*.0018,r*.42,r*.42,"wool",8)
        chest.rod(b+axis*.002,b+axis*.003,r*.19,r*.19,"belt",7)
    # A stoppered herbal flask in its own loop on the back of the main pouch.
    chest.loft([(.126,.089,.225,.027,.027),(.128,.096,.235,.035,.030),
                (.128,.096,.283,.034,.032),(.127,.092,.297,.021,.020),
                (.127,.092,.319,.014,.015)],"oxide",10)
    chest.loft([(.127,.092,.316,.016,.015),(.127,.092,.330,.014,.014)],"ash",8)
    chest.loft([(.128,.096,.255,.037,.032),(.128,.096,.270,.037,.032)],"belt",10,(False,False))
    # A smaller counterweight on the staff side carries a pair of salve pots.
    chest.loft([(-.136,.022,.205,.039,.054),(-.145,.019,.221,.054,.070),
                (-.147,.020,.277,.056,.071),(-.143,.019,.298,.047,.062)],"hide",10)
    chest.plate([(-.176,-.028,.297),(-.149,-.051,.304),(-.116,-.051,.290),
                 (-.115,-.056,.256),(-.143,-.057,.240),(-.176,-.041,.256)],(0,.006,0),"belt")
    chest.jewel((-.144,-.057,.259),(.009,.005,.008),"fitting")
    for y,z in ((.002,.303),(.047,.320)):
        chest.loft([(-.146,y,z-.024,.021,.022),(-.146,y,z,.021,.019),
                    (-.146,y,z+.011,.014,.015)],"wool",8)
        chest.loft([(-.146,y,z+.009,.016,.017),(-.146,y,z+.020,.017,.017)],"ash",8)


def garment_surface(brush,vertices,faces,tag):
    """A garment's sewn face order follows its pattern even inside a concave fold."""
    mesh=brush.mesh
    start=len(mesh.vertices)
    mesh.vertices.extend(Vector(v)+brush.offset for v in vertices)
    mesh.groups.setdefault(brush.bone,[]).extend(range(start,start+len(vertices)))
    mesh.faces.extend(tuple(start+i for i in face) for face in faces)
    mesh.face_materials.extend([tag]*len(faces))


def riding_coat(source):
    chest=source.brush("Chest")
    # A skirt cut from a single broad panel, split in front for walking. Its
    # lower sides follow the thighs without drawing the crotch into the hem.
    levels=((.112,.175,.151,1.0),(.126,.176,.150,1.0),(.190,.169,.146,.96),
            (.251,.156,.130,.72),(.302,.133,.106,.23),(.343,.113,.090,0))
    n=24
    start=len(source.vertices)
    skirt=[]
    for k,(z,rx,ry,weight) in enumerate(levels):
        half_gap=(.29,.26,.16,.065,.020,.01)[k]
        for j in range(n+1):
            a=-pi/2+half_gap+(tau-2*half_gap)*j/n
            fold=.0055*cos(9*a+.22*k)*(1-k/len(levels))
            r=cos(a)
            # The fronts need more ease than the back when the medic stoops;
            # each low front panel travels with its own bent knee.
            front=max(-sin(a),0)
            skirt.append(((rx+fold)*r,.006+(ry+fold)*sin(a)-.019*front**2*weight,
                          z+.006*cos(7*a) if k<2 else z))
            if weight:
                source.blended[start+len(skirt)-1]=("Thigh.L" if r>=0 else "Thigh.R",weight)
    grid=[(i*(n+1)+j,i*(n+1)+j+1,(i+1)*(n+1)+j+1,(i+1)*(n+1)+j)
          for i in range(len(levels)-1) for j in range(n)]
    garment_surface(chest,skirt,grid,"ochre_coat")
    for i in range(n):
        source.face_materials[-len(grid)+i]="hide"
    # The collar's saddle-shaped shoulder seam conceals the ends of the sleeves.
    loops=[]
    for z,rx,ry,fall in ((.472,.172,.092,.028),(.478,.170,.090,.024),
                          (.506,.136,.083,.012),(.533,.085,.072,.003),(.543,.065,.062,0)):
        loops.append([(rx*cos(a),.008+ry*sin(a),z-fall*cos(a)**2)
                      for a in [tau*j/16 for j in range(16)]])
    chest.sections(loops,"ochre_coat",(False,False))


def standard(source,palm):
    # A rounded knob and horsehair bind the crosspiece: the staff has no blade.
    x,y=palm.x-.012,palm.y-.010
    source.bone("Standard",(x,y,palm.z),"Fore.R")
    shaft=source.brush("Standard")
    shaft.rod((x,y,.106),(x,y,.979),.0095,.007,"ash",9)
    shaft.rod((x,y,palm.z-.048),(x,y,palm.z+.042),.011,.011,"belt",8)
    top=Vector((x,y,.946))
    along=Vector((-.86,.51,0)).normalized()
    normal=Vector((along.y,-along.x,0))
    shaft.rod(top-along*.032,top+along*.319,.008,.006,"ash",8)
    shaft.jewel((x,y,.982),(.015,.014,.013),"fitting")
    for i in range(3):
        xx,yy,_=top+along*(-.025+i*.012)
        shaft.loft([(xx,yy,.838+.008*i,.004,.005),(xx,yy,.866,.009,.008),
                    (xx,yy,.908,.006,.006),(xx,yy,.939,.003,.004)],"mane",7)
    source.bone("Pennant",top,"Standard")
    cloth=source.brush("Pennant")
    # Double-faced cloth with a deep, three-lobed lower edge. The entire
    # field is seat-coloured; the two undyed chevrons are quilted appliqués.
    def point(u,v,offset=0):
        scallop=.031*abs(sin(2*pi*u))+.012*u
        bottom=.710+scallop
        return top+along*(.012+.292*u)+normal*(.014*sin(tau*u+.28)*(.26+.74*(1-v))+offset) + Vector(
            (0,0,bottom+(top.z-.008-.009*u-bottom)*v-top.z))
    nx,ny=8,3
    verts=[point(i/nx,j/ny) for j in range(ny+1) for i in range(nx+1)]
    n=len(verts)
    panels=[(j*(nx+1)+i,j*(nx+1)+i+1,(j+1)*(nx+1)+i+1,(j+1)*(nx+1)+i)
            for j in range(ny) for i in range(nx)]
    border=[*range(nx+1),*((j+1)*(nx+1)-1 for j in range(1,ny+1)),
            *range(n-2,n-nx-2,-1),*(j*(nx+1) for j in range(ny-1,0,-1))]
    faces=panels+[tuple(n+i for i in reversed(face)) for face in panels]
    faces.extend((a,b,n+b,n+a) for a,b in zip(border,border[1:]+border[:1]))
    garment_surface(cloth,verts+[v-normal*.003 for v in verts],faces,"SquadFlag")
    for u in (.05,.49,.90):
        shaft.rod(point(u,1),point(u,1)+Vector((0,0,.015)),.0047,.0047,"cuff",6)
    for distance in (-.0048,.0018):
        for h in (.31,.55):
            us=(.20,.25,.375,.48,.5,.625,.75,.77)
            applique=[]
            for u in us:
                v=h+.18*(1-max((.48-u)/.28,(u-.48)/.29))
                applique.extend((point(u,v-.071,distance),point(u,v,distance)))
            quads=[(2*i,2*i+2,2*i+3,2*i+1) for i in range(len(us)-1)]
            if distance<0:
                quads=[face[::-1] for face in quads]
            garment_surface(cloth,applique,quads,"linen_roll")


def figure():
    source=UnitMesh(ID)
    source.decal_uv,source.blended={},{}
    source.bone("Root",(0,0,0))
    source.bone("Chest",(0,.007,.302),"Root")
    source.bone("Head",(0,.004,.526),"Chest")
    chest=source.brush("Chest")
    torso(chest,STYLE,"hospitaller_standard",False,False)
    source.face_materials[:]=["ochre_coat" if tag=="smoke" else tag for tag in source.face_materials]
    headgear(source.brush("Head"),STYLE,"villager",False)
    legs(source,0,False,False,"Root",STYLE)
    riding_coat(source)
    sleeves=len(source.faces)
    grips=arms(source,0,"villager",STYLE,False)
    source.face_materials[sleeves:]=["ochre_coat" if tag=="oat" else tag for tag in source.face_materials[sleeves:]]
    for side in ("L","R"):
        arm="Arm."+side
        cap=tuple(source.groups[arm][:14])
        a,b,c=(source.vertices[i] for i in cap[:3])
        outward=source.bones[arm][0]-source.bones["Fore."+side][0]
        source.faces.append(cap if (b-a).cross(c-a).dot(outward)>0 else cap[::-1])
        source.face_materials.append("ochre_coat")
    medic_kit(chest)
    standard(source,grips["R"])
    grips=keep_human_proportions(source,0,{"Root"},0,grips)
    return source,grips


def assistance(pose,clip,palm):
    # The left hand travels to the bag, out to a patient, or up in a broad
    # invitation. Each gesture holds before returning to its original palm.
    last,offset,lean,look={
        "gather": (49,(-.030,.023,.051),14,-12),
        "build": (53,(-.015,-.106,.076),20,-8),
        "attack": (43,(.041,-.070,.207),-2,8),
    }[clip]
    for fraction,amount in ((0,0),(.16,.16),(.40,.86),(.53,1),(.66,1),(.84,.39),(1,0)):
        frame=round(1+(last-1)*fraction)
        pose.turn("Chest",frame,lean*amount,-4*amount,7*amount)
        pose.turn("Head",frame,(7 if clip!="attack" else -4)*amount,0,look*amount)
        pose.move("Root",frame,0,-.012*amount,-(.041 if clip=="build" else .009)*amount)
        place_hand(pose,frame,"L",palm,palm+Vector(offset)*amount)
        pose.turn("Standard",frame,-lean*.67*amount,1.5*amount,-4*amount)
    ground_stance(pose,last)
    return last


def animate_medic(rig,palm):
    rig.animation_data_create()
    pose=Pose(rig)
    for clip in MOVES:
        pose.begin(clip)
        if clip=="idle":
            idle(pose,"hospitaller_standard",False)
            last=73
        elif clip=="walk":
            last=walking(pose,"spearman")
            for f in range(1,last+1,3):
                step=sin(tau*(f-1)/(last-1))
                pose.turn("Arm.R",f,2*step)
                pose.turn("Fore.R",f,-step)
        elif clip=="death":
            last=collapse(pose,False)
            ground_collapse(pose,last)
        else:
            last=assistance(pose,clip,palm)
        for i in range(7):
            wave=sin(tau*i/6)
            pose.turn("Pennant",round(1+(last-1)*i/6),.9*wave,1.5*wave,4*wave)
        pose.ease()
    pose.clear()
    bpy.context.scene.frame_set(1)


def build(output_dir: Path, *, threads=2):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.threads_mode="FIXED"
    scene.render.threads=threads
    scene.render.fps=24
    output_dir=Path(output_dir)
    output_dir.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=output_dir,prefix=".hospitaller-") as work:
        scratch=Path(work)
        source,grips=figure()
        rig,parts,shift=bind_parts(source)
        body,_,tags=parts["Body"]
        apply_body_atlas(body,tags,scratch,ID,STYLE,pigments=CLOTH)
        apply_team_uv(parts["SquadFlag"][0],team_surface())
        for obj,_,_ in parts.values():
            for material in obj.data.materials:
                material.use_backface_culling=True
        animate_medic(rig,grips["L"]+shift)
        original=scratch/(ID+".glb")
        export_rigged(original,parts,texture_size=512)
        doc,_=verify_glb(original,6000)
        validate_unit(doc,ID,MOVES,parts.keys(),heraldry=False)
        staging=scratch/"atlas"
        staging.mkdir()
        packed=staging/original.name
        report=combine(original,packed,density=.67)
        doc,counts=verify_glb(packed,6000)
        part,=doc["meshes"][0]["primitives"]
        if (set(k for k in part["attributes"] if k.startswith("TEXCOORD_"))!={"TEXCOORD_0","TEXCOORD_1"}
                or part["extras"]["empireTeamColorAttribute"]!="COLOR_0.r" or report["teamTriangles"]==0):
            raise ValueError(f"{ID}: VAT flag mask or double UV contract lost")
        archive=scratch/"vat"
        bake_vat(packed,archive=archive,desktop=archive)
        publish(packed,archive/ID,output_dir)
        print(f"{ID}: {counts['triangles']} triangles, {report['teamTriangles']} flag triangles, six VAT clips",flush=True)
    return output_dir/(ID+".glb")


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    build(args.output)
