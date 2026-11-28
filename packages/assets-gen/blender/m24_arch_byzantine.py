"""Feudal drill court, marble archery loggia and hippodrome stables of the eastern Romans."""
from math import cos, pi, sin, tau

from building_craft import Joinery, pennant
from m18_w2_exotic_dark_byzantine_med import gable
from m24_arch_byzantine_masonry import (
    PAINT, arcade, column, hip_roof, pennon, slabs, wall_band, walls, window,
)
from royal_masonry import clipped, place, spun


def plot(g, sand=False):
    clipped(g,0,0,0,2.88,2.88,.047,'earth',.049)
    clipped(g,0,0,.046,2.82,2.82,.032,'sand' if sand else 'mortarbed',.025)
    if not sand:
        slabs(g,0,0,.077,2.78,2.78,13,15)


def dome_wing(g,x,y):
    r=.44; phase=pi/8; base=.088; drum=.89
    spun(g,x,y,[(base,r*1.075),(base+.09,r*1.06),(base+.12,r),(drum,r),
                (drum+.025,r*1.075)],8,['warmmarble','cream','mortarbed','marble'],phase)
    flat=r*cos(pi/8)
    for j in range(8):
        yaw=j*pi/4
        cx=x+flat*sin(yaw); cy=y-flat*cos(yaw)
        face=Joinery(); span=2*r*sin(pi/8)
        # Radial window recesses and level brick bands follow each of the eight drum facets.
        for k in range(8):
            row=.108 if k<2 else .093
            z=base+.095+.087*k
            for n in range(3):
                left=-span/2+span*n/3+.0015; right=left+span/3-.003
                face.box((left+right)/2,-.006,z,right-left,.018,row-.010,
                         ('lime','brick','umberbrick','lime','cream')[k%5])
        window(face,0,-.022,.35,0,.122,.33)
        place(g,face,cx,cy,0,yaw)
    roof=drum+.047
    levels=[(roof-.025,r*1.08),(roof+.008,r*1.10),(roof+.030,r*1.04)]
    for k in range(1,12):
        a=k*pi/22
        levels.append((roof+.027+.31*sin(a),max(.010,r*cos(a))))
    spun(g,x,y,levels,36,['bronze','verdigris']+['patina']*(len(levels)-3))
    for k in range(20):
        angle=tau*k/20
        for j in range(7):
            def rib(u):
                a=u*pi/14
                return (x+(r*cos(a)+.007)*cos(angle),y+(r*cos(a)+.007)*sin(angle),roof+.029+.315*sin(a))
            g.stick(rib(j),rib(j+1),.011,'seam',.010,n=5)
    finial(g,x,y,roof+.332)


def finial(g,x,y,z):
    spun(g,x,y,[(z,.027),(z+.018,.045),(z+.045,.049),(z+.071,.024),
                (z+.094,.017),(z+.117,.026),(z+.159,.003)],12,
         ['bronze','gilt','gilt','bronze','gilt','gilt'])


def shield(g,x,y,z):
    """A bronze umbo and incised rim catch light on the painted round shield."""
    r=.122
    loops=[]
    for offset,rad in ((.016,.93),(0,1),(-.014,.98),(-.022,.90),(-.031,.82),(-.040,.26),
                       (-.055,.23),(-.067,.12)):
        loops.append([(x+r*rad*cos(tau*k/24),y+offset,z+r*rad*sin(tau*k/24)) for k in range(24)])
    g.rings(loops,['inset']+sum(([v]*24 for v in ('bronze','gilt','bronze','rust','rust','gilt','bronze')),[])+['gilt'])
    for i in range(8):
        a=i*pi/4
        px,pz=x+.102*cos(a),z+.102*sin(a)
        g.stick((px,y-.024,pz),(px,y-.034,pz),.011,'bronze',n=6)


