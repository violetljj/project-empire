"""Xuanyao muster hall, covered archery butts and imperial remount stalls."""
from math import cos, pi, sin, tau

from building_craft import Joinery
from gen_wave3_stable import resident, trough
from gen_wave3_yards import quiver
from m18_archery_courts import target
from m18_stables import PAINT as STUD
from m18_w2_civ_landmarks_east_academy import brackets, carved_beam, chinese_column
from m18_w2_civ_landmarks_east_surfaces import cord, oval, skin, streamer
from m18_w2_exotic_dark_east_asia import cloth, lattice, roof
from royal_masonry import clipped, crest_banner, place, spun


PAINT = STUD | {
    'redBeam': ('a14833','wood'), 'weathered': ('ac794d','wood'),
    'blueBracket': ('306767','wood'), 'oldGold': ('daa859','gilt_bronze'),
    'paleMarble': ('d1c7b1','marble'), 'warmAshlar': ('bcae99','stone'),
    'flagstone': ('b5aa95','stone'), 'flaglight': ('c5baa5','stone'),
    'joint': ('837d70','masonry'), 'earthwall': ('e6d8bd','plaster'),
    'courtSand': ('c6ad86','plaster'), 'celadon': ('59877c','glazed_tile'),
    'ash': ('426e64','glazed_tile'), 'ash_lit': ('577f71','glazed_tile'),
    'ash_dark': ('33594e','glazed_tile'), 'clayridge': ('a58252','bronze'),
    'heartwood': ('563b30','wood'), 'depth': ('4c352a','wood'),
    'ringred': ('943f30','leather'), 'ringblue': ('466376','cloth'),
    'brass': ('ddae60','gilt_bronze'), 'chalk': ('d4cbb5','plaster'),
    'drumhead': ('d7b785','leather'), 'drumshell': ('a74436','wood'),
    'porcelain': ('b3cab4','glazed_tile'), 'cord': ('b69b70','rope'),
}


def pavers(g, w, d, cx, cy, z, nx, ny):
    clipped(g,cx,cy,z-.024,w,d,.031,'joint',.016)
    for j in range(ny):
        shift=.5*(j%2)
        for i in range(nx+1):
            a=max(0,i-shift); b=min(nx,i+1-shift)
            if b<=a: continue
            xx=cx+w*((a+b)/(2*nx)-.5); yy=cy+d*((j+.5)/ny-.5)
            clipped(g,xx,yy,z+.006,w*(b-a)/nx-.005,d/ny-.005,.020,
                    ('flagstone','flaglight','warmAshlar','flagstone')[(i*3+j*7)%4],.006)


def timber_screen(g, w, h, z, solid=True):
    """One plaster infill panel with a timber dado and square wooden window."""
    if solid:
        g.box(0,.017,z,w,.070,h,'earthwall')
    g.box(0,-.027,z,w,.075,.23*h,'redBeam')
    for i in range(8):
        g.bevel_box(w*((i+.5)/8-.5),-.065,z+.014,w/8-.008,.035,.20*h,'weathered',.006)
    for s in (-1,1):
        g.box(s*(w-.035)/2,-.05,z,.045,.085,h,'redBeam')
    for v in (.25,.89):
        g.box(0,-.045,z+h*v,w,.078,.036,'redBeam')
    lattice(g,0,-.045,z+.38*h,.74*w,.40*h)


