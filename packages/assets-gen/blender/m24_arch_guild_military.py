"""Guard forge, target gallery and farrier's stalls, after the M24 Ironforge sheets."""
from math import cos, pi, sin, sqrt, tau

from building_craft import Joinery, barrel
from royal_masonry import clipped, place, spun
from m24_arch_guild_military_craft import (
    BRICK, COPPER, FLOOR, PAINT, SHAKES, SLATE, STONE, band_arc, banner, beam,
    boards, courses, gable, nail, post, roof_slope, smokestack, strap, terrace,
)


def arched_light(g,x,y,z,w,h):
    r=w*.5; spring=z+h-r
    shape=[(x-r,z),(x+r,z)]+[(x+r*cos(i*pi/12),spring+r*sin(i*pi/12)) for i in range(13)]
    g.front(shape,y,.035,'pit')
    band_arc(g,x,y-.025,spring,r+.017,.027,0,pi,'oldbrass',count=12)
    for side in (-1,1):
        g.box(x+side*r,y-.012,z,.024,.049,h-r,'oldbrass')
    # Diamond leadwork is clipped to the arch opening, including at the haunch.
    for sign in (-1,1):
        for k in range(9):
            intercept=z-.16+k*.078
            path=[]
            for j in range(27):
                a=-r+2*r*j/26; level=intercept+sign*a*1.75
                if z+.012 <= level <= spring+sqrt(max(0,r*r-a*a))-.013:
                    path.append((x+a,y-.012,level))
            if len(path)>1:
                beam(g,path[0],path[-1],.007,'bolthead')
    g.bevel_box(x,y-.013,z-.02,w+.06,.08,.027,'split',.005)


