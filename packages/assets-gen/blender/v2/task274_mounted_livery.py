"""Separate the riding coat and barding from the owner-coloured hems and knots."""
from math import cos, sin, tau
from unittest.mock import patch

from mathutils import Vector

from mesh import plain
from task269_mangudai import set_dye
from villagers.body import transfer_weights
from villagers.cloth_fit import panel_mesh
from villagers.textiles import SWATCH, make_atlas
from villagers.workwear_parts import surface_tree


def undyed_rider(rider,dye,east,role):
    color = ("32302c" if role=="knight" else "936f4c" if role=="scout_cavalry" else "485e7e") if east else "dbc9a6"
    with patch.dict(SWATCH,{"coat274":(color,"linen")}):
        cloth,_=make_atlas("National riding cloth",("coat274",))
    for part in rider:
        index=part.data.materials.find(dye.name)
        if index>=0:
            part.data.materials[index]=cloth


def hem(rug,dye,columns,east,heavy):
    coat=plain("Barded lacquer" if heavy and east else "Woven saddle face",
               (.115,.065,.042) if east else (.47,.37,.23),.76,metallic=.14 if heavy else 0)
    slot=len(rug.data.materials)
    rug.data.materials.append(coat)
    for face in rug.data.polygons:
        along,cross=divmod(face.index,columns)
        edge=min(cross,columns-1-cross)
        # Coloured lower hem woven around undyed lozenges; not the saddle field.
        band=2 if east else 4 if columns==12 else 5
        if edge<=band and not (edge==1 and along%3==1):
            face.material_index=0
        elif edge<=band or (heavy and east and (along+edge)%4==0):
            face.material_index=1
        else:
            face.material_index=slot


def chamfron(horse):
    surface=surface_tree(horse)
    center=Vector((-.006,-.44,.588))
    rows=[]
    for y,z,width in ((-.53,.590,.072),(-.55,.641,.086),(-.50,.697,.096),(-.44,.755,.102)):
        row=[]
        for i in range(9):
            theta=(i-4)*.18
            direction=Vector((sin(theta),-.82*cos(theta),.33))
            origin=Vector((width*sin(theta),y,z))
            hit,_,_,_=surface.ray_cast(origin+.24*direction,-direction,.40)
            row.append((hit if hit is not None else origin)+.011*direction)
        rows.append(row)
    mask=panel_mesh("Forged horse chanfron",rows)
    for face in mask.data.polygons:
        if face.normal.dot(face.center-center)<0:
            face.flip()
    mask.data.update()
    mask.data.materials.append(plain("Horse armour black lacquer",(.12,.068,.035),.47,metallic=.3))
    mask.data.materials.append(plain("Horse armour gilt edge",(.45,.28,.10),.51,metallic=.3))
    for face in mask.data.polygons:
        face.material_index=int(face.index%8 in (0,7))
    transfer_weights(horse,mask)
    return mask


def rider_gear(kit,frames,east,heavy,role):
    body=kit.brush("Chest")
    matrix=frames["Chest"]
    def at(point):
        return matrix@Vector(point)
    if east:
        points=[at(p) for p in ((-.14,-.14,1.184),(-.065,-.170,1.166),
                (.148,-.143,1.418),(.094,-.129,1.443))]
        body.plate(points,(0,.009,0),"ManePennant")
        if heavy:
            for row in range(3):
                z=1.395-.062*row
                for x in (-.124,-.045,.035,.115):
                    panel=[at(p) for p in ((x-.040,-.160,z),(x+.039,-.160,z),
                           (x+.032,-.171,z-.063),(x-.030,-.171,z-.063))]
                    body.plate(panel,(0,.006,0),"helmet")
    else:
        waist=kit.brush("Spine")
        matrix=frames["Chest"]
        sections=[]
        for z,w,d in ((.982,.176,.137),(1.003,.187,.149),(1.086,.176,.146),(1.106,.164,.134)):
            sections.append([at((w*cos(tau*i/18),.028+d*sin(tau*i/18),z)) for i in range(18)])
        waist.sections(sections,"ManePennant",(False,False))


def slung_piece(kit,bind):
    # The spare is slung clear of the right shoulder. The hand-held prop and
    # its original attack action are still present.
    torso=kit.brush("Chest")
    back=bind["Chest"][0]+Vector((.101,.126,-.035))
    toe=back+Vector((.190,.102,-.182))
    muzzle=back+Vector((-.081,.340,.405))
    torso.rod(toe,back,.032,.022,"hide",6)
    torso.rod(back,muzzle,.014,.010,"helmet",8)
    for d in (.23,.69):
        p=back.lerp(muzzle,d)
        torso.rod(p,p.lerp(muzzle,.06),.016,.016,"fitting",8,(False,False))
