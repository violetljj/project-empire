"""Imperial Ordnance Command: a parade gate and crenellated round towers below a seal belfry."""

from math import cos, pi, sin, tau
from building_craft import Joinery
from gen_guilds import panel
from royal_masonry import clipped, crest_banner, lancet, opening, place, spun
from m18_w2_courts_landmarks_stonework import (
    LIMESTONE, archivolt, ashlar, hip, inlaid_walk, mould, sun, tube,
)

SLATES=('azure_slate','slate_light','azure_slate','slate_dusk')


def ward(g,x,y,w,d,z,h,rows):
    g.box(x,y,z,w,d,h,'lime')
    for xx,yy,span,yaw in ((x,y-d/2,w,0),(x+w/2,y,d,pi/2),
                           (x,y+d/2,w,pi),(x-w/2,y,d,-pi/2)):
        ashlar(g,xx,yy,z,span,h,rows,max(3,round(span*5)),yaw=yaw)
    mould(g,x,y,z+h,w+.043,d+.043)


def corbels(g,x,y,z,length,yaw,pieces):
    band=Joinery()
    for i in range(pieces):
        px=((i+.5)/pieces-.5)*length
        w=length/pieces*.52
        # An ogee bracket projects out in three dressed courses.
        band.rings([[(px+u*width,v*dep-.012,z+dz) for u,v in ((-.5,-1),(.5,-1),(.5,0),(-.5,0))]
                    for dz,width,dep in ((0,w*.64,.027),(.056,w*.70,.053),
                                         (.093,w*.85,.096),(.144,w,.13))],'travertine')
        band.bevel_box(px,-.066,z+.14,w+.012,.15,.050,'pale_cut',.009)
    place(g,band,x,y,yaw=yaw)


def dormer(g,x,y,z,yaw=0):
    dorm=Joinery()
    outline=[(-.084,0),(.084,0),(.084,.160),(0,.257),(-.084,.160)]
    dorm.front(outline,0,.124,'travertine')
    dorm.front([(a*.71,b*.84+.006) for a,b in outline],-.010,.034,'dusk')
    dorm.box(0,-.024,.026,.013,.016,.141,'antique')
    for sign in (-1,1):
        dorm.stick((0,-.038,.267),(sign*.105,-.038,.148),.024,'pale_cut')
        dorm.solid([(0,-.05,.263),(sign*.109,-.05,.153),(sign*.109,.208,.166),(0,.208,.305)],
                   [(0,1,2,3)],'azure_slate')
    place(g,dorm,x,y,z,yaw)


def tower(g,x,y):
    n=24
    spun(g,x,y,[(.178,.424),(.23,.448),(.385,.424),(.41,.400),
                 (1.43,.379),(1.584,.436),(1.626,.455)],n,
         ['basalt','basaltlit','pale_cut','lime','honey_cut','pale_cut'],pi/n)
    # Tangential ashlar facings of equal chords join in alternating bonds.
    for j in range(13):
        z=.212+j*.093
        radius=(.433-.021*j/2 if j<=2 else .402-.020*(j-2)/10)
        for i in range(n):
            a=(i+.5*(j%2))*tau/n
            r=radius+.004*sin(i*2.71+j)
            angle=pi/n-.002
            def vertex(t,rr,zz):
                return (x+rr*sin(a+t),y-rr*cos(a+t),zz)
            contour=[(-angle+.014,z+.002),(angle-.017,z+.002),(angle,z+.014),
                     (angle,z+.078),(angle-.010,z+.089),(-angle+.017,z+.089),
                     (-angle,z+.077),(-angle,z+.017)]
            pts=[vertex(t,r-.011,zz) for t,zz in contour]
            pts.extend(vertex(t*.94,r+.004,(zz-z-.044)*.88+z+.044) for t,zz in contour)
            faces=[tuple(range(8,16))]+[(k,(k+1)%8,8+(k+1)%8,8+k) for k in range(8)]
            g.solid(pts,faces,('basalt','basaltlit')[(i+j)%2] if j<2 else LIMESTONE[(j*7+i*13+i*j)%5])
    for j in range(n):
        a=j*tau/n
        corbels(g,x+.38*sin(a),y-.38*cos(a),1.385,.107,a,1)
        if j%2: continue
        wedge=Joinery()
        wedge.bevel_box(0,0,1.614,.116,.079,.115,'travertine',.010)
        wedge.bevel_box(0,0,1.722,.118,.086,.028,'pale_cut',.007)
        place(g,wedge,x+.409*sin(a),y-.409*cos(a),yaw=a)
    for a in (-pi/2,0,pi/2,pi):
        slit=Joinery()
        lancet(slit,0,0,.594,.09,.326,'honey_cut',False)
        place(g,slit,x+.413*sin(a),y-.413*cos(a),yaw=a)
    crest_banner(g,x,y-.406,1.375,.31,.642)
    sun(g,x,y-.474,1.134,.093)


