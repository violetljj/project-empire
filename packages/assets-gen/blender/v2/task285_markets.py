"""Frostwolf's byre and shore market; an unowned road-side caravanserai."""
from math import cos, pi, sin

from building_fittings import foundation
from mesh import beam, box, material, mesh, plain, profile_z, tube
from task241.identity_centers_forms import gable
from task264_west_cart_goods import barrel
from task274_full_buildings import Site


def horse_board(x, y, z, scale, wood):
    # Carved projecting horse head: ears, sloped forehead, muzzle and open throat.
    side = [(-.24,-.22),(-.12,.02),(-.10,.24),(-.04,.18),
            (.035,.31),(.07,.17),(.20,.07),(.28,.015),(.24,-.07),
            (.11,-.055),(.035,-.035),(-.005,-.21)]
    verts = [(x+a*scale,y+d*scale,z+h*scale) for d in (-.04,.04) for a,h in side]
    n=len(side)
    mesh("Carved horse over stable entrance",verts,
         [tuple(reversed(range(n))),tuple(range(n,2*n))]+
         [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],wood,bevel=.007)


def stable(footprint,work):
    a=Site("nordic_viking",footprint,work)
    a.hall(-.20,.53,2.12,1.12,.065,.69)
    # Timber stalls extend the rear turf hall into a working paddock.
    for x in (-1.13,-.49,.15,.79):
        beam("Chamfered stall upright",(x,-.67,.07),(x,-.67,.65),.072,.081,a.wood)
        beam("Divider between loose boxes",(x,-.61,.41),(x,-.05,.41),.046,.069,a.plank)
    for x in (-.81,-.17,.47):
        box("Lower stable half door",(x,-.67,.30),(.55,.065,.39),a.plank)
        beam("Door diagonal cleat",(x-.23,-.711,.16),(x+.23,-.711,.43),.042,.026,a.wood)
    for x in (-1.21,.91):
        beam("Paddock cornice",(x,-.81,.08),(x,-.81,.90),.077,.082,a.wood)
    box("Shed eave tie",(-.15,-.81,.88),(2.25,.11,.10),a.plank)
    gable("Low split-shingle byre canopy",(-.15,-.35),2.30,.97,.91,.20,a.plank)
    horse_board(.63,-.86,1.07,1.1,a.plank)
    a.flag(-.90,-.86,.86,.205)
    # Feed trough, pegged hay rack and two small haystacks.
    for x in (-.89,-.22):
        beam("Trough leg",(x,-1.11,.07),(x,-1.11,.23),.076,.073,a.wood)
    box("Timber feed trough",(-.56,-1.11,.245),(.91,.23,.11),a.plank)
    box("Hay in the trough",(-.56,-1.11,.302),(.76,.15,.04),a.thatch,bevel=.018)
    for x,y,r in ((1.17,.54,.21),(1.10,-.10,.17)):
        profile_z("Bound winter hayrick",[(r*.87,.07),(r,.20),(r*.79,.46),(.036,.58)],
                  material("thatch_reed"),center=(x,y),sides=10,cap=True)
        profile_z("Hayrick willow binding",[(r*.966,.234),(r*.956,.258)],a.wood,center=(x,y),sides=10)


def cloth_roof(x,y,z,width,depth,high,low):
    # A sag between tied ends, rather than a flat four-corner sheet.
    for strip in range(5):
        left=x-width/2+strip*width/5
        right=left+width/5
        row=((y-depth/2,z-.17),(y-depth*.14,z+.015),(y+depth/2,z+.13))
        points=[(edge,yy,zz) for yy,zz in row for edge in (left,right)]
        points.extend(((left,y-depth/2,z-.23),(right,y-depth/2,z-.23)))
        mesh("Woven awning panel",points,[(0,1,3,2),(2,3,5,4),(6,7,1,0)],high if strip%2==0 else low)


