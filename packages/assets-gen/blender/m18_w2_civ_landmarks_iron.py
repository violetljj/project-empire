"""M18 workshops. The upper arsenal hall and open fitting bay share a working court."""
from math import cos, pi, sin, tau
from building_craft import Joinery
from royal_masonry import clipped, place
from m18_w2_civ_landmarks_ironwork import PAINT, add, banner, dressed, paving, shingle_field, turn
from m18_w2_civ_landmarks_ironfoundry import steam_foundry
from m18_w2_civ_landmarks_ironhall import mead_hall


def slate_plane(g,start_x,end_x,back,front,high,low,rows,cols):
    direction=1 if front>back else -1
    def at(u,v):
        return (start_x+(end_x-start_x)*u,back+(front-back)*v,high+(low-high)*v)
    pts=[at(0,0),at(1,0),at(1,1),at(0,1)]
    g.rings([pts,[(x,y,z-.039) for x,y,z in pts]],'yard_frame')
    shingle_field(g,at,lambda u,v:(0,direction*(high-low),abs(front-back)),
                  rows,cols,('yard_slate','yard_blue','yard_slate','yard_grey','yard_dark'),.012)
    for u in (0,1):
        g.stick(at(u,0),at(u,1),.044,'yard_oak')
    g.stick(at(0,1),at(1,1),.041,'yard_frame')


def collar(g,x,y,z,w,d,rings,tags,n=20):
    for i,((h,a),(hh,b)) in enumerate(zip(rings,rings[1:])):
        pts=[(x+w*k*cos(j*tau/n),y+d*k*sin(j*tau/n),z+t) for t,k in ((h,a),(hh,b)) for j in range(n)]
        add(g,pts,[(j,(j+1)%n,n+(j+1)%n,n+j) for j in range(n)],tags[i%len(tags)])


def harness(g,x,y,z,scale):
    """Unoccupied padded rack in the outfitting bay with articulated arm and skirt plates."""
    kit=Joinery()
    kit.stick((0,0,0),(0,0,.427),.032,'yard_oak')
    kit.stick((-.11,0,.012),(.11,0,.012),.029,'yard_oak')
    kit.stick((0,-.06,.012),(0,.066,.012),.029,'yard_oak')
    collar(kit,0,0,.15,.082,.05,[(0,.94),(.052,.90),(.11,.80),(.143,.78)],
           ['yard_mail','yard_mail','yard_skin'])
    collar(kit,0,0,.24,.103,.063,[(0,.73),(.028,.80),(.106,1.03),(.141,.85),
           (.150,.34)],['yard_skin','yard_plate','metal','yard_plate'])
    for side in (-1,1):
        for i in range(3):
            collar(kit,side*(.082+i*.005),0,.332-i*.018,.039,.048,
                   [(0,.96),(.017,.83),(.024,.44)],['yard_plate','metal'],14)
        collar(kit,side*.094,0,.223,.025,.03,[(0,.78),(.054,.98),(.088,.93)],['yard_mail'])
    collar(kit,0,0,.394,.047,.044,[(0,1.07),(.012,1.11),(.024,1),(.044,.78),(.063,.32),
           (.069,.014)],['yard_strap','metal','metal','yard_plate','yard_plate'])
    for point in kit.verts: point*=scale
    place(g,kit,x,y,z)


def badge(g,x,y,z,w,h,tag,emblem=True):
    outline=[(-.5,.48),(.5,.48),(.47,.02),(.31,-.25),(0,-.50),(-.31,-.25),(-.47,.02)]
    g.front([(x+u*w,z+v*h) for u,v in outline],y-.012,.025,'hall_boss')
    g.front([(x+u*w*.89,z+v*h*.90) for u,v in outline],y-.017,.013,tag)
    if emblem:
        for k in (-1,1):
            g.stick((x-k*.23*w,y-.023,z-.13*h),(x+k*.24*w,y-.023,z+.26*h),
                    .009,'hall_brass',n=5)


def chest(g,x,y,z,w):
    clipped(g,x,y,z,w,.16,.128,'yard_frame',.009)
    for i in range(6):
        g.box(x+(i-2.5)*w/6,y,z+.129,w/6-.002,.163,.017,
              'yard_oak' if i%3 else 'oak')
    for side in (-1,1):
        g.box(x+side*.31*w,y,z+.145,.026,.174,.009,'yard_strap')
        g.box(x+side*.31*w,y-.082,z+.011,.026,.009,.143,'yard_strap')
    g.box(x,y-.09,z+.085,.034,.014,.045,'hall_boss')


def cart(g,x,y):
    local=Joinery()
    for j in range(7):
        local.box((j-3)*.038,0,.161,.036,.37,.03,'yard_oak')
    for s in (-1,1):
        local.box(s*.139,0,.178,.025,.39,.066,'yard_frame')
        local.stick((s*.139,.18,.15),(s*.122,-.485,.05),.025,'yard_oak')
        turn(local,(s*.183,0,.120),(s,0,0),[(0,.115),(.006,.122),(.022,.122),(.025,.106),
             (.025,.092),(.004,.092)],22,['yard_frame','yard_strap','yard_strap','yard_oak','yard_frame'])
        for i in range(8):
            a=i*tau/8
            local.stick((s*.196,0,.120),(s*.196,.099*cos(a),.120+.099*sin(a)),.015,'yard_oak')
    local.stick((-.217,0,.12),(.217,0,.12),.041,'yard_strap',n=10)
    place(g,local,x,y,.05,-.70)


