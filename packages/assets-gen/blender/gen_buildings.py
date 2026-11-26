"""West-European dark and feudal buildings for Project Empire. Front is Blender -Y."""

import math
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_utils import add_socket, export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from building_craft import (Joinery, barrel, doorway, fence, palette, pennant, plot,
                            ridge_cloth, roof, shield, timber_hall, window)


def cottage(g, feudal):
    timber_hall(g, -.10,.105,1.20,1.26, 1.07 if feudal else .86, .58, feudal)
    ridge_cloth(g,-.10,-.29,1.07 if feudal else .86,1.34,.58,.275 if feudal else .25)
    fy = -.525
    doorway(g, -.10,fy,.115,.28,.57)
    if feudal:
        for x in (-.49,.28):
            window(g,x,fy-.013,.50,.21,.27)
        # Tapered masonry chimney and alternating limestone capstone courses.
        g.box(.29,.48,1.19,.22,.24,.64,"slate")
        for i in range(4):
            g.box(.29+(-1)**i*.026,.355,1.30+i*.123,.15,.018,.070,"stone")
        g.box(.29,.48,1.79,.27,.29,.078,"lightstone")
        g.box(.29,.48,1.868,.18,.20,.037,"dark")
        shield(g,-.10,fy-.041,1.085,.22,.27)
        barrel(g,.65,-.31,.085,.137,.315)
        g.box(.58,.12,.085,.37,.44,.17,"stone")
        g.box(.59,.12,.255,.32,.40,.07,"lightstone")
    else:
        window(g,.29,fy-.018,.40,.22,.20)
        shield(g,-.10,fy-.030,.873,.22,.25)
        # Eave-high stack of split firewood and woven wattle along the path.
        for i in range(3):
            for j in range(3-i):
                xx=.60 + (j+i*.5)*.103
                zz=.14+i*.093
                g.stick((xx,-.35,zz),(xx,.19,zz),.106,"wood",n=7)
                g.stick((xx,-.365,zz),(xx,-.347,zz),.088,"sap",n=7)
        fence(g,(-.73,-.60),(-.73,-.08),3,.25)
    for i in range(3):
        g.box(-.09+i*.036,-.63-i*.105,.085,.32-i*.032,.090,.018,"stone")


def lumber(g):
    # Open-sided cruck shelter behind the sawhorses.
    for x in (-.68,.57):
        for y in (.10,.68):
            g.box(x,y,.084,.093,.10,.75,"wood")
            g.stick((x,y,.57),(x+(-.16 if x>0 else .16),y,.81),.068,"oak")
    roof(g,-.055,.39,.83,1.50,.89,.43,"thatch")
    g.box(-.055,.65,.15,1.26,.07,.15,"oak")
    for i in range(3):
        for j in range(3-i):
            x=-.64+(j+i*.5)*.208
            z=.18+i*.164
            g.stick((x,-.77,z),(x,.16,z),.208,"wood",n=8)
            g.stick((x,-.78,z),(x,-.768,z),.177,"sap",n=8)
            g.stick((x,-.785,z),(x,-.778,z),.083,"oak",n=7)
    for y in (-.59,-.12):
        for side in (-1,1):
            g.stick((.42+side*.20,y,.088),(.42-side*.12,y,.45),.069,"wood")
    g.stick((.42,-.76,.41),(.42,.01,.41),.22,"oak",n=8)
    g.stick((.42,-.768,.41),(.42,-.758,.41),.19,"sap",n=8)
    # Buck saw's long bow handles and the serrated blade straddling its log.
    g.stick((.22,-.39,.40),(.22,-.39,.76),.038,"oak")
    g.stick((.67,-.39,.40),(.67,-.39,.76),.038,"oak")
    g.stick((.22,-.39,.70),(.67,-.39,.70),.038,"oak")
    g.box(.445,-.39,.47,.48,.024,.06,"metal")
    for i in range(8):
        x=.22+i*.058
        g.front([(x,.475),(x+.052,.475),(x+.015,.444)],-.411,.023,"iron")
    pennant(g,.49,.62,.83,.60,.26)


