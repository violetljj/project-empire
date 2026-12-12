"""Watered fields, trade routes and the crafts which feed a Crescent town."""
from math import cos, pi, sin, tau

from mesh import beam, mesh, plain, profile_z
from task263_eco import prism
from task271_desert_kit import (
    CEDAR, EARTH, LINEN, ROPE, STONE, WOOD, cap, door, drum, hall, lattice,
    load, pennant, plank, rod, shade, sign, vault, wall, wheel_x, windcatch, yard,
)


def palm(x,y,z,rise):
    profile_z("Layered bark of date palm",[(.073,z),(.095,z+.31),(.065,z+rise*.87),(.10,z+rise)],
              "wood_bark",center=(x,y),sides=9,cap=True)
    green=plain("Dusty sage palm leaf",(.155,.245,.090),.79)
    for i in range(11):
        a=tau*i/11
        length=.44+.09*(i%3)
        width=.073
        verts=[]
        for j in range(7):
            u=j/6
            px=x+cos(a)*length*u
            py=y+sin(a)*length*u
            h=z+rise+.15*sin(u*pi)-.14*u*u
            side=width*sin(pi*u)*(.80 if j%2 else 1)
            for o in (-side,0,side):
                verts.append((px+sin(a)*o,py-cos(a)*o,h-abs(o)*.65))
        mesh("Segmented date frond",verts,[(3*j+k,3*j+k+3,3*j+k+4,3*j+k+1)
             for j in range(6) for k in range(2)],green,smooth=True)
    for i in range(4):
        a=tau*i/4
        load(x+.09*cos(a),y+.09*sin(a),z+rise-.20,"jar",.053)


def farm(fp,work):
    yard(fp,"terrain_desert_gravel")
    crop=plain("Ripening barley in irrigated beds",(.39,.34,.10),.90)
    water=plain("Narrow irrigation water",(.043,.166,.147),.27,.10)
    for y in (-1.15,-.50,.15,.80):
        wall("Raised loam planting bed",-.12,y,2.22,.40,.064,.143,"terrain_dry_track")
        for i in range(15):
            x=-1.13+i*.144
            z=.33+.067*((i*3+int(y*10))%4)/3
            verts=[(x-.064,y-.06,.14),(x+.033,y-.14,z),(x+.012,y-.027,.14),
                   (x-.020,y+.048,z+.04),(x+.06,y+.088,.14),(x+.085,y+.12,z-.017)]
            mesh("Heads of tile-row barley",verts,[(0,1,2),(2,3,4),(4,5,2)],crop)
        plank("Open irrigation rill",(-.12,y+.262,.075),(2.23,.083,.017),water)
    plank("Header canal",(1.13,-.112,.076),(.088,2.75,.019),water)
    palm(-.87,.91,.14,1.21)
    pennant(work,1.08,-.95,.60,.23,.07)


def lumber_camp(fp,work):
    yard(fp,"terrain_dry_litter")
    shade(-.23,.39,1.12,.67,.78,1.00)
    for y,count in ((-.58,4),(-.39,3),(-.22,2)):
        for i in range(count):
            p=(i-(count-1)*.5)*.137
            rod("Trimmed palm trunk",(-.74,y+p*.08,.14+i*.055),(.44+(i%2)*.085,y+p*.08,.14+i*.055),
                .074,"wood_bark",9)
    for x in (.42,.72):
        for s in (-1,1):
            beam("Sawhorse legs",(x,-.17+s*.12,.075),(x,.05-s*.04,.55),.058,.061,WOOD,bevel=0)
    plank("Saw sawyer's table top",(.56,-.07,.56),(.75,.23,.10),CEDAR)
    prism("Crosscut saw blade",[(-.27,.76),(.25,.67),(.25,.74),(-.25,.83)],(.57,-.08),(1,0),.018,"metal_iron")
    for i in range(5):
        plank("Sawn planks drying at rear",(.22,.68,.096+i*.049),(1.10,.20,.036),CEDAR)