def arsenal(g):
    # The yard is continuous from the workshop threshold to the handcart.
    # The mortar bed also closes the narrow joints between setts at ground level.
    g.box(0,-.08,0,2.68,2.55,.030,'mortar')
    paving(g,0,-.08,2.70,2.57,14,9)
    hall_y=.398
    width,depth=2.52,1.27
    wallfront=hall_y-depth/2
    g.box(0,hall_y,0,width,depth,.392,'mortar')
    g.box(0,hall_y,.345,width-.013,depth-.012,.86,'yard_plaster')
    for side in (-1,1):
        frame=Joinery()
        frame.front([(-depth/2,1.18),(depth/2,1.18),(depth/2,1.285),(0,1.775),
                     (-depth/2,1.285)],-.015,.06,'yard_plaster')
        for i in range(4):
            rowz=.052+i*.07
            for j in range(7):
                clipped(frame,(j-3)*.18,-.015,rowz,.176,.055,.068,
                        ('stone','ashlar','iron_ash')[(i+j)%3],.012)
        frame.box(0,-.037,1.024,depth,.025,.122,'yard_glass')
        for j in range(8):
            frame.box((j-3.5)*.162,-.061,1.023,.017,.027,.124,'yard_oak')
        for zz in (.354,.698,1.007,1.169):
            frame.box(0,-.043,zz,depth+.025,.059,.052,'yard_frame')
        for j in (-1,0,1):
            u=j*.60
            frame.box(u,-.052,.057,.062,.065,1.68-.535*abs(j),'yard_frame')
            if j:
                frame.stick((0,-.054,1.012),(u,-.054,.41),.044,'yard_oak')
                frame.stick((u,-.052,1.20),(0,-.052,1.74),.048,'yard_frame')
        place(g,frame,side*1.251,hall_y,0,side*pi/2)
    for s in (-1,1):
        yy=hall_y+s*depth/2
        for course in range(4):
            lo=.055+.073*course
            for j in range(14):
                if s<0 and j>9: continue
                clipped(g,(j-6.5)*.180,yy,lo,.177,.064,.071,('ashlar','stone',
                        'mossstone')[(j+course*2)%3],.011)
        g.box(0,yy+s*.017,1.025,2.46,.025,.12,'yard_glass')
        for k in range(24):
            g.box((k-11.5)*.106,yy+s*.036,1.025,.016,.024,.128,'yard_oak')
        for zz in (.354,.715,1.015,1.164):
            g.box(0,yy+s*.037,zz,2.56,.068,.05,'yard_frame')
        for j in range(7):
            xx=(j-3)*.411
            g.box(xx,yy+s*.045,.185,.063,.075,1.015,'yard_frame')
    slate_plane(g,-1.339,1.339,hall_y,hall_y+.745,1.777,1.207,8,22)
    slate_plane(g,-1.339,1.339,hall_y,hall_y-.745,1.777,1.207,8,22)
    turn(g,(-1.363,hall_y,1.776),(1,0,0),[(0,.035),(2.726,.035)],10,'yard_grey')
    # Open-front fitting range. Cross-braces and collars create a real opening to the stock room.
    xs=(-1.239,-.581,.089,.710)
    for xx in xs:
        clipped(g,xx,-.94,.052,.128,.14,.172,'ashlar',.017)
        g.bevel_box(xx,-.94,.218,.079,.079,.632,'yard_frame',.007)
        for sign in (-1,1):
            if (xx==xs[0] and sign<0) or (xx==xs[-1] and sign>0): continue
            g.stick((xx,-.94,.68),(xx+sign*.158,-.94,.861),.047,'yard_oak')
        g.stick((xx,-.93,.725),(xx,-.63,.942),.039,'yard_frame')
    g.box(-.263,-.94,.838,2.13,.086,.075,'yard_frame')
    slate_plane(g,-1.34,.784,-.278,-1.036,1.035,.877,7,18)
    # Two reinforced leaves and a team standard under the clearstorey.
    for j in range(12):
        g.box(.776+j*.041,wallfront-.09,.064,.039,.049,.673,
              ('yard_oak','oak','yard_frame')[(j//3+j)%3])
    for xx in (.836,1.146):
        for zz in (.27,.55):
            g.box(xx,wallfront-.12,zz,.159,.021,.026,'yard_strap')
    banner(g,1.011,wallfront-.147,1.012,.317,.334)
    for sign in (-1,1):
        g.stick((1.011+sign*.062,wallfront-.197,.774),
                (1.011-sign*.062,wallfront-.197,.916),.013,'hall_brass')
        g.stick((1.011-sign*.080,wallfront-.197,.904),
                (1.011-sign*.047,wallfront-.197,.930),.024,'hall_brass')
    for j,(xx,tag) in enumerate(zip(xs[1:],('team','oxblood','yard_skin'))):
        badge(g,xx,-.989,.668,.131,.179,tag)
    for j in range(3):
        harness(g,-1.135+.187*j,-.718,.058,1.15-.05*j)
    for yy in (-.51,-.74):
        for xx in (-.29,.05):
            g.box(xx,yy,.059,.035,.035,.204,'yard_frame')
    for j in range(3): g.box(-.12,-.538-.08*j,.263,.47,.077,.028,'yard_oak')
    for k in range(3):
        chest(g,.266+.023*(k%2),-.48,.06+.146*k,.31)
    for xx in (.417,.697):
        g.stick((xx,-.811,.066),(xx,-.632,.474),.027,'yard_frame')
    for i,tag in enumerate(('yard_skin','hall_honey','team','oxblood')):
        badge(g,.447+.066*i,-.758,.279,.116,.309,tag)
    cart(g,-.27,-1.077)
