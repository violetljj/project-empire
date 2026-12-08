"""Build national riding dress on the anatomical rider and issued horse or camel."""
import argparse
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HERE.parent),str(HERE.parents[1]/"vat")]

import bpy
from mathutils import Vector
import task269_b7 as cavalry
import task269_b7_gear as arms
import task269_b8_camel as dromedary
import task269_core_knight as knight
import task269_mangudai as bowman
import task271_mounted_gear as gear
from finish import verify_glb
from single_mesh import combine
from task264_land_output import publish
from task269_atlases import limit_material_atlases
from task269_scout import remove_pennant, scout_seat, seat_hock_weights
from task269_scout_motion import motions
from unit_mesh import UnitMesh
from vat_bake import run as bake
from villagers import mounted_workwear as mount
from villagers.mounted_workwear_tack import fit_saddle, horse_tack, measure_boots, palm, solid_parts
from villagers.textiles import make_atlas
from villagers.workwear_parts import surface_tree

# Unformed movement in tiles/s, resolved per civilization from desktop content.
SPEED = {"cataphract":2.70, "scout_cavalry":2.90, "hussar_raider":3.24, "knight":2.70,
         "cavalry_archer":2.80, "carbine_dragoon":2.90, "camel_rider":3.14, "imperial_camel":3.14}


def mounted_bow(palms, rider, bind, scratch):
    bow,mid,rear,tails=bowman.bow_and_arrow(palms,bind,scratch)
    skin=next(p for p in rider if p.name.startswith("Skin"))
    pad=palms["R"]+Vector((.0088,.0154,.0077))
    pinch=min(skin.data.vertices,key=lambda v:(v.co-pad).length_squared).co.copy()
    kit=UnitMesh("Horse archer leather quiver")
    q=kit.brush("Chest")
    lip=bind["Chest"][0]+Vector((.073,.12,.095))
    bottom=lip+Vector((-.10,.003,-.22))
    q.rod(bottom,lip,.024,.038,"hide",8)
    for dx in (-.018,0,.018):
        end=lip+Vector((dx+.021,.003,.073-abs(dx)))
        start=lip+Vector((dx,0,-.027))
        q.rod(start,end,.0024,.0022,"ash",5)
        q.rod(end-Vector((.005,0,.020)),end,.006,.002,"linen",5)
    return bow+solid_parts(kit,False,scratch),(palms,mid,rear,pinch),tails


