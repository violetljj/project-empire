"""The Grand World Exchange: Ionic galleries around an inlaid wind rose and armillary sphere."""

from math import cos, pi, sin, tau
from building_craft import Joinery
from gen_guilds import panel
from m18_w2_courts_landmarks_arcades import street_arch
from m18_w2_courts_landmarks_exchange import florentine_light
from m18_w2_courts_landmarks_stonework import (
    LIMESTONE, archivolt, ashlar, dressed_column, hip, inlaid_walk, mould, sun, tube,
)
from royal_masonry import clipped, crest_banner, place, spun

TERRA=('exchange_red','exchange_warm','exchange_tile','exchange_red')


def globe(g, y):
    for j in range(32):
        a,b=j*tau/32,(j+1)*tau/32
        radius=.82 if j%2==0 else .65
        points=[(.225*cos(a),y+.225*sin(a),.180),
                (radius*cos(a+.35*(b-a)),y+radius*sin(a+.35*(b-a)),.180),
                (.225*cos(b),y+.225*sin(b),.180)]
        panel(g,points,(0,0,1),'marble_red' if j%2==0 else 'marble_black')
    spun(g,0,y,[(.178,.355),(.206,.355),(.217,.329),(.247,.329),(.258,.287),
                 (.277,.287),(.290,.211),(.339,.205),(.390,.198),(.417,.219)],
         40,['pale_cut','travertine','pale_cut','marble_red','pale_cut','travertine','gilt','basalt','antique'])
    center=.685
    for i in range(4):
        a=i*pi/2+pi/4
        pts=[(r*cos(a),y+r*sin(a),z) for r,z in ((.17,.405),(.14,.456),(.087,.5),(.11,.565))]
        tube(g,pts,.017,'gilt',8)
    r=.245
    for tilt,az in ((0,0),(.49,0),(1.08,1.1),(1.56,0),(1.56,pi/2)):
        pts=[]
        for j in range(52):
            a=j*tau/52
            u,v=r*cos(a),r*sin(a)*cos(tilt)
            pts.append((u*cos(az)-v*sin(az),y+u*sin(az)+v*cos(az),center+r*sin(a)*sin(tilt)))
        tube(g,pts,.011 if tilt<1 else .008,'giltlit' if tilt==.49 else 'antique',7,close=True)
    spun(g,0,y,[(center-.057,.005),(center-.036,.043),(center,.061),
                 (center+.037,.044),(center+.057,.006)],18,['giltshade','gilt','giltlit','gilt'])
    g.stick((-.10,y,center-.26),(.10,y,center+.26),.018,'antique',n=8)


def pediment(g,y,z):
    # Model the marble frame separately so the repousse tympanum sits back in shadow.
    for w,rise,depth,tag in ((2.20,.381,0,'pale_cut'),(1.99,.307,-.022,'honey_cut'),
                             (1.81,.252,-.037,'antique')):
        g.front([(-w/2,z),(w/2,z),(0,z+rise)],y+depth,.095,tag)
    sun(g,0,y-.064,z+.131,.105)
    for sign in (-1,1):
        line=[]
        for j in range(16):
            t=j/15; line.append((sign*(.14+.60*t),y-.053,z+.051+.069*sin(t*pi)))
        tube(g,line,.010,'giltlit')
        for j in range(7):
            t=j/7
            x=sign*(.165+.59*t); h=z+.055+.066*sin(t*pi)
            for side in (-1,1):
                g.front([(x,h),(x+sign*.039,h+side*.045),(x+sign*.083,h+side*.054),
                         (x+sign*.054,h+side*.015)],y-.061,.010,'giltlit')
        g.stick((0,y-.049,z+.389),(sign*1.115,y-.049,z+.011),.046,'pale_cut',n=6)