def belfry(g,x,y,z):
    ward(g,x,y,.69,.67,z,.307,3)
    for sx in (-1,1):
        for sy in (-1,1):
            px,py=x+sx*.273,y+sy*.267
            g.bevel_box(px,py,z+.445,.114,.113,.510,'travertine',.008)
            g.pillar(px,py,z+.454,.062,.052,.459,'pale_cut',12)
    for xx,yy,yaw in ((x,y-.31,0),(x+.319,y,pi/2),(x,y+.31,pi),(x-.319,y,-pi/2)):
        arc=Joinery()
        opening(arc,0,-.023,0,.208,.199,.183,.048,.095)
        archivolt(arc,0,-.044,.199,.213,.183,.034,LIMESTONE,11)
        place(g,arc,xx,yy,z+.467,yaw)
    spun(g,x,y,[(z+.528,.149),(z+.545,.176),(z+.582,.149),(z+.654,.120),
                 (z+.760,.098),(z+.784,.087),(z+.808,.044)],24,
         ['antique','giltshade','antique','gilt','antique','giltshade'])
    g.stick((x-.18,y,z+.818),(x+.18,y,z+.818),.041,'oak',n=8)
    mould(g,x,y,z+.875,.68,.67)
    # The four creased copper faces of the campanile have a concave profile.
    shaft=[(z+1.025,.422),(z+1.060,.433),(z+1.105,.357),
           (z+1.214,.247),(z+1.338,.147),(z+1.441,.079),(z+1.476,.057)]
    corners=((-1,-1),(1,-1),(1,1),(-1,1))
    g.rings([[(x+u*r,y+v*r,level) for u,v in corners] for level,r in shaft],'greenlead')
    for j in range(4):
        u,v=corners[j]
        tube(g,[(x+u*r,y+v*r,level+.009) for level,r in shaft],.012,'antique')
    spun(g,x,y,[(z+1.47,.055),(z+1.49,.061),(z+1.52,.028),(z+1.566,.017)],12,
         ['gilt','giltlit','antique'])
    sun(g,x,y-.012,z+1.623,.082)


def frontispiece(g):
    y=-1.196
    g.front([(-.51,.288),(.51,.288),(.51,1.331),(0,1.638),(-.51,1.331)],y,.178,'honey_cut')
    door=[(-.337,.302),(.337,.302),(.337,.850),(.285,1.02),(.155,1.18),(0,1.285),
          (-.155,1.18),(-.285,1.02),(-.337,.850)]
    g.front(door,y-.019,.039,'giltshade')
    for sx in (-1,1):
        for j in range(3):
            x=sx*(.059+j*.110)
            for k in range(4 if j==0 else 3):
                z=.341+k*.199
                g.bevel_box(x,y-.045,z,.103,.031,.184,'antique',.009)
                sun(g,x,y-.066,z+.091,.035)
        for layer in range(3):
            offset=.339+.039*layer
            path=[(sx*offset,y-.028-layer*.008,.299),(sx*offset,y-.028-layer*.008,.849)]
            for j in range(1,13):
                t=j/12
                path.append((sx*offset*(1-t**1.72),y-.028-layer*.008,.849+(.448+.044*layer)*t))
            tube(g,path,.020,'pale_cut' if layer!=1 else 'travertine',8)
        g.stick((0,y-.013,1.651),(sx*.544,y-.013,1.337),.045,'pale_cut',n=6)
        g.pillar(sx*.487,y-.041,1.309,.044,.021,.191,'pale_cut',8)
    sun(g,0,y-.052,1.467,.088)
    for j in range(6):
        g.bevel_box(0,-1.493+j*.056,.177,.984-.018*j,.091,.026+j*.025,'pale_cut',.008)


def build_mil(g):
    inlaid_walk(g)
    for j in range(3):
        for s in (-1,1):
            y=-1.790+j*.064
            panel(g,[(0,y,.182),(s*.69,y+.189,.182),(s*.69,y+.214,.182),(0,y+.025,.182)],
                  (0,0,1),'gilt' if j!=1 else 'marble_black')
    cy=.897
    ward(g,0,cy,2.967,1.354,.178,1.778,15)
    for x,y,span,yaw,n in ((0,.215,2.982,0,20),(0,1.578,2.982,pi,20),
                           (-1.49,cy,1.34,-pi/2,9),(1.49,cy,1.34,pi/2,9)):
        corbels(g,x,y,1.858,span,yaw,n)
    for i in range(7):
        x=(i-3)*.398
        lancet(g,x,.193,.707,.175,.545)
        if i%2==0:
            lancet(g,x,.195,1.48,.101,.225,'pale_cut',False)
    hip(g,0,cy,2.103,3.154,1.577,.531,9,24,SLATES)
    for i in (-1,0,1):
        dormer(g,i*.74,cy-.660,2.199)
        dormer(g,i*.74,cy+.660,2.199,pi)
    crest_banner(g,0,.135,1.913,.370,1.024)
    sun(g,0,.066,1.622,.100)
    for s in (-1,1):
        x=s*1.262
        ward(g,x,-.381,.571,1.652,.178,1.045,8)
        hip(g,x,-.381,1.375,.727,1.724,.311,6,16,SLATES)
        for j in (-1,0,1):
            yy=-.389+j*.456
            wall=Joinery()
            lancet(wall,0,0,0,.206,.527)
            archivolt(wall,0,-.025,.33,.094,.165,.036,LIMESTONE,9)
            place(g,wall,x+s*.302,yy,.516,s*pi/2)
            dormer(g,x+s*.290,yy,1.421,s*pi/2)
        tower(g,s*1.245,-1.13)
        clipped(g,s*.749,-1.076,.176,.608,.166,.987,'travertine',.017)
        corbels(g,s*.743,-1.168,1.014,.575,0,4)
        crest_banner(g,s*.726,-1.177,1.104,.174,.473)
    frontispiece(g)
    belfry(g,0,cy,2.425)

