"""Domestic compounds and the three retained historical Crescent town-centre plans."""
import bpy
import mesh
from task241.identity_centers import town_center
from mesh import activate
from task271_desert_kit import (
    CEDAR, EARTH, LINEN, WOOD, cap, hall, lattice, load, plank, rod, shade, steps,
    vault, wall, warm_lime, windcatch, yard,
)


def low_wall(x,y,w,d,h=.34):
    wall("Low private courtyard wall",x,y,w,d,.065,h,EARTH,.008)
    cap(x,y,w+.016,d+.016,h)


def drying(x,y,z):
    rod("Flat-roof drying rail",(x-.17,y,z+.27),(x+.17,y,z+.27),.014,WOOD,6)
    for side in (-1,1):
        rod("Rooftop rail stanchion",(x+side*.16,y,z),(x+side*.16,y,z+.3),.014,CEDAR,6)
    plank("Linen hung to dry",(x+.038,y-.018,z+.17),(.184,.024,.18),LINEN)


def house(fp,work):
    yard(fp)
    hall(-.25,.24,1.12,1.08,1.014)
    hall(.49,.48,.57,.71,.69,entry=False)
    lattice(-.59,-.30,.64,.22,.31)
    shade(.30,-.39,.92,.51,.64,.81)
    low_wall(-.81,-.48,.095,.609)
    load(-.61,-.55,.067,"jar",.12)
    load(-.41,-.60,.067,"jar",.087)
    drying(-.36,.48,1.05)


def house_tier1(fp,work):
    yard(fp,"terrain_sand")
    hall(.08,.27,1.36,1.04,.82)
    for x in (-.39,.54):
        lattice(x,-.243,.49,.18,.23)
    shade(-.32,-.44,.95,.45,.50,.70)
    load(.65,-.31,.067,"jar",.112)
    low_wall(.78,-.54,.08,.53,.28)


def house_v2(fp,work):
    yard(fp)
    hall(-.44,.24,.72,1.17,1.14)
    hall(.34,.50,.87,.59,.96)
    vault(-.44,.34,.289,1.17,.172,work)
    steps(.60,-.26,.31,.57,.68,5)
    shade(-.31,-.49,.81,.43,.65,.86)
    load(.04,-.21,.067,"jar",.115)
    low_wall(.818,.17,.08,.72,.30)


def house_v3(fp,work):
    yard(fp)
    hall(-.21,.29,1.28,.99,.96)
    windcatch(.26,.52,.35,.97,1.49)
    hall(.55,-.09,.49,.65,.66)
    shade(-.43,-.45,.78,.41,.62,.79)
    lattice(-.59,-.207,.60,.18,.27)
    low_wall(.63,-.56,.36,.078)
    drying(-.42,.48,1.)
    load(.19,-.44,.067,"jar",.11)


def house_tier3(fp,work):
    yard(fp)
    hall(-.04,.30,1.62,1.09,1.05)
    hall(-.37,.37,.76,.70,1.53,entry=False,low=1.08)
    vault(-.37,.37,.322,1.56,.243,work)
    lattice(-.37,.018,1.32,.28,.31)
    steps(.62,-.51,.36,.59,.76,5)
    low_wall(-.80,-.57,.09,.55,.41)
    shade(-.40,-.45,.97,.49,.72,.86)
    load(.19,-.35,.067,"jar",.126)


def limited_bevel(obj,radius):
    # Original six-nation authoring uses two-segment bevels even on grille bars
    # and tiny arch stones. Keep one segment only on larger architectural masses.
    if radius >= .020:
        modifier=obj.modifiers.new("Broad hand-finished corner","BEVEL")
        modifier.width=radius
        modifier.segments=1
        activate(obj)
        bpy.ops.object.modifier_apply(modifier=modifier.name)


def center(fp,work,age):
    old_bevel = mesh.apply_bevel
    mesh.apply_bevel = limited_bevel
    try:
        town_center("desert_oasis",fp,age,work,detailed=True)
    finally:
        mesh.apply_bevel = old_bevel
    lime=warm_lime(work)
    for obj in bpy.context.scene.objects:
        if obj.type=="MESH" and obj.name.startswith(("Soft, low limewashed main cap","Side dome over")):
            obj.data.materials[0]=lime


def town_center_dark(fp,work):
    center(fp,work,"dark")


def town_center_feudal(fp,work):
    center(fp,work,"feudal")


def town_center_castle(fp,work):
    center(fp,work,"castle")
