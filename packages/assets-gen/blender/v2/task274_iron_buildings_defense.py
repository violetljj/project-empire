"""Brick flank towers, black-iron parapet ties and the guild's timber outworks."""

from math import cos, sin, tau

from mesh import beam, box, mesh, profile_z
import task280_guild_roofwork as roofer


DEFENSE = {"castle","field_stakes","harbor_fort","keep_tower","outpost","palisade_gate",
           "palisade_wall","stone_bastion","stone_gate","stone_wall","watch_tower"}


def curtain(a,x,y,width,depth,top, *, merlons=5):
    floor=.061
    vertices=[]
    for z,s in ((floor,1),(floor+.13,1),(top-.08,.845),(top,.88)):
        for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1)):
            vertices.append((x+sx*width/2,y+sy*depth*s/2,z))
    faces=[(0,3,2,1),(12,13,14,15)]
    for level in range(3):
        for j in range(4):
            i=4*level+j
            k=4*level+(j+1)%4
            faces.append((i,k,k+4,i+4))
    body=mesh("Red-brick curtain on a rubble plinth",vertices,faces,a.brick)
    body.data.materials.append(a.stone)
    for index in (0,2,3,4,5):
        body.data.polygons[index].material_index=1
    box("Kiln-brick coping",(x,y,top),(width,depth*.975,.080),a.kiln,bevel=.008)
    for sign in (-1,1):
        box("Wrought tie at the parapet lip",(x,y+sign*depth*.46,top-.047),
            (width,.026,.037),a.iron,bevel=0)
    for i in range(merlons):
        xx=x+width*((i+.5)/merlons-.5)
        box("Alternating merlon",(xx,y-depth*.260,top+.101),
            (width*.60/merlons,depth*.32,.185),a.brick,bevel=.005)


def blocktower(a,x,y,r,h, *, capped=False):
    profile_z("Round stone tower foot",[(r,.061),(r,.21)],a.stone,center=(x,y),sides=12,cap=True)
    profile_z("Brick flank with projecting soldier course",
              [(r,.21),(r*.83,h*.63),(r*.83,h-.13),(r*.93,h-.080),(r*.93,h)],
              a.brick,center=(x,y),sides=12,cap=True)
    profile_z("Dark iron hoop below the wall walk",[(r*.933,h-.102),(r*.943,h-.044)],
              a.iron,center=(x,y),sides=12)
    if capped:
        profile_z("Faceted slate cap",[(r*1.04,h),(r*.953,h+.082),(.026,h+r*1.30)],
                  a.slate,center=(x,y),sides=12,cap=True)
        profile_z("Iron hem at the tower eaves",[(r*1.046,h-.025),(r*1.043,h+.019)],
                  a.iron,center=(x,y),sides=12)
        for i in range(6):
            ang=tau*i/6
            beam("Folded seam following the roof hip",(x+r*.954*cos(ang),y+r*.954*sin(ang),h+.085),
                 (x+.028*cos(ang),y+.028*sin(ang),h+r*1.30),.024,.023,a.iron,bevel=0)
    else:
        for j in range(8):
            ang=tau*j/8
            rr=r*.76
            bx,by=x+rr*cos(ang),y+rr*sin(ang)
            profile_z("Chamfered parapet block",[(r*.201,h-.013),(r*.194,h+.145)],
                      a.brick,center=(bx,by),sides=5,cap=True)
    box("Splayed lookout aperture",(x,y-r*.84,h*.72),(r*.26,.054,.147),a.dark,bevel=.004)


