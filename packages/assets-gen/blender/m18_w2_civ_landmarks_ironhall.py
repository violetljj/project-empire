"""Ship-ridge mead hall with clasped dragon terminals and a carved feast porch."""
from math import cos, pi, sin, tau
from building_craft import Joinery
from royal_masonry import clipped, place
from m18_w2_civ_landmarks_ironwork import add, shingle_field, tube, turn


def dragon(g,x,y,z,side,scale=1):
    """An open-jawed terminal with a separate hooked lower jaw and pierced eye."""
    outline=[(-.13,-.17),(-.03,-.12),(.035,-.035),(.061,.075),(.042,.177),
             (.02,.221),(.076,.201),(.115,.165),(.167,.182),(.248,.161),
             (.244,.119),(.226,.091),(.206,.109),(.16,.127),(.135,.129),
             (.138,.077),(.16,.047),(.205,.055),(.238,.082),(.222,.034),
             (.189,.008),(.141,.009),(.097,.053),(.092,-.011),(.063,-.095),
             (.011,-.164),(-.056,-.196)]
    def p(u,v): return x+side*scale*u,z+scale*v
    pts=[p(a,b) for a,b in outline]
    g.front(pts,y-.041*scale,.082*scale,'hall_carve')
    for face in (-1,1):
        yy=y+face*.044*scale
        line=[(-.087,-.151),(-.005,-.104),(.059,-.014),(.076,.09),
              (.060,.169),(.103,.145),(.153,.158),(.209,.145)]
        tube(g,[(a,yy,b) for a,b in (p(u,v) for u,v in line)],
             .010*scale,'hall_ribbon',6)
        eye=p(.146,.153)
        turn(g,(eye[0],yy,eye[1]),(0,face,0),[(0,.019*scale),(.009*scale,.014*scale),
             (.012*scale,.004*scale)],10,'hall_boss')
        for j in range(3):
            xx,zz=p(.16+.022*j,.126-.003*j)
            g.pillar(xx,yy,zz-.018*scale,.0008,.007*scale,.019*scale,'sap',5)


def shield(g,x,y,z,r,yaw=0):
    piece=Joinery()
    turn(piece,(0,0,0),(0,-1,0),[(0,.95*r),(.013,r),(.025,.98*r),(.030,.84*r),
        (.035,.26*r)],24,['hall_hide','hall_boss','hall_boss','team'])
    turn(piece,(0,-.031,0),(0,-1,0),[(0,.33*r),(.01,.34*r),(.027,.22*r),(.035,.01*r)],
        20,'hall_boss')
    for j in range(8):
        a=(j+.5)*tau/8
        turn(piece,(.91*r*cos(a),-.024,.91*r*sin(a)),(0,-1,0),
             [(0,.009),(.006,.006)],6,'hall_brass')
    place(g,piece,x,y,z,yaw)


def plait(g,x,y,z,width,length,vertical=False):
    """Carved ribbons alternate over and under at each crossover."""
    for strand in (0,1):
        pts=[]
        for i in range(33):
            t=i/32
            off=width*sin(t*4*tau+strand*pi)
            xx,zz=(x+off,z+length*t) if vertical else (x+length*t,z+off)
            pts.append((xx,y-.006*sin(4*tau*t+strand*pi+.7),zz))
        tube(g,pts,.0075,'hall_ribbon',5)


