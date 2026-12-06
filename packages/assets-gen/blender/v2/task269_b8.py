"""Horse archers with national workwear, plus the true dromedary pace rider."""
from pathlib import Path
from tempfile import TemporaryDirectory

from mathutils import Vector
from task269_b7 import mount_model
import task269_b7_gear as gear
import task269_mangudai as archer
from unit_mesh import UnitMesh
from villagers.mounted_workwear_tack import solid_parts

SPEEDS={"v2_cavalry_archer_steppe_nomad":3.26,
        "v2_nomad_horse_archer_steppe_nomad":3.42,
        "v2_camel_rider_steppe_nomad":2.90}


def bow_kit(key,frames,bind,dye,scratch,palms,rider,seat,width):
    skin=next(p for p in rider if p.name.startswith("Skin"))
    pad=palms["R"]+Vector((.0088,.0154,.0077))
    pinch=min(skin.data.vertices,key=lambda v:(v.co-pad).length_squared).co.copy()
    parts=archer.rider_kit(frames,bind,dye,scratch)
    hat=next(part for part in parts if part.name.endswith(" · Leather and fittings"))
    # Lower the field archer's cap from the Mangudai's elevated fur crown.
    head=hat.vertex_groups["Head"].index
    xf=frames["Head"]; inv=xf.inverted()
    for v in hat.data.vertices:
        if not any(group.group==head for group in v.groups): continue
        p=inv@v.co
        if p.z>1.738:
            p.z=1.738+(p.z-1.738)*(.47 if key=="cavalry_archer" else .69)
            if key=="nomad_horse_archer": p.y+=.29*(p.z-1.738)
            v.co=xf@p
    hat.data.update()
    kit=UnitMesh("Mounted bow case" if key=="cavalry_archer" else "Nomad rolled travelling felt")
    if key=="cavalry_archer":
        # A spare curved leather bow case hangs behind the rider on the offside.
        c=seat+Vector((width+.015,.065,-.044))
        sections=[c+Vector((.007,.005,-.055)),c+Vector((.012,.071,-.038)),
                  c+Vector((.005,.130,.005)),c+Vector((-.005,.169,.061))]
        rod=kit.brush("Withers")
        for a,b,r1,r2 in zip(sections,sections[1:],(.017,.031,.026),(.031,.026,.016)):
            rod.rod(a,b,r1,r2,"hide",8,(False,False))
        rod.rod(sections[-2].lerp(sections[-1],.84),sections[-1],.020,.017,"fitting",8,(False,True))
    else: gear.saddle_bags(kit,seat,width,key)
    parts+=solid_parts(kit,False,scratch)
    bow,mid,rear,tails=archer.bow_and_arrow(palms,bind,scratch)
    return [*parts,*bow],(palms,mid,rear,pinch),tails


def build_unit(identity,raw_dir,threads=2):
    speed=SPEEDS[identity]
    raw=Path(raw_dir).resolve()
    raw.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=raw,prefix="frontier-") as temp:
        if identity=="v2_camel_rider_steppe_nomad":
            from task269_b8_camel import build_camel
            return build_camel(identity,speed,raw,Path(temp),threads)
        return mount_model(identity,identity[3:-len("_steppe_nomad")],speed,raw,Path(temp),threads,bow=True)