def domed_lantern(g,y,z):
    # Sixteen rising sheet-metal gores have folded transverse laps, and pronounced radial ribs.
    r,h=.882,.838
    def point(a,t,extra=0):
        angle=t*1.423
        return ((r*cos(angle)+extra)*cos(a),y+(r*cos(angle)+extra)*sin(a),z+h*sin(angle))
    for i in range(32):
        a=i*tau/32; b=(i+1)*tau/32
        for j in range(10):
            l=j/10; u=(j+1)/10
            pts=[point(th,t,f) for t,f in ((l,.014),(u,.008)) for th in (a+.002,(a+b)/2,b-.002)]
            pts.extend(point(th,l,-.004) for th in (a+.002,(a+b)/2,b-.002))
            g.solid(pts,[(0,1,4,3),(1,2,5,4),(0,6,7,1),(1,7,8,2)],
                    ('gilt','gildedpan','gilt','giltshade','gilt')[((i//2)*7+j//3)%5])
        if i%2==0:
            tube(g,[point(a,k/16,.023) for k in range(17)],.018,'giltlit',8)
    z+=h*.989
    spun(g,0,y,[(z-.040,.150),(z,.204),(z+.029,.206),(z+.046,.169)],24,
         ['gilt','pale_cut','travertine'])
    for j in range(8):
        a=j*tau/8
        part=Joinery()
        dressed_column(part,0,0,0,.212,.021)
        place(g,part,.162*sin(a),y-.162*cos(a),z+.043,a)
        arcade=Joinery()
        archivolt(arcade,0,0,.13,.047,.066,.016,('pale_cut','travertine'),7)
        place(g,arcade,.155*sin(a+pi/8),y-.155*cos(a+pi/8),z+.048,a+pi/8)
    spun(g,0,y,[(z+.25,.18),(z+.279,.186),(z+.300,.171),(z+.356,.126),
                 (z+.386,.083),(z+.400,.033),(z+.433,.020),(z+.454,.050),(z+.50,.023),(z+.54,.003)],24,
         ['pale_cut','antique','gilt','gildedpan','gilt','giltlit','antique','gilt','giltlit'])


def arcade_wing(g,side):
    # Looking in from the courtyard one can see through the bays to the street.
    wing=Joinery()
    for j in range(5):
        xx=(j-2)*.459
        street_arch(wing,xx,-.183,.21,.459,.305,.662,.174,.172,.925,('travertine','pale_cut','honey_cut'))
        archivolt(wing,xx,-.19,.662,.177,.173,.039,LIMESTONE)
    for j in range(6):
        dressed_column(wing,(j-2.5)*.459,-.202,.207,.429,.038)
    mould(wing,0,-.008,.907,2.355,.397)
    hip(wing,0,0,1.060,2.405,.514,.169,5,19,TERRA)
    for j in range(18):
        wing.bevel_box((j-8.5)*.124,-.23,1.014,.048,.076,.045,'pale_cut',.008)
    place(g,wing,side*1.514,-.543,yaw=-side*pi/2)
    crest_banner(g,side*1.516,-1.754,.99,.26,.475)


def build_eco(g):
    inlaid_walk(g)
    globe(g,-1.033)
    for side in (-1,1):
        arcade_wing(g,side)
    y=.768
    g.box(0,y,.176,3.02,1.76,1.62,'ochre_render')
    for z,w,d in ((.185,3.087,1.82),(1.712,3.102,1.832)):
        mould(g,0,y,z,w,d)
    hip(g,0,y,1.864,3.15,1.89,.235,7,23,TERRA)
    for side in (-1,1):
        for end in (-1,1):
            for j in range(10):
                g.bevel_box(side*1.472,y+end*.845,.333+j*.134,.151+.035*(j%2),
                            .14+.033*((j+1)%2),.130,'travertine',.008)
        for j in range(3):
            yy=y+(j-1)*.47
            florentine_light(g,side*1.521,yy,.843,.259,.588,side*pi/2)
        for xx in (-.71,0,.71):
            florentine_light(g,xx,y+side*.888,.859,.255,.602,0 if side<0 else pi)
        for xx in (-1.20,1.20):
            plaque=Joinery()
            plaque.bevel_box(0,-.024,.813,.34,.049,.54,'pale_cut',.014)
            plaque.box(0,-.053,.836,.285,.03,.493,'antique')
            sun(plaque,0,-.076,1.065,.115)
            place(g,plaque,xx,y+side*.885,yaw=0 if side<0 else pi)
    clipped(g,0,-.346,.176,2.16,.546,.170,'pale_cut',.027)
    for j in range(5):
        g.bevel_box(0,-.723+j*.068,.174,2.16-j*.010,.107,.037+j*.034,'travertine',.008)
    for j in range(6):
        x=(j-2.5)*.377
        dressed_column(g,x,-.464,.347,.984,.077)
        if j<5:
            pts=[]
            for k in range(15):
                t=k/14; pts.extend([(x+.377*t,-.475,1.35-.082*sin(pi*t)-d*(.015+.062*sin(pi*t))) for d in (0,1)])
            faces=[(2*k,2*k+2,2*k+3,2*k+1) for k in range(14)]
            g.solid(pts,faces,'team')
    mould(g,0,-.283,1.366,2.18,.455)
    pediment(g,-.539,1.521)
    drum=1.988
    spun(g,0,y,[(drum,.918),(drum+.045,.932),(drum+.085,.865),(drum+.558,.865),
                 (drum+.576,.914),(drum+.615,.931),(drum+.644,.887)],24,
         ['honey_cut','pale_cut','ochre_render','travertine','pale_cut','antique'],pi/24)
    for j in range(12):
        a=j*tau/12
        pane=Joinery()
        florentine_light(pane,0,-.004,0,.271,.393,0)
        archivolt(pane,0,-.026,.23,.14,.172,.031,LIMESTONE,9)
        place(g,pane,.864*sin(a),y-.864*cos(a),drum+.124,a)
        b=a+pi/12
        dressed_column(g,.864*sin(b),y-.864*cos(b),drum+.070,.489,.039)
    domed_lantern(g,y,drum+.635)