def mead_hall(g):
    length=2.68
    for row in range(2):
        for side in (-1,1):
            for k in range(16):
                a=(k+.5)/16
                x=length*(a-.5)
                clipped(g,x,side*.78,row*.085,.161,.18,.088,
                            ('ashlar','mossstone','stone')[(k+row)%3],.013)
            for j in range(9):
                clipped(g,side*1.24,(j-4)*.17,row*.085,.18,.168,.088,
                            ('ashlar','stone','iron_ash')[j%3],.012)
    # Enclosed board wall backs the carved posts; the porch has its own opening.
    g.box(0,0,.165,2.49,1.32,.698,'hall_tar')
    for side in (-1,1):
        for j in range(55):
            x=-1.22+j*.045
            if side<0 and abs(x)<.26: continue
            g.box(x,side*.664,.173,.043,.035,.645,
                  ('oak','hall_carve','hall_sap','wood')[(j//3+j)%4])
        g.box(0,side*.70,.18,2.58,.08,.065,'hall_carve')
        g.box(0,side*.731,.742,2.63,.09,.091,'hall_carve')
        for i in range(9):
            x=(i-4)*.306
            g.bevel_box(x,side*.735,.165,.09,.085,.595,'hall_carve',.011)
            for xx in (-1,1):
                g.stick((x,side*.744,.58),(x+xx*.128,side*.744,.758),.040,'hall_sap')
            if side>0 or abs(x)>.4:
                shield(g,x,side*.797,.472,.108,0 if side<0 else pi)
    def roof_point(side,u,t,layer=0):
        end=abs(2*u-1)
        half=.871+.072*sin(pi*t)+layer
        ridge_weight=max(0,1-t)
        z=.844+1.124*ridge_weight**1.16+.225*end**4*ridge_weight**1.7+.033*t
        return ((2*u-1)*1.36,side*half*t,z+layer*.36)
    # Fit each end wall to the curved eaves at the actual gable station.
    for sign in (-1,1):
        frame=Joinery()
        station=(1+1.255/1.36)/2
        edge=[roof_point(1,station,i/20) for i in range(20)]
        top=[(b,c-.009) for _,b,c in edge]
        frame.front([(-top[-1][0],.16),(top[-1][0],.16)]+top[::-1]+
                    [(-b,c) for b,c in top[1:]],-.012,.049,'hall_sap')
        for k in range(25):
            u=(k-12)*.059
            h=.65+1.17*(1-abs(u)/.774)**1.18
            frame.box(u,-.041,.174,.056,.055,h,'hall_carve' if k%4 else 'oak')
        for u in (-.48,0,.48):
            frame.bevel_box(u,-.08,.176,.073,.058,.65+1.08*(1-abs(u)/.773),
                            'hall_sap',.007)
        frame.box(0,-.08,.812,1.57,.065,.085,'hall_ribbon')
        place(g,frame,sign*1.242,0,0,sign*pi/2)
    colors=('hall_honey','hall_pine','hall_pine','hall_weather','hall_sap')
    for side in (-1,1):
        normal=lambda u,t:(0,side*.86,.56)
        # Three oversailing shingle aprons. Each curved drip edge cuts its own shadow.
        for course,(t0,t1) in enumerate(((0,.36),(.345,.675),(.659,1))):
            def at(u,v):
                t=t0+(t1-t0)*v
                return roof_point(side,u,t,.052*v**2)
            # Curve the sheathing in BOTH directions. A single plank-wide chord
            # between ridge and eave bridges the sag and cuts through the shakes.
            for row in range(5):
                for k in range(12):
                    a,b=k/12,(k+1)/12
                    t,s=row/5,(row+1)/5
                    q=[(x,y,z-.031) for x,y,z in (at(a,t),at(b,t),at(b,s),at(a,s))]
                    add(g,q,[(0,1,2,3) if side>0 else (3,2,1,0)],'hall_sap')
            shingle_field(g,at,normal,5,22,colors,.018)
            for k in range(20):
                a,b=at(k/20,1),at((k+1)/20,1)
                g.stick(a,b,.040,'hall_tar',n=6)
        for end in (0,1):
            pts=[roof_point(side,end,k/14,.013) for k in range(15)]
            tube(g,pts,.039,'hall_carve',8)
            tube(g,[(a,b,c+.021) for a,b,c in pts],.008,'hall_ribbon',6)
    ridge=[roof_point(1,k/40,0) for k in range(41)]
    tube(g,ridge,.055,'hall_carve',10)
    for sign in (-1,1):
        dragon(g,sign*1.30,0,2.2,sign,1.15)
    # The guest door is recessed between two carved posts, below a crossed beast gable.
    g.front([(-.32,.13),(.32,.13),(.32,.71),(.21,.812),(0,.846),(-.21,.812),(-.32,.71)],
            -.718,.064,'hall_tar')
    for side in (-1,1):
        clipped(g,side*.37,-1.059,0,.152,.161,.146,'ashlar',.014)
        g.bevel_box(side*.37,-1.06,.115,.119,.137,.79,'hall_carve',.013)
        plait(g,side*.37,-1.132,.219,.028,.56,True)
        for j in range(4):
            g.bevel_box(side*(.19+.022*j),-.751-.042*j,.16,.033,.05,.53,
                        'hall_sap' if j%3 else 'wood',.005)
        g.stick((side*.345,-1.06,.78),(side*.223,-1.06,.889),.052,'hall_sap')
    g.bevel_box(0,-1.064,.855,.85,.159,.108,'hall_carve',.01)
    plait(g,-.36,-1.148,.907,.025,.72)
    for side in (-1,1):
        def porch(u,v):
            return (side*.519*v,-1.205+.523*u,1.366-.527*v+.08*u)
        shingle_field(g,porch,lambda u,t:(side*.74,0,.70),4,8,colors,.012)
        tube(g,[(side*.54,-1.224,.833),(0,-1.224,1.374),(-side*.133,-1.224,1.50)],
             .044,'hall_carve',8)
        dragon(g,-side*.116,-1.224,1.46,-side,.52)
    clipped(g,0,-.924,0,.81,.457,.138,'mossstone',.012)
    for j in range(4):
        g.bevel_box(0,-1.369+.074*j,0,.65+.013*(3-j),.087,.032*(j+1),'ashlar',.008)