def barracks(g):
    plot(g)
    hall_y=.71; front=.14
    clipped(g,0,hall_y,.085,2.70,1.30,.088,'warmmarble',.022)
    for j in range(2):
        clipped(g,.16,front-.075*j,.087,2.27+.05*j,.18,.070-.027*j,'cream',.012)
    walls(g,0,.92,2.57,.87,.172,.78,.22,10)
    for i in range(5):
        window(g,(i-2)*.49,.478,.18,0,.145,.44,door=True)
    loggia=Joinery(); arcade(loggia,2.50,5,.17,.65,.953,.14)
    place(g,loggia,0,front)
    for s in (-1,1):
        wall_band(g,s*1.252,.326,.17,.45,.135,.777,yaw=s*pi/2,rows=9)
        wall_band(g,s*1.345,-.56,.083,1.50,.087,.217,yaw=s*pi/2,rows=4)
    clipped(g,0,hall_y,.947,2.65,1.23,.064,'cream',.014)
    walls(g,0,hall_y,2.58,1.19,1.006,.52,.223,8)
    for side in (-1,1):
        for i in range(5):
            window(g,(i-2)*.492,hall_y+side*.618,1.093,0 if side<0 else pi,.173,.298)
        for yy in (.42,.96):
            window(g,side*1.314,yy,1.09,side*pi/2,.173,.30)
    hip_roof(g,0,hall_y,1.537,2.79,1.34,.334)
    dome_wing(g,-.93,-.66)
    connector=Joinery()
    arcade(connector,.55,1,.086,.463,.785,.16,marble=False)
    place(g,connector,-.588,-.327,0,pi/2)
    hip_roof(g,-.64,-.18,.786,.70,.52,.166)
    wall_band(g,.64,-1.315,.083,1.43,.089,.216,rows=4)
    g.box(.62,-1.107,.103,.98,.050,.048,'oakbeam')
    g.box(.62,-1.094,.270,.98,.046,.045,'joinery')
    for i in range(3):
        x=.62+(i-1)*.28
        shield(g,x,-1.147,.272)
    for x in (.20,1.04):
        g.stick((x,-1.18,.088),(x,-1.07,.34),.028,'oakbeam')
    pennant(g,1.238,-1.213,.102,.722,.23)


def butt(g,x,y,z):
    r=.219
    g.stick((x,y+.016,z),(x,y-.025,z),2*r,'reed',n=34)
    for side in (-1,1):
        g.stick((x+side*.143,y-.085,.09),(x+side*.081,y+.017,z+.094),.044,'joinery')
        g.stick((x+side*.133,y+.093,.09),(x+side*.09,y+.026,z+.101),.031,'oakbeam')
    # Tight straw coils spiral out from the leather bullseye, with genuine braid relief.
    for i in range(10):
        rad=r*(i+.58)/10; thick=r*.060
        pts=[]; faces=[]; segments=32
        for k in range(segments):
            a=tau*k/segments
            for q in range(4):
                b=tau*q/4+2*a
                rr=rad+thick*cos(b)
                pts.append((x+rr*cos(a),y-.032+thick*sin(b),z+rr*sin(a)))
        for k in range(segments):
            for q in range(4):
                faces.append((k*4+q,k*4+(q+1)%4,((k+1)%segments)*4+(q+1)%4,((k+1)%segments)*4+q))
        g.solid(pts,faces,'rust' if i in (0,3,6) else ('wheat','grain','reed')[i%3])
    for i in range(4):
        a=pi*.25+i*pi/2
        g.stick((x+.155*cos(a),y-.037,z+.155*sin(a)),(x+r*.94*cos(a),y-.036,z+r*.94*sin(a)),
                .012,'reed',n=6)