def create(identity, stage, threads, livery=False):
    roman=identity=="v2_cataphract_byzantine_med"
    east=identity.endswith("_east_asia")
    style=next(s for s in ("byzantine_med","ironforge_guild","east_asia","desert_oasis") if identity.endswith("_"+s))
    district=style=="byzantine_med"
    fourth=(district or style=="ironforge_guild") and not roman
    key=identity.removeprefix("v2_").removesuffix("_"+style)
    speed=2.90 if district and key=="camel_rider" else SPEED[key]
    camel=key in ("camel_rider","imperial_camel")
    heavy=key in ("knight","imperial_camel","cataphract")
    if camel: bind,legs,heights,cache=dromedary.camel_body(stage)
    repaired=east and livery and key in {"knight","scout_cavalry","carbine_dragoon"}
    human,donor=cavalry.open_human(threads)
    dye,_=make_atlas("Woven regimental field",("team",))
    rider=gear.riding_coat(donor,human,dye,east or district)
    if livery:
        import task274_mounted_livery as wardrobe
        wardrobe.undyed_rider(rider,dye,east,key)
    if fourth:
        import task274_fourth_people_mounted as riding_issue
        riding_issue.riding_colors(rider,dye,district,key)
    if roman:
        from task274_cataphract import court_cloth
        court_cloth(rider,dye)
    bpy.data.objects.remove(human,do_unlink=True)
    if camel:
        with bpy.data.libraries.load(str(cache),link=False) as (_,dst):
            dst.objects=["Dromedary · source hide"]
        body,=dst.objects
        bpy.context.scene.collection.objects.link(body)
        y=bind["Withers"][0].y+.34
        seat=surface_tree(body).ray_cast(Vector((0,y,1.7)),Vector((0,0,-1)),2)[0]+Vector((0,0,.020))
        mount.seat_rider(donor,True)
    else:
        body,bind,point=mount.load_horse(False)
        if roman or (heavy and (repaired or fourth)):
            from task274_cavalry_repair import dark_horse
            dark_horse(body)
        seat_hock_weights(body)
        mount.reduce(body,2240 if key=="cavalry_archer" else 2340)
        # The captured cheek is on the head, not the withers. A few source
        # vertices at the mandible inherit barrel weight, collapsing the skin
        # when the head folds in the death clip. Retain genuine neck blending.
        head=body.vertex_groups["HorseHead"]
        barrel=body.vertex_groups["Withers"]
        for vertex in body.data.vertices:
            weights={g.group:g.weight for g in vertex.groups}
            h,w=weights.get(head.index,0),weights.get(barrel.index,0)
            # This skin's under-jaw ring on the district knight still carries
            # 39-71% barrel weight and collapses at walk/run frame 4.
            x,y,z=vertex.co
            jaw_ring=district and key=="knight" and abs(x)<.059 and -.475<y<-.400 and .414<z<.503
            if w>0 and ((h>.62 and y<-.33) or (jaw_ring and h>0)):
                head.add([vertex.index],h+w,"REPLACE")
                barrel.remove([vertex.index])
        seat,width=fit_saddle(body,bind)
        if heavy or key in ("cavalry_archer","carbine_dragoon"):
            mount.seat_rider(donor,heavy)
        else:
            scout_seat(donor)
        if key=="carbine_dragoon":
            for side,hand,sign in (("R",(.105,-.255,1.340),-1),("L",(.145,-.580,1.326),1)):
                mount.reach(donor,("Arm."+side,"Fore."+side),Vector(hand),Vector((.50*sign,.09,-1)))
                mount.point_bone(donor.pose.bones["Hand."+side],Vector((.12*sign,-.68,-.64)))
    for action in list(bpy.data.actions): bpy.data.actions.remove(action)
    joints,frames=mount.bake_seat(donor,rider,seat)
    bind.update(joints)
    if camel:
        tack,rigging=dromedary.saddle_tack(body,bind,frames,seat,dye)
        # The khanate saddle's tamga is not the oasis emblem.
        for part in tack[:]:
            if "chevron" in part.name:
                tack.remove(part)
                bpy.data.objects.remove(part,do_unlink=True)
        binding,_=make_atlas("Undyed saddle-woven wool",("linen",))
        for felt in (part for part in tack if "swept flank" in part.name):
            felt.data.materials.append(binding)
            if fourth:
                from mesh import plain
                felt.data.materials.append(plain("Oxide-garnet camel side blanket",(.23,.098,.115),.76))
            for face in felt.data.polygons:
                row, depth=divmod(face.index,5)
                if fourth:
                    # The two vertical flanks are separate from the saddle-top felt.
                    face.material_index=0 if depth==4 or (depth==3 and row%3==1) else 1 if depth==3 else 2
                elif depth==4 or (depth==2 and row in (2,5,8)):
                    face.material_index=1
        if livery:
            rug=next(part for part in tack if "striped saddle felt" in part.name)
            wardrobe.hem(rug,dye,12,east,heavy)
        if fourth:
            rug=next(part for part in tack if "striped saddle felt" in part.name)
            riding_issue.saddle_hem(rug,12,district,key)
        tack+=solid_parts(rigging,False,stage)
    else:
        tack=horse_tack(body,point,seat,width,measure_boots(rider),bind,frames,False,stage)
        old=tack.pop(0)
        textile=[]
        if roman or (repaired and heavy):
            from task274_cavalry_repair import barding
            textile=barding(body,seat,dye,gilt=roman)
        elif not (repaired and key=="scout_cavalry"):
            rug=gear.national_rug(body,seat,dye,east)
            if livery:
                wardrobe.hem(rug,dye,16,east,heavy)
            elif fourth:
                riding_issue.saddle_hem(rug,16,district,key)
            textile.append(rug)
        if roman or ((livery or fourth) and heavy):
            from task274_mounted_livery import chamfron
            textile.append(chamfron(body))
        bpy.data.objects.remove(old,do_unlink=True)
        for part in tack[:]:
            if " · Decal" in part.name or "ManePennant" in part.name:
                tack.remove(part)
                bpy.data.objects.remove(part,do_unlink=True)
            elif "Leather and fittings" in part.name:
                remove_pennant(part)
        tack.extend(textile)
    palms={s:palm(frames,s) for s in ("R","L")}
    if roman:
        from task274_cataphract import court_armor
        kit=court_armor(frames,stage)
    elif fourth:
        kit=riding_issue.rider_furniture(frames,bind,dye,stage,district,key)
    else:
        kit=gear.fittings(frames,bind,dye,stage,east,heavy,key,livery)
    bags=UnitMesh("Saddle furniture")
    tails={}
    if key=="cavalry_archer":
        parts,controls,tails=mounted_bow(palms,rider,bind,stage)
        kit+=parts
    elif heavy or camel:
        kit.append(arms.source_lance(palms["R"]))
        if heavy: cavalry.pauldrons(bags,bind)
    elif key=="carbine_dragoon":
        arms.carbine(bags,palms,bind)
        if livery:
            wardrobe.slung_piece(bags,bind)
    else:
        kit.append(arms.sabre(palms["R"]))
        if key=="hussar_raider": arms.saddle_bags(bags,seat,width,key)
    if bags.faces: kit+=solid_parts(bags,False,stage)
    model,rig=cavalry.merge_rig(identity,[*rider,body,*tack,*kit],bind,dye,stage,tails)
    if camel:
        dromedary.camel_animations(rig,legs,heights,speed)
    else:
        if key=="cavalry_archer": bowman.animate(rig,*controls)
        elif heavy: knight.base_clips(rig)
        elif key=="carbine_dragoon": cavalry.dragoon_clips(rig,speed)
        else: motions(rig,speed)
        for name in ("walk","run"): cavalry.stride(rig,name,speed,key=="cavalry_archer")
    out=stage/"skinned.glb"
    if key in {"knight","cataphract"}:
        cavalry.stride(rig,"box_stride",knight.BOX_SPEED)
        source=stage/"pre-formation.glb"
        cavalry.export(model,rig,source)
        cavalry.formation(source,out,stage)
    else: cavalry.export(model,rig,out)
    return out


def build(identity,output,threads,livery=False):
    output=Path(output).resolve()
    output.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=output,prefix=".riding-") as tmp:
        stage=Path(tmp)
        raw=create(identity,stage,threads,livery)
        if livery:
            from task271_foot_source import copy_actions
            copy_actions(raw,HERE/"authoring/desktop"/(identity+".glb"))
        packed=stage/(identity+".glb")
        combined=combine(raw,packed)
        limit_material_atlases(packed)
        doc,counts=verify_glb(packed,6000)
        if not combined["teamTriangles"] or counts["uvSets"]!=2:
            raise ValueError((identity,counts))
        expected={"idle","walk","run","attack","death"}
        if identity.startswith(("v2_knight_","v2_cataphract_")): expected|={"charge","recoil"}
        assert {a["name"] for a in doc["animations"]}==expected,identity
        bake(packed,stage/"vat",30,False)
        publish(packed,stage/"vat",output)
        print("PUBLISHED",identity,counts,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id",required=True)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--threads",type=int,default=2)
    parser.add_argument("--livery",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    build(args.id,args.root,args.threads,args.livery)