def picket(a,x,y,h,width):
    # Uneven hewn oak pales, square cut, with a wedge point.
    vertices=[(x+sx*width/2,y+sy*width*.48,z) for z in (.061,h*.82)
              for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    vertices.append((x-width*.15,y+width*.17,h))
    faces=[(0,3,2,1)]
    for i in range(4):
        j=(i+1)%4
        faces.extend(((i,j,j+4,i+4),(i+4,j+4,8)))
    mesh("Cleaved oak palisade",vertices,faces,a.wood)


def small_fort(a,role):
    if role=="stone_wall":
        curtain(a,0,.03,1.0,.36,.719,merlons=4)
        for xx in (-.30,.30):
            box("Projecting base buttress",(xx,-.161,.232),(.104,.132,.315),a.stone,bevel=.009)
        a.flag(.03,-.24,.65,.160,.22)
    elif role=="stone_gate":
        for sign in (-1,1):
            curtain(a,sign*.350,.025,.30,.40,.79,merlons=2)
        box("Brick guardroom bridging the gateway",(0,.024,.739),(.60,.37,.197),a.brick,bevel=.011)
        box("Iron-bound lintel beneath the gatehouse",(0,-.149,.651),(.60,.044,.042),a.iron,bevel=0)
        for j in range(3):
            x=(j-1)*.115
            box("Raised grille at the gatehead",(x,-.112,.594),(.023,.035,.117),a.iron,bevel=0)
        for x in (-.12,.12):
            box("Brick parapet on bridge",(x,-.071,.887),(.094,.157,.128),a.kiln,bevel=.005)
        roofer.pulley(a,0,.061,.89,.098)
        a.flag(.32,-.22,.72,.145,.210)
    elif role in {"palisade_wall","palisade_gate"}:
        gate=role=="palisade_gate"
        for j in range(9):
            xx=(j-4)*.107
            if gate and abs(xx)<.19:
                continue
            picket(a,xx,.032,.682+.061*(j%3==1),.106)
        if gate:
            beam("Guard lintel between gateposts",(-.33,.017,.655),(.34,.017,.655),.078,.080,a.oak,bevel=.005)
            for s in (-1,1):
                beam("Portal knee brace",(s*.258,-.013,.46),(s*.12,-.013,.642),.054,.051,a.oak,bevel=0)
                box("Iron lash at the lintel joint",(s*.254,-.004,.653),(.049,.105,.087),a.iron,bevel=0)
        else:
            for zz in (.23,.47):
                box("Cross-rail holding the timber curtain",(0,-.041,zz),(.984,.070,.059),a.oak,bevel=.002)
                for xx in (-.321,.321):
                    box("Iron clamp across the outer paling",(xx,-.048,zz),(.051,.078,.077),a.iron,bevel=0)
        a.flag(.30 if gate else .08,-.151,.61,.135,.213)
    elif role=="field_stakes":
        for row in range(2):
            for j in range(4):
                x=-.36+j*.23+.045*row
                y=-.27+row*.30
                beam("Angled wooden obstacle",(x,y+.19,.066),(x-.016,y,.374+.034*(j%2)),
                     .063,.060,a.oak,bevel=0)
        for yy in (-.16,.14):
            box("Ground timber tying stakes together",(0,yy,.108),(.88,.071,.066),a.wood,bevel=.004)
            for xx in (-.295,.295):
                box("Forged keeper around the ground timber",(xx,yy,.107),(.052,.083,.081),a.iron,bevel=0)
        a.flag(.31,.258,.492,.123,.166)
    elif role=="outpost":
        for sx in (-1,1):
            for sy in (-1,1):
                beam("Splayed feet of the miners' lookout",(sx*.291,sy*.284,.060),
                     (sx*.208,sy*.200,.665),.062,.071,a.wood,bevel=.005)
        for s in (-1,1):
            beam("Crossbuck below the platform",(s*.254,-.246,.185),(-s*.206,-.201,.570),
                 .038,.040,a.oak,bevel=0)
        box("Open sentry platform",(0,0,.653),(.55,.54,.086),a.wood,bevel=.008)
        box("Iron fascia of sentry platform",(0,-.271,.650),(.542,.021,.054),a.iron,bevel=0)
        for x in (-.235,.235):
            box("Half-height lookout wall",(x,0,.788),(.051,.47,.184),a.wood,bevel=.006)
        roofer.bell_frame(a,-.091,.124,.735,.094)
        a.flag(.086,-.291,.887,.150,.195)
    else:
        a.tower(-.017,.061,.063,.493,.967)
        a.opening(-.017,-.201,.066,.17,.31,stone=True)
        a.flag(.247,-.175,.801,.153,.216)


def fortification(a,role):
    w,d=a.w,a.d
    if max(w,d)<=1.01:
        small_fort(a,role)
    elif role=="castle":
        # Three corner towers frame a terrace below a taller Rhenish keep.
        a.hall(-.11*w,.12*d,w*.54,d*.40,.074,1.12,stone=True)
        a.tower(.14*w,.18*d,.074,.88,1.95)
        curtain(a,0,-.19*d,w*.66,.42,1.01,merlons=8)
        for s in (-1,1):
            blocktower(a,s*.31*w,-.165*d,.46,1.37,capped=True)
        blocktower(a,-.28*w,.22*d,.47,1.57,capped=True)
        a.opening(0,-.19*d-.222,.07,.61,.74,stone=True)
        a.flag(.15*w,-.253*d,1.30,.52,.68)
    elif role=="stone_bastion":
        # An early low artillery roundel, emphasising splayed masonry over spires.
        blocktower(a,0,.14*d,.68,1.08)
        curtain(a,0,-.133*d,w*.79,.48,.72,merlons=6)
        for s in (-1,1):
            blocktower(a,s*.32*w,-.104*d,.27,.85)
        a.flag(.24*w,-.243*d,.98,.34,.45)
    elif role=="harbor_fort":
        blocktower(a,-.17*w,.12*d,.43,.92,capped=True)
        roofer.vane(a,-.17*w,.12*d,1.46,.11)
        curtain(a,.085*w,-.17*d,.70*w,.30,.62,merlons=5)
        blocktower(a,.29*w,-.09*d,.23,.72)
        for s in (-1,1):
            box("Iron mooring bollard",(s*.44,-.67,.193),(.12,.14,.25),a.iron,bevel=.018)
        a.flag(-.15*w,-.29*d,.78,.22,.34)
    elif role=="keep_tower":
        a.tower(0,.10,.065,.91,1.41)
        for sign in (-1,1):
            box("Chamfered corner buttress",(sign*.464,-.306,.472),
                (.155,.19,.79),a.kiln,bevel=.020)
        a.opening(0,-.373,.069,.32,.54,stone=True)
        a.flag(.45,-.47,1.09,.26,.36)
    else:
        raise KeyError(role)