def archery_range(g):
    plot(g,True)
    # Front opening descends by three stone treads; the rest of the sandy court is kept open.
    for x in (-.98,.98):
        wall_band(g,x,-1.324,.076,.77,.095,.16,rows=4)
    for j in range(3):
        clipped(g,0,-1.363+j*.072,.048,1.15-j*.016,.083,.026+j*.022,'lime',.008)
    wall_band(g,1.35,-.005,.075,2.65,.096,.158,pi/2,rows=4)
    tx,ty=-1.02,1.03
    walls(g,tx,ty,.715,.69,.078,1.27,.17,16)
    for side in (-1,1):
        for dx in (-.116,.116):
            window(g,tx+dx,ty+side*.362,.93,0 if side<0 else pi,.097,.219)
        window(g,tx+side*.375,ty,1.02,side*pi/2,.112,.182)
    clipped(g,tx,ty,1.34,.76,.74,.045,'cream',.009)
    hip_roof(g,tx,ty,1.384,.84,.79,.280,pyramid=True)
    finial(g,tx,ty,1.675)
    pennon(g,tx+.246,ty-.377,.995,.174,.441)
    # A barrel-covered two-sided marble shooting loggia joins the corner tower.
    for x in (-1.27,-.765):
        arcade_row=Joinery(); arcade(arcade_row,1.98,6,.128,.531,.773,.103)
        place(g,arcade_row,x,-.295,0,pi/2)
    slabs(g,-1.02,-.311,.113,.67,2.03,3,13)
    for y in (-1.29,.70):
        end=Joinery(); arcade(end,.62,1,.126,.505,.793,.10,marble=False)
        place(g,end,-1.01,y)
    gable(g,-1.02,-.302,.793,.79,2.17,.218,4,23)
    # The three target bays fit beneath a matching half-height tiled gallery.
    back=Joinery(); arcade(back,1.99,3,.079,.443,.754,.111,marble=False,stone=False)
    place(g,back,.316,.780)
    walls(g,.316,1.258,2.07,.202,.081,.675,.183,9)
    for x in (-.679,1.313):
        wall_band(g,x,1.063,.081,.56,.112,.661,pi/2,rows=8)
    back_roof=Joinery(); gable(back_roof,0,0,.763,.68,2.16,.196,3,25)
    place(g,back_roof,.316,1.084,0,pi/2)
    for i in range(3):
        x=.316+(i-1)*.662
        butt(g,x,.91,.386)
        for j in range(7):
            a,b=(j/7-.5)*.653,((j+1)/7-.5)*.653
            def at(u,v):
                return (x+u,.785-.174*v,.792-.070*v-.021*sin(v*pi)-.033*(1-(u/.33)**2))
            cloth=[at(a,0),at(b,0),at(b,1),at(a,1)]
            g.rings([cloth,[(px,py,pz-.008) for px,py,pz in cloth]],'team')
        for s in (-1,1):
            g.stick((x+s*.324,.79,.791),(x+s*.324,.608,.720),.015,'bronze',n=6)


def equine(g,x,y,z,scale=1):
    """A running horse in chased bronze over a dark, gold-edged hippodrome plaque."""
    clipped(g,x,y,z,.327*scale,.040,.180*scale,'bronze',.007)
    g.box(x,y-.023,z+.013,.298*scale,.014,.149*scale,'soot')
    silhouette=[(-.112,.063),(-.085,.085),(-.071,.112),(-.023,.115),(.020,.101),(.045,.114),
                (.058,.141),(.068,.148),(.075,.138),(.088,.143),(.087,.130),(.110,.108),
                (.102,.095),(.083,.102),(.062,.084),(.045,.064),(.071,.054),(.094,.026),
                (.079,.025),(.058,.044),(.021,.051),(.003,.060),(-.022,.054),(-.043,.030),
                (-.068,.023),(-.071,.031),(-.053,.043),(-.043,.064),(-.064,.071),(-.096,.054)]
    g.front([(x+u*scale,z+v*scale) for u,v in silhouette],y-.038,.012,'gilt')