def main_frame(g, width, cy, depth, floor, eave, panels, open_front=False):
    """Independent bays preserve the column silhouettes around the open forecourt."""
    front,back=cy-depth/2,cy+depth/2
    # A tapered timber loft joins the post heads to the pitched roof. From
    # the flank its underside reads as a continuous dark eave behind the brackets.
    loft=[[(sx*width*w/2,cy+sy*depth*d/2,eave+dz)
           for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
          for w,d,dz in ((.98,.97,-.160),(.98,.97,.043),(.72,.42,.190))]
    g.rings(loft,'heartwood')
    for y in (front,back):
        for i in range(panels+1):
            x=width*(i/panels-.5)
            chinese_column(g,x,y,floor,eave-floor-.10,.065)
            brackets(g,x,y,eave-.20,.13)
        carved_beam(g,0,y,eave-.10,width+.15)
    w=width/panels
    for i in range(panels):
        x=width*((i+.5)/panels-.5)
        panel=Joinery()
        timber_screen(panel,w-.075,eave-floor-.12,floor)
        place(g,panel,x,back,yaw=pi)
        if not open_front and i!=panels//2:
            place(g,panel,x,front+.085)
    for side in (-1,1):
        panel=Joinery()
        timber_screen(panel,depth-.04,eave-floor-.12,floor)
        place(g,panel,side*width/2,cy,yaw=side*pi/2)
        g.box(side*width/2,cy,eave-.08,.095,depth+.12,.11,'redBeam')
    for i in range(panels*4+1):
        x=width*(i/(panels*4)-.5)
        g.stick((x,front-.13,eave-.024),(x,back+.13,eave-.024),.043,'heartwood')


def standard(g,x,y,z,h,w):
    g.pillar(x,y,z,.035,.022,h,'redBeam',10)
    spun(g,x,y,[(z+h-.05,.021),(z+h,.041),(z+h+.025,.026),(z+h+.105,.002)],10,
         ['oldGold','oldGold','oldGold'])
    for j in range(2):
        top=z+h-.09-j*.28*h
        streamer(g,(x,y,top),(x+w,y+.055,top-.04),.22*h if j==0 else .12*h,'team',j)
        g.stick((x,y,top+.007),(x+w,y+.055,top-.033),.015,'oldGold',n=6)


def signal_drum(g, x, front, z):
    """A stretched hide face, nailheads, lacquered barrel and a stout timber cradle."""
    r=.293; center=z+.435
    for s in (-1,1):
        g.stick((x+s*.31,front+.065,z),(x+s*.17,front+.070,center+.08),.052,'redBeam')
        g.stick((x+s*.17,front+.108,z),(x+s*.31,front+.12,center+.06),.047,'redBeam')
    g.box(x,front+.080,z+.055,.79,.085,.06,'weathered')
    stages=[(0,.89),(.025,.965),(.049,1.00),(.108,1.05),(.203,1.04),(.272,.986),(.305,.90)]
    g.rings([[(x+r*rad*cos(tau*k/36),front+d,center+r*rad*sin(tau*k/36)) for k in range(36)]
             for d,rad in stages],['drumhead']+['drumshell']*(36*(len(stages)-1))+['drumhead'])
    for d in (.02,.28):
        cord(g,[(x+.954*r*cos(tau*k/36),front+d,center+.954*r*sin(tau*k/36)) for k in range(37)],
             .013,'oldGold',6)
    for k in range(24):
        a=tau*k/24
        g.stick((x+r*.842*cos(a),front+.009,center+r*.842*sin(a)),
                (x+r*.842*cos(a),front-.007,center+r*.842*sin(a)),.018,'brass',n=6)
    for r2 in (.08,.135):
        cord(g,[(x+r2*cos(k*tau/24),front-.007,center+r2*sin(k*tau/24)) for k in range(25)],.006,'ringred',4)


def ceremonial_rack(g,x,y,z):
    for side in (-1,1):
        g.box(x+side*.22,y,z,.052,.20,.047,'warmAshlar')
        g.box(x+side*.22,y,z+.045,.031,.04,.38,'redBeam')
    for level in (.09,.32):
        g.box(x,y,z+level,.49,.042,.035,'weathered')
    for j in range(6):
        xx=x+(j-2.5)*.069; h=.52+.045*(j%2)
        g.stick((xx,y-.028,z+.035),(xx,y+.018,z+h),.014,'oak',n=6)
        g.front([(xx-.027,z+h),(xx-.012,z+h+.059),(xx+.016,z+h+.099),(xx+.016,z+h)],
                y+.010,.010,'metal')


def barracks(g):
    pavers(g,2.84,2.52,0,0,.028,10,9)
    clipped(g,0,.23,.054,2.36,1.68,.204,'warmAshlar',.04)
    clipped(g,0,.23,.252,2.42,1.72,.067,'paleMarble',.024)
    for j in range(4):
        clipped(g,0,-.875+.075*j,.056+j*.060,1.12-.036*j,.31,.073,'flaglight',.015)
    main_frame(g,2.14,.29,1.38,.316,1.435,3)
    signal_drum(g,0,-.40,.32)
    roof(g,0,.29,1.435,2.72,1.94,.62,.53,34,9,5,True)
    for sign in (-1,1):
        standard(g,sign*1.265,-.57,.055,1.23,sign*.24)
        ceremonial_rack(g,sign*.97,-.90,.056)
        cloth(g,sign*.708,-.47,1.317,.60,.185,3)


def rail(g,x1,y1,x2,y2,n):
    for i in range(n+1):
        t=i/n; x=x1+(x2-x1)*t; y=y1+(y2-y1)*t
        g.bevel_box(x,y,.05,.071,.071,.32,'redBeam',.008)
        g.pillar(x,y,.368,.047,.019,.043,'oldGold',8)
    for h in (.14,.298):
        g.stick((x1,y1,h),(x2,y2,h),.036,'redBeam')


def archery_range(g):
    clipped(g,0,0,.002,2.84,2.86,.055,'courtSand',.034)
    # The three pale scoring lanes run out of the shooting gallery into a clear sand court.
    for j in range(4):
        x=-1.10+j*.73
        g.box(x,-.41,.057,.014,1.65,.0035,'chalk')
    gallery=.79
    main_frame(g,2.36,gallery,.68,.059,1.06,3,open_front=True)
    roof(g,0,gallery,1.055,2.78,1.16,.34,1.27,30,8,5,True)
    for x in (-.785,0,.785):
        target(g,x,.479,.299,False)
    for side in (-1,1):
        rail(g,side*1.32,-1.32,side*1.32,.33,5)
        rail(g,side*.24,-1.32,side*1.32,-1.32,3)
        standard(g,side*1.24,.23,.055,1.20,side*.22)
        crest_banner(g,side*.79,-1.35,.302,.29,.184)
    quiver(g,1.13,-.82)
    quiver(g,1.13,-.52)


def haynet(g,x,y,top):
    oval(g,(x,y,top-.24),(.096,.095,.143),'wheat',14,9)
    for strand in range(8):
        for direction in (-1,1):
            path=[]
            for j in range(13):
                angle=tau*strand/8+direction*.97*j/12
                r=.103*sin(pi*j/12)**.69
                path.append((x+r*cos(angle),y+r*sin(angle),top-.045-.346*j/12))
            cord(g,path,.004,'cord',4)
    g.stick((x,y,top-.046),(x,y,top+.014),.021,'cord',n=6)


def horse_plaque(g):
    # Celadon horse relief silhouetted against the cinnabar stable gable.
    shape=[(-.090,-.039),(-.06,.054),(-.006,.100),(.008,.158),(.037,.111),
           (.071,.143),(.074,.083),(.123,.025),(.141,-.058),(.105,-.076),
           (.077,-.035),(.036,-.026),(.002,-.091),(-.111,-.106)]
    for y,sz,tag in ((-.959,1.12,'oldGold'),(-.970,1,'porcelain')):
        g.front([(u*sz,1.238+v*sz) for u,v in shape],y,.022,tag)
    g.stick((.073,-.970,1.294),(.073,-.988,1.294),.020,'depth',n=7)


def stable(g):
    pavers(g,2.83,1.98,0,0,.023,11,6)
    main_frame(g,2.44,.03,1.18,.056,1.066,3,open_front=True)
    roof(g,0,.04,1.066,2.88,1.55,.43,1.02,29,7,5,True)
    for x in (-.405,.405):
        g.box(x,.02,.086,.06,.98,.58,'weathered')
    for j,x in enumerate((-.81,0,.81)):
        for n in range(8):
            xx=x+(n-3.5)*.099
            g.bevel_box(xx,-.558,.072,.096,.052,.38,'redBeam' if n%3 else 'weathered',.006)
        for z in (.112,.427):
            g.box(x,-.591,z,.81,.047,.036,'heartwood')
        if j!=1:
            crest_banner(g,x,-.62,.517,.52,.34)
            haynet(g,x,-.43,1.00)
    resident(g,.005,-.336,.037,.21,.94)
    # The projecting cross gable shades the central stall entrance.
    g.front([(-.52,1.059),(.52,1.059),(0,1.481)],-.94,.70,'redBeam')
    dormer=Joinery()
    roof(dormer,0,0,1.062,.73,1.14,.44,.365,13,5,4,False)
    place(g,dormer,0,-.61,yaw=pi/2)
    horse_plaque(g)
    trough(g,.385,-.819)
    for sign in (-1,1):
        rail(g,sign*1.26,-.89,sign*1.26,-.64,1)
