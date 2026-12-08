"""Gilt scale harness, court purple and segmented arm defences for the cataphract."""
from math import cos, sin, tau
from unittest.mock import patch

from mathutils import Vector

from unit_mesh import UnitMesh
from villagers.mounted_workwear_tack import solid_parts
from villagers.textiles import SWATCH, make_atlas


def court_cloth(rider,dye):
    with patch.dict(SWATCH,{"dye_tunic":("603747","wool")}):
        surcoat,_=make_atlas("Garnet undyed cataphract skirts",("dye_tunic",))
    for part in rider:
        index=part.data.materials.find(dye.name)
        if index>=0:
            part.data.materials[index]=surcoat


def court_armor(frames,stage):
    kit=UnitMesh("Cataphract gilt ridged helm and overlapping scale cuirass")
    head=kit.brush("Head")
    pose=frames["Head"]
    def ring(z,a,b):
        return [pose@Vector((a*cos(tau*i/14),.031+b*sin(tau*i/14),z)) for i in range(14)]
    head.sections([ring(*row) for row in ((1.673,.132,.149),(1.719,.135,.151),
                         (1.765,.108,.122),(1.848,.047,.056),(1.862,.026,.034))],
                  "helmet",(True,True))
    head.sections([ring(1.693,.137,.153),ring(1.722,.136,.151)],"fitting",(False,False))
    head.rod(pose@Vector((0,-.115,1.738)),pose@Vector((0,-.118,1.626)),.020,.011,"fitting",6)
    for side in (-1,1):
        head.plate([pose@Vector((side*x,y,z)) for x,y,z in ((.109,-.083,1.724),
                (.130,.082,1.698),(.110,.091,1.528),(.088,-.042,1.560))],
                (0,.009,0),"mail")
    chest=kit.brush("Chest")
    fit=frames["Chest"]
    for j in range(5):
        z=1.415-.058*j
        for k in range(-2,3):
            x=.077*k+.024*(j%2)
            front=-.176+.060*abs(k)/2
            chest.plate([fit@Vector((x+dx,front,z+dz)) for dx,dz in
                         ((-.040,0),(.040,0),(.037,-.050),(0,-.071),(-.037,-.050))],
                        (0,.005,0),"fitting" if (j+k)%3==0 else "helmet")
    return solid_parts(kit,False,stage)