def stable(g):
    plot(g)
    wall_band(g,0,1.303,.084,2.68,.14,.983,rows=13)
    for s in (-1,1):
        wall_band(g,s*1.286,.068,.085,2.32,.143,.646,pi/2,rows=9)
        for yy in (-.67,-.06,.56):
            window(g,s*1.371,yy,.405,s*pi/2,.121,.237)
        x=s*.914
        # Inward-facing hardwood loose boxes; through-planked stable gates with forged hinges.
        for j in range(4):
            yy=-.739+j*.511
            for k in range(6):
                g.box(s*.586,yy+(k-2.5)*.076,.087,.052,.073,.307,'joinery' if k%3 else 'oakbeam')
            for h in (.117,.350):
                g.box(s*.552,yy,h,.039,.48,.036,'oakbeam')
            for dy in (-.195,.195):
                g.stick((s*.537,yy+dy,.136),(s*.537,yy-dy,.350),.027,'oakbeam')
            g.box(x,yy-.245,.088,.62,.046,.385,'oakbeam')
            if j%2==0:
                for k in range(6):
                    g.bevel_box(x+.021*(k%2),yy+(k-2.5)*.043,.091,.292,.049,.148+.013*(k%3),'grain',.012)
        for j in range(5):
            yy=-.993+j*.511
            g.box(s*.579,yy,.091,.067,.068,.659,'oakbeam')
            for sign in (-1,1):
                g.stick((s*.579,yy,.58),(s*.579,yy+sign*.141,.741),.032,'joinery')
        g.box(s*.579,.03,.712,.105,2.26,.061,'joinery')
        gable(g,x,.028,.762,.914,2.44,.273,5,27)
    gate_y=-1.309
    for x,span,spring,top in ((0,1.12,.73,1.317),(-.94,.76,.456,.818),(.94,.76,.456,.818)):
        group=Joinery(); arcade(group,span,1,.084,spring,top,.168,marble=False,stone=False)
        place(g,group,x,gate_y)
        clipped(g,x,gate_y+.08,top-.019,span+.058,.214,.054,'cream',.011)
    # Attic steps crown the larger perforated gate. Small brick skins protect its unbroken front profile.
    wall_band(g,0,gate_y+.08,1.345,.94,.153,.090,rows=2)
    wall_band(g,0,gate_y+.08,1.457,.50,.153,.088,rows=2)
    for s in (-1,1):
        wall_band(g,s*.635,gate_y+.081,.847,.386,.16,.350,rows=5,pitch=.136)
        equine(g,s*.627,gate_y-.032,1.012)
        pennon(g,s*.624,gate_y-.063,.990,.097,.22)
    # Niche tiled in lapis tesserae, with an apsidal head and four slender marble columns.
    cx=0; fy=1.202
    r=.19; spring=.668
    outline=[(-r,.426),(r,.426)]+[(r*cos(i*pi/20),spring+r*sin(i*pi/20)) for i in range(21)]
    g.front(outline,fy-.035,.042,'lapis')
    for j in range(15):
        a,b=pi*j/15,pi*(j+1)/15
        g.front([(rad*cos(t),spring+rad*sin(t)) for rad,t in ((r,a),(r+.022,a),(r+.022,b),(r,b))],
                fy-.050,.032,'bronze' if j%3 else 'cream')
    for j in range(8):
        a=tau*j/8
        g.stick((0,fy-.052,.650),(.121*cos(a),fy-.052,.650+.121*sin(a)),.013,'gilt',.007,n=5)
    for xx in (-.39,-.32,.32,.39):
        column(g,xx,1.111,.097,.768,.033)
    for xx in (-.244,.244):
        clipped(g,xx,1.030,.09,.11,.23,.081,'cream',.017)
    clipped(g,cx,1.030,.16,.78,.31,.15,'marble',.016)
    clipped(g,cx,1.022,.31,.69,.232,.014,'water',.014)
    for yy in (.885,1.158):
        g.bevel_box(0,yy,.306,.784,.042,.056,'cream',.008)
    for xx in (-.375,.375):
        g.bevel_box(xx,1.020,.306,.044,.27,.056,'cream',.008)
    g.stick((0,1.18,.487),(0,1.104,.487),.035,'bronze',n=9)
