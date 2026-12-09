"""Re-issue the 19 iron-guild uniforms, keeping the approved bodies and motion tracks."""
from pathlib import Path
import argparse
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
sys.path.insert(0,str(HERE))
import task271_foot as foot
import task271_mounted as mounted
from regiment_rig import retain_streams
from single_mesh import Glb
from task264_land_output import publish


ROLE_GROUPS={
    "IU01": ("archer","heavy_crossbowman","halberdier","carbine_dragoon","field_pioneer","hand_cannoneer"),
    "IU02": ("hospitaller_standard","hussar_raider","king","knight","militia","monk"),
    "IU03": ("pavise_warden","petard","scout_cavalry","shield_swordsman","skirmisher","spearman","villager"),
}


def undyed_standard(glb):
    materials=glb.document["materials"]
    names=foot.joint_names(glb.document)
    # Only the archived WorkTool cloth is being returned to its original
    # canvas atlas. The new shoulder baldric keeps its own team swatch.
    cloth=[]
    for part in glb.document["meshes"][0]["primitives"]:
        if materials[part["material"]]["name"]!="MAT_TEAM_COLOR":
            continue
        attrs=part["attributes"]
        joints=glb.array(attrs["JOINTS_0"])[glb.array(attrs["WEIGHTS_0"])>0]
        if {names[j] for j in joints}=={"WorkTool"}:
            cloth.append(part)
    standard_cloth,=cloth
    standard_cloth["material"]=next(i for i,m in enumerate(materials) if m["name"]=="MAT_VAT_ATLAS")


def reissue_equipment(role,key,stage,threads):
    raw=foot.build_unit(key,stage/"source",threads)
    glb=Glb(raw)
    retain_streams(glb)
    if role=="archer":
        from task280_iron_bow import clothier_bow
        clothier_bow(glb)
    else:
        undyed_standard(glb)
    glb.write(raw)
    model=stage/(key+".glb")
    foot.combine(raw,model)
    foot.limit_material_atlases(model)
    foot.verify_glb(model,6000)
    foot.bake(model,stage/"vat"/key,30,False)


def build(role,output,scratch,threads):
    key="v2_"+role+"_ironforge_guild"
    with TemporaryDirectory(dir=scratch,prefix=role+"-") as temporary:
        stage=Path(temporary)
        if role in {"archer","hospitaller_standard"}:
            reissue_equipment(role,key,stage,threads)
        elif role in mounted.SPEED:
            mounted.build(key,stage,threads)
        else:
            foot.build(key,stage,threads)
        publish(stage/(key+".glb"),stage/"vat"/key,output)
    print("GUILD ISSUE",key,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    roles=[r for batch in ROLE_GROUPS.values() for r in batch]
    parser.add_argument("selection",nargs="+",choices=[*ROLE_GROUPS,*roles])
    parser.add_argument("--scratch",type=Path,default=HERE.parents[3]/"tmp/task-280/people")
    parser.add_argument("--output",type=Path,default=HERE/"authoring/desktop")
    parser.add_argument("--threads",type=int,default=2)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    args.scratch.mkdir(exist_ok=True,parents=True)
    for item in args.selection:
        for role in ROLE_GROUPS.get(item,(item,)):
            build(role,args.output,args.scratch,args.threads)