def mining_camp(fp,work):
    yard(fp,"terrain_dry_rock")
    for x in (-.48,.48):
        beam("Timber A-frame upright",(x,-.31,.09),(x*.53,.10,1.31),.093,.104,WOOD,bevel=0)
        beam("Headframe rear support",(x,.64,.08),(x*.53,.09,1.31),.09,.09,WOOD,bevel=0)
    rod("Windlass head axle",(-.39,.1,1.24),(.48,.1,1.24),.060,CEDAR,9)
    wheel_x(.43,.1,1.24,.18)
    plank("Black opening of timber-lined mine shaft",(0,.05,.085),(.76,.69,.027),WOOD)
    for x in (-.40,.40):
        plank("Timber shaft collar",(x,.04,.13),(.087,.80,.11),CEDAR)
    rod("Hoist line",(0,.10,.32),(0,.10,1.25),.011,ROPE,5)
    drum("Iron ore kibble",0,.10,.144,.14,.20,"metal_iron")
    for i in range(7):
        x=-.60+.16*(i%4)
        y=-.56+.18*(i//4)
        profile_z("Heap of broken ore",[(.146,.07),(.112,.17),(.032,.25+(i%3)*.026)],
                  "terrain_cliff",center=(x,y),sides=5,cap=True)
    shade(.62,.58,.55,.52,.53,.69,3)


def mill(fp,work):
    yard(fp)
    # Persian vertical-axis windmill: the wind slots and upright rotor differ
    # from the four radial sails on western mills.
    drum("Masonry grinding chamber",-.20,.13,.54,.065,.71,EARTH)
    wall("Wind scoop rear baffle",-.20,.43,.99,.24,.76,1.91)
    for x in (-.65,.23):
        wall("Tall wind scoop cheek",x,.19,.17,.62,.76,1.89)
    cap(-.21,.31,1.11,.55,1.92)
    rod("Mill drive/vertical axle",(-.20,.00,.73),(-.20,.00,1.91),.044,WOOD)
    for z in (.815,1.009,1.691,1.859):
        rod("Mill drive/collar",(-.2,0,z-.026),(-.2,0,z+.026),.078,CEDAR)
    for i in range(6):
        a=tau*i/6
        # The tips have to clear the rear baffle through a full revolution.
        px,py=-.2+.272*cos(a),.272*sin(a)
        for z in (1.04,1.66):
            rod("Mill drive/radial frame",(-.2,0,z),(px,py,z),.023,CEDAR,6)
        rod("Mill drive/leading edge",(px,py,1.03),(px,py,1.67),.016,WOOD,6)
        for j in range(4):
            def at(u):
                r=.067+.205*u
                bend=.039*sin(pi*u)
                return (-.2+r*cos(a)-bend*sin(a),r*sin(a)+bend*cos(a),1.35)
            beam("Mill drive/bowed sail",at(j/4),at((j+1)/4),.012,.604,LINEN,bevel=0)
    for x in (-.65,.23):
        for z in (.85,1.71):
            plank("Scoop tie",(x,-.134,z),(.185,.036,.076),CEDAR)
    door(-.20,-.405,.067,.35,.54)
    shade(.57,-.38,.61,.52,.59,.76,3)
    for i in range(3):
        load(.44+(i%2)*.20,-.35+i//2*.20,.07)


def granary(fp,work):
    yard(fp)
    for x,y,r,h in ((-.37,.33,.40,1.20),(.43,.37,.35,1.01),(-.43,-.40,.29,.81)):
        profile_z("Tapered mud-brick grain silo",[(r*.92,.067),(r,.18),(r*.93,h*.79),(r*.69,h*.95),
                  (r*.38,h)],EARTH,center=(x,y),sides=16,cap=True)
        drum("Round palmwood silo hatch",x,y,r*.38,h,.08,CEDAR)
        plank("Small grain outlet",(x,y-r*.94,.37),(.14,.039,.22),WOOD)
    for x in (-.66,-.52):
        rod("Ladder stile",(x,-.11,.075),(x,.065,1.19),.015,WOOD,5)
    for i in range(7):
        rod("Rope ladder rung",(-.66,-.11+.022*i,.17+.14*i),(-.52,-.11+.022*i,.17+.14*i),.011,CEDAR,5)
    shade(.44,-.45,.70,.49,.66,.85,3)
    for x in (.28,.52):
        load(x,-.53,.07,r=.12)


def guild_hall(fp,work):
    yard(fp)
    hall(-.20,.35,1.98,1.22,1.54)
    hall(.84,.66,.69,.71,1.83,entry=False)
    windcatch(.84,.66,.40,1.85,2.37)
    for x in (-.84,.40):
        lattice(x,-.26,1.05,.34,.41)
    # Draper's guild: a true standing loom and rows of suspended dyed skeins.
    for x in (-1.11,-.22):
        beam("Loom upright",(x,-.77,.08),(x,-.64,1.21),.075,.086,WOOD,bevel=0)
    for z in (.32,1.09):
        rod("Loom beam",(-1.15,-.67,z),(-.18,-.67,z),.057,CEDAR)
    for i in range(15):
        x=-1.03+i*.053
        rod("Exposed linen warp",(x,-.67,.33),(x,-.67,1.07),.008,LINEN,4)
    plank("Part-woven striped cloth",(-.67,-.689,.49),(.73,.026,.31),LINEN)
    shade(.72,-.55,1.00,.69,.91,1.14)
    sign(work,.54,-.311,1.30,.22)


def caravanserai_palace(fp,work):
    yard(fp)
    # Inn court enclosed on three sides; the high entrance iwan is open,
    # unlike the single storefront awning on the ordinary market.
    hall(0,.92,2.39,.65,1.47)
    for sx in (-1,1):
        hall(sx*.99,.12,.52,1.24,1.09,entry=False)
        vault(sx*.99,.49,.233,1.13,.26,work)
    for px in (-.59,.59):
        wall("Monumental iwan jamb",px,-.76,.34,.65,.067,2.18)
    from task271_desert_buildings import portal
    portal("Travellers' vaulted entrance",(0,-.73),(1,0),.84,.067,1.30,.62,2.12,.53)
    cap(0,-.73,1.53,.72,2.19)
    sign(work,0,-1.019,2.03,.19)
    shade(-.89,-.70,.51,.56,.80,1.02,3)
    drum("Stone trough in the wayfarers' court",.29,.12,.22,.067,.22,STONE)
    for x in (.72,1.05):
        load(x,-.84,.07,"jar",.113)


def mercenary_arrival(fp,work):
    # No yard or building plinth: four weighted guy anchors define a reversible
    # marker envelope, leaving the terrain visible around the mobile pay wagon.
    for sx,sy in ((-1,-1),(-1,1),(1,-1),(1,1)):
        plank("Small weighted guy anchor",(sx*(fp[0]/2-.068),sy*(fp[1]/2-.064),.044),
              (.136,.128,.088),STONE)
        rod("Tent cord to the wagon",(sx*(fp[0]/2-.068),sy*(fp[1]/2-.064),.075),
            (sx*.42,sy*.54,1.11),.008,ROPE,5)
    for x in (-.45,.45):
        for y in (-.36,.36):
            wheel_x(x,y,.255,.238)
    for y in (-.36,.36):
        rod("Carriage axle",(-.50,y,.255),(.50,y,.255),.043,WOOD)
    plank("Mobile pay-cart floor",(0,.03,.43),(.85,1.12,.13),CEDAR)
    for x in (-.393,.393):
        plank("Latticed luggage side",(x,.03,.585),(.061,1.06,.23),WOOD)
    shade(0,.03,.95,1.22,1.05,1.29,7)
    for x in (-.29,.29):
        beam("Raised draw-cart shaft",(x,-.45,.42),(x,-.88,.24),.040,.044,CEDAR,bevel=0)
    for x in (-.23,.10):
        load(x,-.11,.50,"sack",.13)
    pennant(work,.20,.43,1.94,.46,.52)
    sign(work,0,-.55,.62,.22)