def mining(g):
    # Cut into the hillside, with layered stone shelves framing a recessed adit.
    for x in (-.52,.49):
        for z,r,mat in ((.085,.38,"slate"),(.35,.35,"stone"),(.56,.29,"lightstone")):
            g.pillar(x,.45,z,r,r*.80,.27,mat,7,angle=x+z)
    g.front([(-.73,.085),(.73,.085),(.65,.74),(.32,1.12),(-.26,1.16),(-.69,.75)],
            .40,.40,"slate")
    g.front([(-.35,.09),(.35,.09),(.35,.70),(.23,.84),(-.21,.84),(-.35,.69)],.15,.30,"dark")
    for s in (-1,1):
        g.stick((s*.385,.095,.10),(s*.315,.095,.88),.14,"wood")
        g.stick((s*.37,.082,.58),(s*.14,.082,.91),.084,"sap")
    g.box(0,.095,.825,.98,.20,.16,"oak")
    roof(g,0,.42,1.00,1.09,.74,.25,"thatch")
    for i in range(7):
        g.box(-.04,-.76+i*.16,.09,.66,.072,.045,"wood")
    for x in (-.24,.16):
        g.box(x,-.27,.136,.046,1.14,.044,"iron")
    # Flared ore tub with wrought rims, rail wheels and exposed pale ore.
    for x in (-.25,.17):
        for y in (-.63,-.32):
            g.stick((x-.025,y,.24),(x+.025,y,.24),.183,"iron",n=8)
    loops = [[(-.04+a*w,-.47+b*d,z) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
             for w,d,z in ((.20,.20,.26),(.29,.27,.52))]
    g.rings(loops,"oak")
    for z,w,d in ((.29,.445,.445),(.49,.578,.53)):
        g.box(-.04,-.47,z,w,d,.032,"iron")
    for x,y,z,r in ((-.16,-.55,.50,.12),(.10,-.50,.51,.13),(-.07,-.34,.50,.11),
                       (-.07,-.47,.56,.105)):
        g.pillar(x,y,z,r,r*.45,.12,"lightstone" if x<0 else "slate",6)
    barrel(g,.65,-.19,.087,.12,.24)
    pennant(g,-.69,.24,.43,.89,.26)


def windmill(g):
    g.pillar(0,.08,.083,.55,.48,.56,"slate",8)
    g.pillar(0,.08,.59,.49,.375,.72,"plaster",8)
    for i in range(8):
        a=math.pi/8+i*math.tau/8
        g.stick((.49*math.cos(a),.08+.49*math.sin(a),.60),
                (.376*math.cos(a),.08+.376*math.sin(a),1.31),.068,"wood")
    for z,r in ((.57,.52),(.99,.445),(1.30,.425)):
        g.pillar(0,.08,z,r,r*.98,.065,"oak",8)
    # Octagonal cap with two stepped roof courses.
    for z,r1,r2,h,m in ((1.37,.52,.35,.23,"tile"),(1.585,.375,.13,.32,"red"),
                         (1.89,.145,.049,.13,"ember")):
        g.pillar(0,.08,z,r1,r2,h,m,8)
    g.pillar(0,.08,2.01,.054,.012,.13,"brass",6)
    doorway(g,0,-.415,.13,.25,.44)
    g.stick((0,-.34,1.20),(0,-.63,1.20),.17,"wood",n=10)
    for i in range(4):
        x=-.51-i*.066
        y=.39-(i%2)*.19
        g.pillar(x,y,.086,.105,.13,.19,"linen",7)
        g.pillar(x,y,.27,.13,.043,.10,"linen",7)
        g.pillar(x,y,.365,.048,.05,.025,"wood",7)
    pennant(g,.51,.38,.09,.88,.27)


def make_windshaft(materials):
    rotor = Joinery()
    x,y,z=0,-.56,1.20
    # Slightly canted sailcloth bellies are bounded by spars and horizontal reef points.
    for i in range(4):
        theta=.43+i*math.pi/2
        def at(r,w,dy=0):
            return (x+math.sin(theta)*r+math.cos(theta)*w, y+dy,
                    z+math.cos(theta)*r-math.sin(theta)*w)
        rotor.stick(at(.05,0,-.02),at(.845,0,-.02),.044,"wood",.028)
        outer=[at(.28,.025),at(.79,.025),at(.82,.215,-.024),at(.33,.184,-.024)]
        rotor.rings([outer,[(a,b+.016,c) for a,b,c in outer]],"linen")
        stripe=[at(.64,.026,-.028),at(.74,.026,-.028),at(.761,.21,-.033),at(.66,.203,-.033)]
        rotor.rings([stripe,[(a,b+.011,c) for a,b,c in stripe]],"team")
        rotor.stick(at(.28,.181,-.04),at(.82,.215,-.04),.023,"oak")
        for r in (.32,.47,.62,.78):
            rotor.stick(at(r,-.015,-.047),at(r,.221,-.047),.020,"oak")
    rotor.stick((x,y-.086,z),(x,y+.06,z),.144,"brass",n=10)
    mesh = rotor.object("Canvas_Sails",materials)
    pivot = add_socket("Mill_Axle",(x,y,z))
    mesh.parent = pivot
    mesh.location=(-x,-y,-z)
    # Keep local mesh data in plot space while rotating around the actual windshaft.
    # One revolution in 4 seconds; linear keys prevent a visible pause at the seam.
    scene = bpy.context.scene
    scene.render.fps=24
    for frame in (0,24,48,72,96):
        pivot.rotation_euler[1]=frame/96*math.tau
        pivot.keyframe_insert(data_path="rotation_euler",index=1,frame=frame)
    action = pivot.animation_data.action
    action.name="idle"
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for curve in bag.fcurves:
                    for key in curve.keyframe_points:
                        key.interpolation="LINEAR"
    scene.frame_start=0
    scene.frame_end=96
    scene.frame_set(0)


def weapon_rack(g,x,y):
    for dx in (-.28,.28):
        g.stick((x+dx,y-.12,.085),(x+dx,y+.045,.57),.065,"wood")
        g.stick((x+dx,y+.16,.085),(x+dx,y+.035,.51),.058,"wood")
    g.box(x,y+.038,.47,.68,.071,.069,"oak")
    for i in range(4):
        px=x-.20+i*.14
        h=.91+.09*(i%2)
        g.stick((px,y-.14,.105),(px,y+.13,h),.026,"oak",n=5)
        g.stick((px,y+.13,h),(px,y+.18,h+.16),.075,"metal",.004,n=4)


def barracks(g, feudal):
    if feudal:
        timber_hall(g,-.32,.45,1.52,1.37,1.15,.64,True)
        doorway(g,-.31,-.234,.13,.41,.74)
        for xx in (-.83,.21):
            window(g,xx,-.25,.59,.27,.33)
        # Stone corner drum and contrasting dark loopholes.
        g.pillar(.70,.56,.083,.46,.40,1.23,"stone",8)
        for h in (.23,.70,1.26):
            g.pillar(.70,.56,h,.447,.44,.070,"slate",8)
        g.pillar(.70,.56,1.32,.48,.48,.135,"lightstone",8)
        for i in range(8):
            a=i*math.tau/8
            g.box(.70+.36*math.cos(a),.56+.36*math.sin(a),1.45,.15,.15,.17,"stone")
        g.box(.70,.156,.72,.06,.033,.23,"dark")
        pennant(g,.60,.38,1.42,.77,.54)
        shield(g,.70,.094,.55,.33,.50)
        shield(g,-.31,-.275,1.16,.32,.35)
        fence(g,(-1.14,-1.07),(-.56,-1.07),3,.34)
    else:
        # A lower thatch longhouse, pointed yard palisade and drill effigy.
        timber_hall(g,-.33,.48,1.51,1.26,.89,.61,False)
        doorway(g,-.35,-.15,.12,.33,.60)
        shield(g,-.34,-.20,.90,.27,.32)
        for i in range(11):
            y=-1.08+i*.223
            h=.51+.055*(i%3)
            g.stick((-1.20,y,.084),(-1.20,y,h),.17,"oak" if i%3 else "wood",n=6)
            g.stick((-1.20,y,h),(-1.20,y,h+.14),.17,"sap",.012,n=6)
        for y in (-.53,.53):
            g.box(-1.095,y,.28,.067,1.11,.085,"wood")
        g.stick((.82,.67,.09),(.82,.67,1.24),.10,"oak",n=7)
        g.stick((.55,.67,.89),(1.09,.67,.89),.085,"wood",n=7)
        g.pillar(.82,.67,.65,.154,.19,.34,"straw",8)
        g.pillar(.82,.67,.99,.12,.10,.18,"wheat",8)
        pennant(g,-1.10,-.84,.35,1.23,.52)
    weapon_rack(g,.68,-.81)
    for i in range(2):
        barrel(g,-.90+i*.28,-.40,.084,.13,.30)
    add_socket("SOCKET_RALLY",(-.15,-1.21,.085))


def target(g,x,y,s):
    z=.76*s+.08
    for a,b in [((x-.29*s,y-.11,.086),(x+.10*s,y+.025,z+.19*s)),
                ((x+.29*s,y-.11,.086),(x-.10*s,y+.025,z+.19*s)),
                ((x,y+.32*s,.086),(x,y+.04,z+.07*s))]:
        g.stick(a,b,.065*s,"oak")
    for i,(radius,mat) in enumerate(((.36,"rush"),(.306,"wheat"),(.223,"oxblood"),
                                      (.145,"linen"),(.074,"oxblood"))):
        yy=y-.021*i
        g.stick((x,yy-.035,z),(x,yy+.04,z),radius*2*s,mat,n=14)
    # One sunk practice arrow provides a diagonal silhouette at map scale.
    g.stick((x+.049*s,y-.36*s,z-.04*s),(x+.07*s,y-.125,z+.06*s),.018,"wood",n=4)
    g.stick((x+.049*s,y-.36*s,z-.04*s),(x+.056*s,y-.29*s,z-.019*s),.046,"linen",.01)


def archery(g):
    # A long, airy shooting gallery opposite a stepped line of straw butts.
    for x in (-1.11,.16):
        for y in (.35,1.025):
            g.box(x,y,.083,.105,.105,.97,"wood")
            g.stick((x,y,.77),(x+(.18 if x<0 else -.18),y,1.04),.078,"oak")
    roof(g,-.475,.68,1.06,1.62,1.08,.40,"tile")
    for y in (.52,.88):
        g.box(-.48,y,.40,1.19,.13,.069,"sap")
        for x in (-.96,.01):
            g.box(x,y,.085,.066,.076,.32,"wood")
    for x,y,s in ((-.76,-.64,.86),(.025,-.56,.94),(.86,.09,1.05)):
        target(g,x,y,s)
    shield(g,-.47,.115,1.085,.28,.31)
    pennant(g,.67,.93,.088,1.47,.43)
    fence(g,(.45,1.11),(1.22,1.11),3,.38)


def stable(g):
    # Open stall fronts with split doors and a low viewing rail toward the paddock.
    for x in (-1.16,-.44,.28):
        for y in (.02,1.03):
            g.box(x,y,.084,.104,.115,1.01,"wood")
            g.stick((x,y,.83),(x+(.16 if x<-.50 else -.16),y,1.10),.063,"oak")
        g.box(x,.52,.11,.076,.96,.42,"oak")
        g.box(x,.52,.49,.091,.98,.065,"sap")
    g.box(-.44,1.01,.09,1.53,.065,.99,"oak")
    roof(g,-.44,.51,1.095,1.70,1.28,.48,"thatch")
    for xx in (-.80,-.08):
        g.box(xx,-.016,.13,.57,.077,.34,"oak")
        g.stick((xx-.26,-.074,.16),(xx+.24,-.074,.45),.050,"sap")
        # Recognizable horse busts over each half door: sloping neck, muzzle, ears, mane.
        g.stick((xx,.23,.45),(xx,.13,.80),.216,"wood",.155,n=7)
        g.stick((xx,.14,.78),(xx,-.09,.68),.182,"oak",.111,n=7)
        for side in (-1,1):
            g.stick((xx+side*.055,.115,.82),(xx+side*.072,.15,.95),.062,"wood",.014,n=5)
        g.stick((xx,.22,.795),(xx,.25,.61),.093,"dark",.11,n=5)
    for a,b,n in [((.50,1.1),(1.21,1.1),3),((1.21,1.1),(1.21,-.98),5),
                   ((1.21,-.98),(.26,-.98),3)]:
        fence(g,a,b,n,.43)
    # Baled hay, ties and a trough in front of the stalls.
    for i,(x,y,z) in enumerate(((-.91,-.75,.085),(-.51,-.72,.085),(-.71,-.72,.30))):
        g.box(x,y,z,.40,.36,.205,"wheat" if i==2 else "straw")
        for dx in (-.11,.11):
            g.box(x+dx,y,z+.006,.024,.372,.205,"rush")
    g.box(.76,.34,.10,.26,.61,.21,"oak")
    g.box(.76,.34,.305,.19,.53,.014,"slate")
    pennant(g,.44,-.63,.09,1.44,.50)
    shield(g,.77,-1.036,.23,.30,.28)


def palisade(g):
    for i in range(7):
        x=(i-3)*.115
        h=(.74,.68,.77,.83,.73,.69,.75)[i]
        g.pillar(x,0,.082,.068,.065,h,"oak" if i%2 else "wood",7)
        g.pillar(x,0,h+.082,.065,.005,.13,"sap",7)
    for y in (-.067,.067):
        for level in (.23,.57):
            g.box(0,y,level,.805,.072,.082,"wood")
    for x in (-.275,.275):
        g.stick((x,-.31,.086),(x,-.071,.59),.079,"oak")
        g.stick((x,.31,.086),(x,.071,.59),.079,"oak")
    # Rawhide ties fasten the rails, with broad crossed straps readable from above.
    for x in (-.34,-.115,.115,.34):
        for y in (-.111,.111):
            for z in (.26,.60):
                g.stick((x-.026,y,z-.041),(x+.025,y,z+.041),.018,"rush")
                g.stick((x+.026,y,z-.041),(x-.025,y,z+.041),.018,"sap")
    shield(g,0,-.117,.34,.16,.21)


def stone_wall(g):
    g.box(0,0,.080,.826,.37,.65,"slate")
    # Stagger alternating half-block courses without extending a wall piece into its neighbour.
    for row in range(5):
        widths = [.26,.27,.26] if row%2==0 else [.125,.27,.27,.125]
        pos=-sum(widths)/2
        for i,w in enumerate(widths):
            for sign in (-1,1):
                g.box(pos+w/2,sign*.158,.088+row*.132,w-.008,.085,.123,
                      ("stone","lightstone","stone")[(row+i)%3])
            pos+=w
    g.box(0,0,.73,.826,.44,.088,"lightstone")
    for x in (-.316,0,.316):
        g.box(x,0,.818,.18,.36,.177,"stone")
        g.box(x,0,.990,.195,.378,.037,"lightstone")
    for x in (-.31,.31):
        for sign in (-1,1):
            g.stick((x,sign*.325,.105),(x,sign*.167,.53),.11,"stone",.08)
    # A narrow fighting ledge along the inner face, carried by three corbels.
    for x in (-.29,0,.29):
        g.stick((x,.177,.45),(x,.33,.64),.07,"stone")
    for i in range(7):
        g.box(-.33+i*.11,.267,.636,.10,.205,.035,"oak" if i%3 else "sap")
    shield(g,0,-.213,.36,.16,.21)


def tower(g):
    # Battered masonry shaft, overhanging timber gallery and a square hipped roof.
    g.pillar(0,0,.084,.47,.35,1.07,"stone",4, math.pi/4)
    for i in range(5):
        z=.15+i*.195
        r=.451-i*.0215
        g.pillar(0,0,z,r+.014,r+.008,.040,"lightstone",4,math.pi/4)
        # Dressed stones follow the batter of the shaft, including its inner faces.
        half=(.47-(z-.084)*.12/1.07)*math.sqrt(.5)
        for sign in (-1,1):
            for j in range(3):
                pos=(j-1)*half*.62+(-1)**i*.022
                pigment="lightstone" if (j+i)%4==0 else "stone"
                g.box(pos,sign*(half-.005),z+.055,half*.58,.023,.087,pigment)
                g.box(sign*(half-.005),pos,z+.055,.023,half*.58,.087,pigment)
    for z in (.45,.85):
        g.box(0,-(.32-z*.074),z,.049,.03,.13,"dark")
    for x in (-.275,.275):
        for y in (-.275,.275):
            g.stick((x*.79,y*.79,.91),(x*1.13,y*1.13,1.24),.061,"wood")
    g.box(0,0,1.14,.73,.73,.116,"wood")
    for x in (-.28,.28):
        for y in (-.28,.28):
            g.box(x,y,1.25,.075,.075,.42,"oak")
    for side in (-1,1):
        g.box(0,side*.28,1.26,.61,.059,.133,"oak")
        g.box(side*.28,0,1.26,.059,.61,.133,"oak")
        for x in (-.13,.13):
            g.stick((x,side*.28,1.39),(x*1.65,side*.28,1.50),.03,"sap")
    for z,r1,r2,h,m in ((1.65,.565,.369,.23,"tile"),(1.855,.397,.210,.22,"red"),
                         (2.065,.231,.029,.23,"ember")):
        g.pillar(0,0,z,r1,r2,h,m,4,math.pi/4)
    pennant(g,0,0,2.28,.26,.25)
    shield(g,0,-.37,1.02,.23,.29)
    add_socket("SOCKET_MUZZLE",(0,-.33,1.49))


BUILDINGS = (
    ("house_west_europe_dark",2,lambda g:cottage(g,False)),
    ("house_west_europe_feudal",2,lambda g:cottage(g,True)),
    ("lumber_camp_dark",2,lumber), ("mining_camp_dark",2,mining), ("mill_dark",2,windmill),
    ("barracks_west_europe_dark",3,lambda g:barracks(g,False)),
    ("barracks_west_europe_feudal",3,lambda g:barracks(g,True)),
    ("archery_range_west_europe_feudal",3,archery), ("stable_west_europe_feudal",3,stable),
    ("palisade_wall",1,palisade), ("stone_wall",1,stone_wall), ("watch_tower_feudal",1,tower),
)


def build(out_dir, only=None):
    out_dir.mkdir(parents=True,exist_ok=True)
    for name,tiles,recipe in selected_assets(BUILDINGS, only):
        reset_scene()
        materials=palette()
        geometry=Joinery()
        plot(geometry,tiles)
        recipe(geometry)
        geometry.object(name,materials)
        if recipe is windmill:
            make_windshaft(materials)
        export_glb(str(out_dir/(name+".glb")), export_vertex_color="ACTIVE")


if __name__=="__main__":
    build(*generator_args())
