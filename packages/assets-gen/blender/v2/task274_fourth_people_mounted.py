"""District cavalry and guild outriders: different headwear, saddle skirts and mounted profiles."""
from math import cos, sin, tau
from unittest.mock import patch

from mathutils import Vector
from mesh import plain
from task269_mangudai import set_dye
from unit_mesh import UnitMesh
from villagers.mounted_workwear_tack import solid_parts
from villagers.textiles import SWATCH, make_atlas


def riding_colors(rider,dye,roman,role):
    if roman:
        tone={"knight":"793e51","cavalry_archer":"627474","camel_rider":"a78356",
              "scout_cavalry":"a49070"}.get(role,"744452")
    else:
        tone={"knight":"514c48","carbine_dragoon":"494643","hussar_raider":"5c4c44"}.get(role,"605950")
    with patch.dict(SWATCH,{"ridingcloth":(tone,"wool")}):
        coat,_=make_atlas("District riding wool" if roman else "Guild riding wool",["ridingcloth"])
    for part in rider:
        index=part.data.materials.find(dye.name)
        if index>=0:
            part.data.materials[index]=coat


def saddle_hem(rug,columns,roman,role):
    # Stepped mosaic and guild chevrons alternate with the dyed hem.
    shade=(.21,.078,.102) if roman else (.18,.108,.067)
    fill=plain("Garnet saddle inset" if roman else "Oiled hide saddle inset",shade,.78)
    index=len(rug.data.materials)
    rug.data.materials.append(fill)
    for face in rug.data.polygons:
        along,across=divmod(face.index,columns)
        edge=min(across,columns-1-across)
        if edge<=1 or (edge==2 and (along%3 if roman else along%2)):
            face.material_index=0
        elif edge==2 or (edge==3 and along in (2,5,8)):
            face.material_index=1
        else:
            face.material_index=index


def rider_furniture(frames,bind,dye,stage,roman,role):
    kit=UnitMesh("District rider fittings" if roman else "Guild rider fittings")
    pose=frames["Head"]
    brush=kit.brush("Head")
    def ring(z,w,d,back=0):
        return [pose@Vector((w*cos(tau*i/12),.029+back+d*sin(tau*i/12),z)) for i in range(12)]
    light=role in {"scout_cavalry","cavalry_archer","camel_rider"}
    heavy=role=="knight"
    if heavy:
        levels=((1.673,.142,.157,.02),(1.707,.142,.153,.016),(1.766,.124,.142,.014),
                (1.815,.081,.114,.015),(1.855,.039,.056,.027)) if roman else (
                (1.656,.143,.190,.057),(1.694,.149,.186,.033),(1.772,.125,.154,.021),(1.810,.043,.068,.035))
    elif role=="carbine_dragoon":
        levels=((1.676,.161,.169,0),(1.695,.170,.172,0),(1.712,.134,.142,.008),(1.775,.105,.121,.022),(1.789,.075,.089,.028))
    elif light:
        levels=((1.681,.114,.128,0),(1.706,.135,.144,.006),(1.757,.099,.119,.025),
                (1.789 if roman else 1.766,.052,.071,.053))
    else:
        levels=((1.675,.137,.157,0),(1.699,.140,.158,.007),(1.78,.092,.115,.013),(1.825,.032,.051,.035))
    cap="helmet" if heavy or not light or not roman else "linen"
    brush.sections([ring(*row) for row in levels],cap)
    brush.sections([ring(1.685,levels[1][1]+.003,levels[1][2]+.004,levels[1][3]),
                    ring(1.709,levels[1][1]+.003,levels[1][2]+.003,levels[1][3])],
                   "fitting" if heavy and roman else "ManePennant",(False,False))
    if heavy:
        for side in (-1,1):
            brush.plate([pose@Vector((side*x,y,z)) for x,y,z in
                         ((.105,-.079,1.71),(.139,.064,1.69),(.108,.070,1.552),(.084,-.049,1.578))],
                        (side*.005,0,0),"mail")
    if role=="hussar_raider":
        brush.plate([pose@Vector(p) for p in ((.028,.05,1.793),(.050,.06,1.80),(.099,.141,1.944),
                    (.094,.169,1.958),(.060,.131,1.845))],(.003,0,0),"ManePennant" if roman else "linen")
    chest=kit.brush("Chest")
    matrix=frames["Chest"]
    if heavy:
        for j in range(3):
            z=1.39-.066*j
            chest.plate([matrix@Vector(p) for p in ((-.155,-.105,z),(-.044,-.158,z+.016),
                         (.126,-.137,z+.011),(.140,-.113,z-.033),(.010,-.161,z-.052),(-.135,-.116,z-.048))],
                        (0,.006,0),"mail" if roman else "helmet")
    else:
        chest.plate([matrix@Vector(p) for p in ((-.142,-.106,1.433),(-.112,-.122,1.443),
                     (.123,-.150,1.186),(.101,-.161,1.156))],(0,.007,0),"ManePennant")
    if role=="camel_rider":
        bag=kit.brush("Withers")
        for sign in (-1,1):
            o=bind["Withers"][0]+Vector((sign*.185,.24,.11))
            bag.jewel(o,(.067,.115,.082),"hide")
    if not roman:
        from task280_iron_harness import rider_harness
        rider_harness(kit,role,frames,bind)
    result=solid_parts(kit,False,stage)
    for part in result:
        if part.name.endswith("ManePennant"):
            set_dye(part,dye,part.data.polygons)
    return result