def market(footprint,work):
    a=Site("nordic_viking",footprint,work)
    a.hall(0,.73,2.03,.86,.066,.51)
    linen=material("cloth_felt")
    sail=plain("Flax sailcloth",(.60,.50,.34),.98)
    russet=plain("Madder striped sailcloth",(.34,.135,.074),.97)
    for x,y,w,d,z in ((-.74,-.21,1.13,.77,.98),(.69,-.51,1.18,.75,.82)):
        for side in (-1,1):
            xx=x+side*(w*.46)
            beam("Market stall mast",(xx,y-d*.45,.068),(xx,y-d*.45,z-.12),.062,.06,a.plank)
            beam("Rear fork of the stall",(xx,y+d*.45,.068),(xx,y+d*.45,z+.15),.058,.059,a.plank)
        cloth_roof(x,y,z,w,d,sail,russet if x>0 else linen)
        box("Merchant's counter",(x,y-d*.29,.42),(w*.94,.31,.09),a.plank)
        for side in (-1,1):
            beam("Counter trestle",(x+side*w*.33,y-d*.29,.071),(x+side*w*.33,y-d*.29,.41),.061,.067,a.wood)
    for x,y in ((-.97,-.75),(-1.22,-.59),(.95,.30)):
        barrel(x,y,.065,.133,.31)
    for i in range(4):
        profile_z("Salted fish baskets",[(.055,.47),(.083,.54),(.074,.56)],a.wood,
                  center=(.32+i*.17,-.72),sides=8,cap=True)
    a.flag(-.75,-.64,.84,.212)
    a.flag(.70,-.91,.67,.154)


def stone_arch(name,x,y,z,width,rise,thickness,depth,stone):
    inner=width*.5
    for i in range(9):
        angle=pi*i/9+.009
        end=pi*(i+1)/9-.009
        ring=[(x+cos(t)*r,z+sin(t)*(rise+d)) for r,d,t in
              ((inner,0,angle),(inner+thickness,thickness,angle),
               (inner+thickness,thickness,end),(inner,0,end))]
        pts=[(xx,y+side*depth/2,zz) for side in (-1,1) for xx,zz in ring]
        mesh(name,pts,[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],stone)


def neutral_market(footprint,work):
    rubble=material("stone_rough")
    dressed=material("stone_ashlar")
    wood=material("wood_old_planks")
    render=material("plaster_lime")
    terracotta=plain("Sun-baked umber pantiles",(.30,.139,.077),.91)
    ochre=plain("Ochre flax canopy",(.53,.34,.12),.95)
    cream=plain("Unbleached canvas",(.64,.51,.35),.96)
    foundation("Clipped stone trading court",footprint,.052,dressed)
    # Roadside loggia: a solid rear wall but genuinely open arches on the road.
    box("Render over rear stone wall",(0,.71,.45),(1.68,.19,.79),render)
    for x in (-.79,0,.79):
        box("Arch pier",(x,.12,.30),(.145,.23,.49),rubble)
        box("Pier capital",(x,.12,.546),(.20,.25,.095),dressed)
    for x in (-.397,.397):
        stone_arch("Radial voussoir",x,.12,.574,.64,.285,.103,.22,dressed)
    gable("Trading loggia tile roof",(0,.45),1.82,.91,.971,.264,terracotta)
    cloth_roof(-.07,-.31,.74,1.42,.56,ochre,cream)
    for x in (-.73,.60):
        beam("Awning support",(x,-.61,.055),(x,-.61,.64),.050,.05,wood)
    for x,y in ((.64,-.26),(.73,-.64),(-.68,-.22)):
        barrel(x,y,.054,.108,.24)
    box("Trader's balance counter",(-.17,-.55,.25),(.62,.24,.085),wood)
    for x in (-.39,.055):
        box("Chamfered counter leg",(x,-.55,.137),(.07,.12,.181),wood)
    beam("Balance mast",(-.19,-.55,.29),(-.19,-.55,.61),.031,.03,wood)
    beam("Balance arm",(-.38,-.55,.573),(.02,-.55,.573),.027,.028,wood)
    for x in (-.36,0):
        for side in (-1,1):
            tube("Balance suspension",[(x,-.55,.564),(x+side*.059,-.55,.422)],.008,wood,sides=5)
        profile_z("Shallow brass scale",[(.028,.397),(.077,.422)],plain("Peened brass",(.39,.26,.091),.53,.46),
                  center=(x,-.55),sides=10,cap=True)