def forge(g,x,y):
    """A real open firebox beneath a riveted, square iron throat."""
    w=.66; front=y-.305
    g.box(x,y+.080,.12,w,.46,.91,'joint')
    g.box(x,y,.12,w,.61,.18,'shadestone')
    for side in (-1,1):
        courses(g,x+side*.262,front+.011,.26,.128,.405,.125,3)
    courses(g,x,front+.012,.69,w,.37,.16,3)
    for s in (-1,1):
        panel=Joinery(); courses(panel,0,0,.135,.59,.93,.215,6)
        place(g,panel,x+s*w*.50,y,yaw=s*pi/2)
    g.box(x,front+.079,.29,.443,.040,.40,'pit')
    band_arc(g,x,front-.019,.483,.263,.065,0,pi,'split',count=9)
    for s in (-1,1):
        g.bevel_box(x+s*.228,front-.004,.278,.062,.078,.207,'greystone',.009)
    clipped(g,x,front+.005,.240,.67,.287,.068,'shadestone',.015)
    for i in range(13):
        a=i*2.4
        g.pillar(x+.126*cos(a)*(1-i/17),front+.035+.051*sin(a),.30,
                 .052-i%3*.007,.014,.033+.014*(i%3),'coalglow' if i%3 else 'firegold',6,a)
    clipped(g,x,y,1.031,.747,.709,.067,'blued',.011)
    g.rings([[(x+u*r,y+v*r,z) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
             for r,z in ((.350,1.092),(.218,1.256),(.145,1.291))],'soot')
    g.box(x,y,1.28,.298,.310,.86,'soot')
    for z in (1.29,1.40,1.77,2.08):
        clipped(g,x,y,z,.337,.346,.048,'blued',.011)
        for sign in (-1,1):
            for a in (-.111,.111):
                g.stick((x+a,y+sign*.17,z+.025),(x+a,y+sign*.181,z+.025),.035,'bolthead',n=8)
                g.stick((x+sign*.163,y+a,z+.025),(x+sign*.174,y+a,z+.025),.035,'bolthead',n=8)
    for side in (-1,1):
        g.box(x+side*.142,y,2.129,.042,.324,.04,'blued')
        g.box(x,y+side*.143,2.129,.264,.043,.04,'blued')
    g.box(x,y,2.130,.254,.249,.003,'pit')


def shield(g,x,y,z,w,h):
    profile=[(-.5,.91),(0,1),(.5,.91),(.45,.43),(.27,.15),(0,0),(-.27,.15),(-.45,.43)]
    for offset,s,tag in ((0,1,'bolthead'),(-.016,.88,'soot'),(-.024,.74,'blued')):
        g.front([(x+a*w*s,z+h*(.50+(b-.50)*s)) for a,b in profile],y+offset,.023,tag)
    for sx in (-1,1): nail(g,x+sx*w*.31,y-.032,z+.76*h,.008)


def barracks(g):
    terrace(g)
    x,y=.20,.50; w,d=1.97,1.58; front=y-d/2; rear=y+d/2; eave=1.22; peak=2.07
    g.front([(x-w/2,FLOOR),(x+w/2,FLOOR),(x+w/2,eave),(x,peak),(x-w/2,eave)],
            front,d,'oxbrick')
    for s in (-1,1):
        panel=Joinery()
        courses(panel,0,0,FLOOR,d,.27,.245,2)
        courses(panel,0,0,.38,d,.82,.194,7,BRICK,.029)
        for i in range(3):
            yy=d*(i/3-.33)
            arched_light(panel,yy,-.022,.544,.229,.412)
        for yy in (-d*.48,-d*.18,d*.17,d*.48): post(panel,yy,-.015,.14,.081,1.07)
        strap(panel,0,-.032,.382,d,.046)
        place(g,panel,x+s*w/2,y,yaw=s*pi/2)
    for end in (-1,1):
        fac=Joinery()
        courses(fac,0,0,FLOOR,w,eave-FLOOR,.19,8,BRICK,.042)
        for j in range(7):
            span=w*(1-(j+1)/7.7)
            courses(fac,0,0,eave+j*.106,span,.107,.17,1,BRICK,.046)
        for s in (-1,1):
            post(fac,s*.94,-.028,.109,.112,1.14)
            beam(fac,(s*.94,-.034,eave),(0,-.034,peak),.077,'sawn')
            beam(fac,(s*.46,-.035,eave),(s*.46,-.035,peak-.41),.052)
        strap(fac,0,-.044,eave-.025,w,.060)
        for j in range(3): arched_light(fac,(j-1)*.22,-.044,1.27,.165,.285)
        if end<0:
            boards(fac,0,-.047,FLOOR,.51,.79,7)
            for s in (-1,1):
                post(fac,s*.299,-.052,FLOOR,.073,.83)
            strap(fac,0,-.086,.274,.49,.037)
            strap(fac,0,-.086,.726,.49,.037)
        place(g,fac,x,front if end<0 else rear,yaw=0 if end<0 else pi)
    gable(g,x,y,w+.17,d+.13,eave,peak-eave,SLATE,8,13)
    # Short tiled stoop runs across the facade behind the open gate.
    canopy=Joinery(); roof_slope(canopy,-.40,0,-1.02,1.02,.808,1.010,SLATE,3,12)
    place(g,canopy,x,front-.027,yaw=pi/2)
    for xx in (x-.90,x-.36,x+.36,x+.90):
        post(g,xx,front-.374,FLOOR,.064,.68)
        beam(g,(xx,front-.374,.67),(xx,front-.22,.855),.047)
    forge(g,-.94,-.58)
    gate=-.11
    for s in (-1,1): post(g,gate+s*.39,-1.26,FLOOR,.145,.875)
    g.bevel_box(gate,-1.26,.921,1.01,.158,.117,'sawn',.014)
    strap(g,gate,-1.345,.969,.94,.043); banner(g,gate,-1.35,.954,.188,.321)
    courses(g,.857,-1.27,FLOOR,.854,.209,.21,2)
    g.box(.855,-1.27,.306,.88,.093,.07,'oaken')
    for i in range(3): shield(g,.568+i*.281,-1.328,.229,.246,.318)
    for s in (-1,1):
        wall=Joinery(); courses(wall,0,0,FLOOR,1.44,.169,.245,2)
        place(g,wall,s*1.348,-.56,yaw=s*pi/2)
    banner(g,1.143,-.394,1.242,.278,.569)
    barrel(g,1.052,-.50,FLOOR,.076,.165)


def target(g,x,y,z,r):
    """Concentric straw coils with four hide buckles and a beaten copper boss."""
    g.stick((x,y+.052,z),(x,y,z),r*2,'umber',n=40)
    for k in range(9):
        rr=r*(.963-k*.077); tag='strawcoil' if k not in (1,5) else 'oxhide'
        band_arc(g,x,y-.021-k*.001,z,rr,r*.089,0,tau,tag,.024,32)
    g.stick((x,y-.026,z),(x,y-.048,z),r*.54,'oldbrass',r*.49,n=24)
    g.stick((x,y-.050,z),(x,y-.074,z),r*.47,'copper',r*.27,n=24)
    for k in range(4):
        a=k*pi/2
        beam(g,(x+.64*r*cos(a),y-.033,z+.64*r*sin(a)),
             (x+.98*r*cos(a),y-.028,z+.98*r*sin(a)),.024,'oxhide')
        nail(g,x+.89*r*cos(a),y-.045,z+.89*r*sin(a),.008)


def archery_range(g):
    terrace(g); x,y=.311,.87; w,d=1.86,.79; front=y-d/2; eave=1.26
    g.front([(x-w/2,FLOOR),(x+w/2,FLOOR),(x+w/2,eave),(x,1.73),(x-w/2,eave)],
            front,d,'char')
    for s in (-1,1):
        panel=Joinery()
        boards(panel,0,0,FLOOR,d,1.14,9)
        for yy in (-d*.47,d*.47): post(panel,yy,-.025,FLOOR,.091,1.15)
        beam(panel,(-d*.36,-.048,.26),(d*.39,-.048,1.184),.062,'blued')
        place(g,panel,x+s*w*.5,y,yaw=s*pi/2)
    for yy in (front,y+d/2):
        boards(g,x,yy,FLOOR,w,1.14,19)
        for s in (-1,1):
            post(g,x+s*.92,yy-.025,FLOOR,.122,1.16)
            beam(g,(x+s*.93,yy-.040,eave),(x,yy-.040,1.742),.093)
            beam(g,(x+s*.58,yy-.031,1.267),(x+s*.18,yy-.031,1.61),.067)
        g.box(x,yy-.014,eave-.055,w+.06,.125,.089,'oaken')
        strap(g,x,yy-.086,eave-.038,w,.048)
    boards(g,x,front-.021,FLOOR,w-.2,1.13,15)
    strap(g,x,front-.067,.143,w-.12,.061)
    for k in range(3):
        xx=x+(k-1)*.552; z=.694+(.065 if k==1 else 0)
        target(g,xx,front-.095,z,.268 if k==1 else .221)
    g.front([(x-.050,1.095),(x,1.19),(x+.050,1.095),(x,1.035)],front-.108,.05,'polished')
    gable(g,x,y,w+.18,d+.16,eave,.51,COPPER,6,8)
    # Left aisle is a long lean-to, with an open sightline toward all three butts.
    roof_slope(g,-1.36,-.574,-1.25,1.30,.77,1.25,COPPER,5,15)
    for i in range(5):
        yy=-1.17+.591*i
        for xx,hh in ((-1.28,.67),(-.63,1.06)):
            post(g,xx,yy,FLOOR,.073,hh)
            beam(g,(xx,yy,.11+hh-.16),(xx,yy+.14 if i<4 else yy-.14,.10+hh),.043)
    beam(g,(-1.278,-1.23,.743),(-1.278,1.275,.743),.073,'heart')
    for j in range(3):
        yy=-1.19+j*.66
        for zz in (.208,.348): beam(g,(1.24,yy,zz),(1.24,yy+.66,zz),.052,'blued')
    for i in range(4): post(g,1.24,-1.19+i*.65,FLOOR,.099,.316)
    for xx in (-.58,1.20):
        banner(g,xx,front-.125,1.356,.19,.36)
        post(g,xx,-1.24,FLOOR,.149,.237)
        g.pillar(xx,-1.24,.348,.117,.018,.08,'blued',4,pi/4)
    courses(g,1.01,1.134,1.37,.246,.493,.115,5,STONE,.275)
    smokestack(g,1.01,1.134,1.86,2.015,.109)


def stable(g):
    terrace(g,True)
    facade=-.141; cy=.58
    hall=Joinery(); gable(hall,0,0,1.66,2.67,1.075,.445,SHAKES,8,17)
    place(g,hall,0,cy,yaw=pi/2)
    for side in (-1,1):
        end=Joinery(); d=1.45
        end.front([(-d/2,FLOOR),(d/2,FLOOR),(d/2,1.052),(0,1.455),(-d/2,1.052)],
                  0,.078,'joint')
        courses(end,0,0,FLOOR,d,.912,.207,7)
        for j in range(4):
            courses(end,0,0,1.025+j*.093,d*(1-(j+.7)/4.9),.09,.18,1)
        for s in (-1,1):
            post(end,s*.68,-.036,FLOOR,.094,.935)
            beam(end,(s*.61,-.037,.539),(s*.25,-.037,1.06),.068)
        end.box(0,-.016,1.008,1.50,.145,.087,'oaken')
        place(g,end,side*1.283,cy,yaw=side*pi/2)
    boards(g,0,1.261,FLOOR,2.52,.95,25)
    g.box(0,facade,1.004,2.61,.118,.104,'oaken')
    for xx in (-1.25,-.57,.04,.65,1.25):
        post(g,xx,facade,FLOOR,.108,.948)
        for s in (-1,1):
            if abs(xx+s*.15)<1.28:
                beam(g,(xx,facade,.838),(xx+s*.15,facade,1.017),.056)
    for i in range(3):
        xx=-.26+i*.604
        boards(g,xx,facade-.014,FLOOR,.515,.421,6)
        for s in (-1,1): beam(g,(xx+s*.218,facade-.064,.17),(xx-s*.218,facade-.064,.494),.042,'sawn')
        for level in (.135,.496): strap(g,xx,facade-.076,level,.494,.037)
        band_arc(g,xx,facade-.108,.316,.042,.009,0,tau,'blued',count=12)
        g.box(xx+.28,.34,FLOOR,.045,.88,.47,'umber')
    x=-.893; front=-.713
    for xx in (x-.367,x+.367): post(g,xx,front,FLOOR,.096,.743)
    g.front([(x-.39,.825),(x+.39,.825),(x,1.237)],front,.07,'umber')
    for s in (-1,1): beam(g,(x+s*.42,front-.038,.839),(x,front-.038,1.231),.072)
    g.box(x,front,.813,.853,.127,.08,'oaken')
    gable(g,x,-.195,.94,1.14,.847,.414,SHAKES,4,7)
    band_arc(g,x,front-.105,1.029,.153,.048,pi*.73,pi*2.27,'polished',count=22)
    for i in range(7):
        a=pi*(.79+i*.238)
        nail(g,x+.13*cos(a),front-.111,1.029+.13*sin(a),.011)
    spun(g,x,-.434,[(.112,.108),(.254,.103),(.276,.109)],13,['umber','sawn'])
    g.front([(x-.145,.367),(x+.141,.367),(x+.102,.340),(x+.038,.329),(x+.026,.297),
             (x+.067,.277),(x-.068,.277),(x-.027,.301),(x-.041,.333),(x-.116,.344)],-.478,.083,'blued')
    courses(g,-.989,.48,1.22,.256,.404,.122,4,STONE,.273)
    smokestack(g,-.989,.48,1.609,1.776,.139)
    for i in range(5): post(g,-1.24+i*.615,-1.249,FLOOR,.088,.306)
    for z in (.191,.312):
        beam(g,(-1.24,-1.25,z),(.65,-1.25,z),.062)
        for s in (-1,1): beam(g,(s*1.24,-1.25,z),(s*1.24,facade,z),.055)
    for s in (-1,1):
        clipped(g,1.03+s*.192,-1.051,FLOOR,.058,.348,.152,'greystone',.014)
        clipped(g,1.03,-1.051+s*.151,FLOOR,.345,.050,.152,'split',.012)
    g.box(1.03,-1.051,FLOOR+.087,.345,.25,.015,'pit')
    banner(g,1.255,facade-.085,1.076,.178,.379)
