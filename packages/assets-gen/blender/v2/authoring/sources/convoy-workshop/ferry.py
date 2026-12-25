"""Landing craft: keep the forward run open and articulate the entire gangway on its pin."""
from math import pi, sin, cos
import numpy as np
from joinery import X,Y,Z,cloth_arc
from caravans import cask, drape, plate

# beam / stern lift / ramp width / rise / reach / stern bay: authored in bind coordinates.
LINES={
    'west_europe':     (.387,.101,.457,.385,.224,-.553),
    'byzantine_med':   (.377,.163,.508,.342,.157,-.533),
    'east_asia':       (.409,.132,.523,.349,.157,-.536),
    'desert_oasis':    (.395,.165,.511,.353,.157,-.561),
    'ironforge_guild': (.411,.147,.505,.355,.157,-.568),
    'meso_sun':        (.434,.131,.524,.352,.158,-.552),
    'nordic_viking':   (.382,.234,.486,.333,.151,-.526),
    'steppe_nomad':    (.398,.055,.542,.211,.301,-.524),
}


def ferry_shell(m,deck,front,aft,w,lift,ramp):
    """Five separately lapped strakes a side, a keel flat and laid decking."""
    row=np.linspace(aft,front,21)
    def beam(z):
        t=(z-aft)/(front-aft)
        scroll=.38 if m.culture=='nordic_viking' else .22
        return w*(1.-scroll*(1-t)**4)-(w-ramp*.5-.059)*t**4

    floor=-.09
    for side in (-1,1):
        def point(z,t):
            f=(z-aft)/(front-aft)
            rise=lift*(1-f)**4
            sheer=deck+.063+.021*f**3+rise
            return np.array([side*beam(z)*(.46+.56*(1-(1-t)**2)),
                             floor+.042*abs(2*f-1)**4+(sheer-floor)*t,z])
        for plank in range(5):
            mat=['cedar','keel','keel','enamel','cedar'][plank]
            rows=[]
            for z in row:
                p=point(z,plank/5)
                q=point(z,(plank+1)/5)
                rows.append([p,p+.008*side*X+.007*Y,q+.002*side*X,q])
            m.grid(rows,mat,flip=side<0)
        line=[point(z,1) for z in row]
        m.tube(line,.019,'honey',8)
        m.tube([point(z,.739)+side*X*.009 for z in row],.008,'bronze',6)
        m.grid([[point(z,1),point(z,1)-side*X*.017,point(z,1)-side*X*.017-Y*.17]
                for z in row],'oak',flip=side<0)
        for z in np.linspace(aft+.047,front-.047,10):
            p=point(z,1.)
            mat='iron' if m.culture=='ironforge_guild' else 'cedar'
            for t in [.42,.61,.80]:
                m.spar(point(z,t)+side*.008*X,point(z,t+.19)+side*.008*X,.035,.023,mat,up=X)
            for t in (.54,.86):
                m.stud(point(z,t)+side*X*.021,side*X,.009,'bronze',6)
        if m.culture=='nordic_viking':
            for j in range(5):
                p=point(-.363+.188*j,.91)+side*.032*X
                plate(m,p,side*X,.084)
                m.tube([p,p-side*.066*X],.029,'iron')
            m.tube([point(aft,1.),point(aft,1.)-.055*Z+.11*Y,
                    point(aft,1.)-.109*Z+.127*Y,point(aft,1.)-.147*Z+.079*Y],
                   [.04,.031,.032,.018],'enamel')
        else:
            for z in [-.347,.031,.422]:
                mid=point(z,.81)+side*X*.014
                plate(m,mid,side*X,.048)
        for z in [-.335,.064,.433]:
            p=point(z,1.)-side*X*.021
            m.tube([p-.068*Y,p+.042*Y,p+.049*Y], [.021,.017,.021],'iron')
        for za,zb in ((-.335,.064),(.064,.433)):
            p=point(za,1.)-side*X*.021+.029*Y
            q=point(zb,1.)-side*X*.021+.029*Y
            m.tube(cloth_arc(p,(p+q)/2-Y*.052,q),.008,'cord',6)
    for z,stern in [(aft,True),(front,False)]:
        face=-Z if stern else Z
        start=point(z,0)[1]
        end=point(z,1)[1] if stern else deck-.012
        def transom(f):
            y=start+(end-start)*f
            x=abs(point(z,(y-start)/(point(z,1)[1]-start))[0])
            return [np.array([s*x,y,z]) for s in (-1,1)]
        steps=7 if stern else 4
        for j in range(steps):
            top=transom((j+1)/steps)
            bottom=transom(j/steps)
            m.grid([bottom,bottom+.005*Y+.006*face,top+.006*face,top],
                   'keel' if j%3 else 'oak',flip=stern)
        m.spar(*transom(1.),.038,.025,'iron',up=Y)
        # Strakes and the transom are lapped in opposite directions. A steam-
        # bent chine covers their exposed end grain right down to the keel.
        for side in (-1,1):
            chine=[transom(t)[int(side>0)] for t in np.linspace(0.,1.,13)]
            m.tube(chine,.021,'cedar',8)
            m.tube(chine[7:],.022,'enamel',8)
            for k in (5,9):
                m.stud(chine[k]+face*.019,face,.009)
        for s in (-1,1):
            x=beam(z)*.42*s
            q=np.array([x,end-.033,z])+face*.012
            m.spar(q,np.array([x,start+.012,z])+face*.012,.035,.024,'cedar',up=Z)
            m.stud(q+face*.013,face,.012)
            if stern:
                plate(m,q+face*.013-Y*.07,face,.055)
    m.grid([[(-beam(z)*.46,point(z,0)[1],z),(beam(z)*.46,point(z,0)[1],z)] for z in row],'cedar')
    # Slightly floated, bevel-edged deck planks follow the changing beam.
    for i in range(13):
        def board(z):
            x=beam(z)*(.992 if z>aft+.17 else .974)
            a=x*(2*i/13-1)
            b=x*(2*(i+1)/13-1)
            return [(a,deck-.004,z),(a+.002,deck,z),(b-.002,deck,z),(b,deck-.004,z)]
        m.grid([board(z) for z in row],'keel' if i%3==0 else 'honey',flip=True)
    # The raised after rail conceals the water-facing reverse of the transom.
    m.block((0,deck+lift*.45,aft+.024),(beam(aft)*1.95,lift+.075,.046),'oak')
    for z in [-.055,.248,.495]:
        width=beam(z)-.034
        for side in (-1,1):
            m.block((side*width*.83,deck+.039,z),(.025,.087,.062),'cedar')
        m.spar((-width,deck+.087,z),(width,deck+.087,z),.081,.024,'honey',up=Y)
        for side in (-1,1):
            m.stud((side*width*.83,deck+.10,z),Y,.009,'iron')


def float_deck(m,deck,front,aft,w):
    """Bound leather buoyancy cells and separate sweeps instead of a deep western hull."""
    for side in (-1,1):
        for start,end in [(aft,-.026),(-.022,front+.02)]:
            center=(side*.241,.037,start)
            length=end-start
            m.turn(center,Z,[(.0,.06),(.038,.119),(.092,.138),(length-.092,.138),
                             (length-.036,.12),(length,.061)],'leather',22)
            for t in [.18,.5,.82]:
                m.ring(np.array(center)+Z*length*t,Z,.144,.028,.011,'cord',22)
        m.bone='OarL1' if side==-1 else 'OarR1'
        p=m.pivot[m.bone]
        d=X*side*.14-.228*Y-.363*Z
        m.tube([p-.34*d,p+d],.015,'honey')
        m.spar(p+d*.65,p+d,.076,.017,'oak')
        m.bone='Hull'
        m.block(p,(.048,.078,.08),'iron')
    for z in np.linspace(aft+.052,front-.052,7):
        m.spar((-w-.031,.166,z),(w+.031,.166,z),.065,.038,'cedar',up=Y)
    for x in np.linspace(-w+.031,w-.031,12):
        m.spar((x,deck-.021,aft),(x,deck-.021,front),.063,.042,'honey')
    for side in (-1,1):
        m.spar((side*w,deck+.027,aft),(side*w,deck+.027,front),.037,.065,'oak')
        for z in np.linspace(aft+.019,front-.019,6):
            m.block((side*w,deck+.062,z),(.052,.155,.04),'cedar')
            m.ring((side*w,deck+.124,z),Y,.037,.015,.009,'cord',12)
        m.tube([(side*w,deck+.106,aft),(side*w,deck+.106,front)],.013,'cord')
    for z in (0,.308):
        m.block((0,deck+.045,z),(.615,.112,.092),'enamel')


def landing(m,p,width,rise,reach):
    """Capped planks, cross cleats, hinge collars and rivets share the ramp joint."""
    dr=Y*rise+Z*reach
    top=Y*reach-Z*rise
    top=top/np.linalg.norm(top)
    for s in (-1,1):
        m.block(p+X*s*(width*.5+.027),(.056,.122,.096),'iron')
        m.stud(p+X*s*(width*.5+.058),X*s,.023)
    m.bone='Ramp'
    m.tube([p-X*(width*.5+.012),p+X*(width*.5+.012)],.025,'bronze',12)
    for i in range(9):
        q=p+X*(i-4)*width/9
        m.spar(q,q+dr,width/9-.002,.033,'honey' if i%3==1 else 'oak',up=top)
    for s in (-1,1):
        edge=p+X*s*(width*.5-.024)-top*.019
        m.spar(edge,edge+dr,.043,.015,'iron',up=top)
        for t in (.13,.37,.63,.87):
            m.stud(edge+t*dr-top*.008,-top,.011)
    for i in range(5):
        q=p+dr*(.104+.206*i)+.021*top
        m.spar(q-X*width*.472,q+X*width*.472,.022,.016,'cedar',up=top)
        for x in (-.39,.39):
            m.stud(q+X*x*width+.008*top,top,.008,'bronze',6)
    m.bone='Hull'


def ensign(m,deck):
    p=m.pivot['Flag']
    m.tube([(p[0],deck,p[2]),p],.013,'oak',10)
    m.bone='Flag'
    # Place the pivot at the base of the flexible pennon staff. The trailing
    # edge clears the ridge even in the low northern and sun-kingdom rigs.
    q=p+Y*max(.065,deck+.683-p[1])
    m.tube([p-Y*.011,q+.021*Y],.012,'oak',10)
    m.stud(q+.021*Y,Y,.021)
    p=q
    length=.191
    rows=[]
    for t in np.linspace(0,1,14):
        x=.028*sin(t*pi*2)
        rows.append([p+np.array([x*(1-.3*u)+.057*t,-.154*u-.011*t*t,
                                 -length*t+.038*t**3*(1-abs(u*2-1))]) for u in np.linspace(0,1,7)])
    m.grid(rows,'team',full=True)
    m.grid(np.array(rows)+X*.001,'team',flip=True,full=True)
    m.tube(np.array(rows)[:,0],.005,'bronze',5)
    m.bone='Hull'


def canopy(m,deck,center,w):
    style=m.culture
    aft=center-.191
    front=center+.191
    width=min(w-.108,.297)
    level=deck+(.231 if style in ('nordic_viking','meso_sun','steppe_nomad') else .294)
    wood='enamel' if style in ('east_asia','meso_sun','ironforge_guild') else 'cedar'
    for s in (-1,1):
        for z in [aft+.028,front-.028]:
            base=np.array([s*(width-.028),deck,z])
            m.spar(base,base+Y*(level-deck+.025),.035,.035,wood)
            m.turn(base,Y,[(.0,.029),(.048,.028),(.066,.019)],'bronze',8)
            m.spar(base+Y*(level-deck-.121),base+Y*(level-deck)-X*s*.104,.024,.024,'honey')
        m.spar((s*(width-.028),level,aft),(s*(width-.028),level,front),.048,.033,wood)
    for z in [aft+.028,front-.028]:
        m.block((0,level,z),(2*width,.043,.052),wood)
    if style in ('west_europe','steppe_nomad','desert_oasis','byzantine_med'):
        drape(m,aft-.019,front+.019,level,width+.025,
              .132 if style=='byzantine_med' else .097,
              'canvas' if style in ('west_europe','steppe_nomad') else 'brocade')
        for s in (-1,1):
            x=s*(width+.021)
            curtain=[[(x,level,z),(x,level-.088-.021*cos(i*pi/3),z)] for i,z in
                     enumerate(np.linspace(aft,front,13))]
            m.grid(curtain,'team',flip=s>0)
            m.grid(np.array(curtain)-X*s*.009,'brocade',flip=s<0)
        if style=='byzantine_med':
            for z in [aft,front]:
                m.tube([(width*cos(a),level+.136*sin(a),z) for a in np.linspace(0,pi,19)],.013,'bronze')
        if style=='desert_oasis':
            for x in [-width,width]:
                m.turn((x,level,front),Y,[(0,.023),(.041,.018),(.063,.031),(.116,.003)],'bronze',10)
                for z in np.linspace(aft+.019,front-.019,6):
                    m.spar((x,level-.158,z),(x,level-.085,z+.041),.01,.012,'cedar')
                    m.spar((x,level-.158,z+.041),(x,level-.085,z),.01,.012,'cedar')
    elif style=='east_asia':
        for s in (-1,1):
            def curved(u,z):
                return (u*s*(width+.065),level+.156*(1-u)**2+.036*u**4+.023*((z-center)/.207)**4,z)
            for i in range(12):
                z=aft-.027+.04*i
                m.tube([np.array(curved(u,z))+.007*Y for u in np.linspace(0.,1.,10)],.015,'enamel',8)
                m.stud(np.array(curved(1.,z))+.007*Y,s*X,.013)
            tiles=[[curved(u,z) for u in np.linspace(0.,1.,12)] for z in np.linspace(aft-.033,front+.033,11)]
            m.grid(tiles,'iron',flip=s>0)
            m.grid(np.array(tiles)-Y*.007,'cedar',flip=s<0)
            m.turn((s*width,level-.142,front+.014),Y,[(0,.016),(.024,.031),(.077,.03),(.109,.017)],'team',10)
            m.tube([(s*width,level-.042,front+.014),(s*width,level+.04,front+.014)],.008,'bronze')
        m.tube([(0,level+.181,z) for z in (aft-.062,front+.062)],.026,'honey')
    else:
        for s in (-1,1):
            material='iron' if style=='ironforge_guild' else 'canvas' if style=='meso_sun' else 'oak'
            for i in range(13):
                z=aft-.017+i*.035
                m.spar((0,level+.116,z),(s*(width+.044),level,z),.034,.026,
                       'team' if i in (3,4,8,9) else material,up=Y)
            if style=='meso_sun':
                for i in range(13):
                    z=aft+i*.031
                    m.tube([(s*width,level,z),(s*(width+.018),level-.073-.011*(i%3),z)],.01,'cord',6)
            elif style=='ironforge_guild':
                m.block((s*width,level-.062,center),(.024,.125,.391),'iron')
                for z in np.linspace(aft+.028,front-.028,5):
                    m.stud((s*(width+.015),level-.04,z),s*X,.009)
        m.block((0,level+.112,center),(.034,.043,.482),'bronze')


def make(m):
    w,lift,width,rise,reach,center=LINES[m.culture]
    p=m.pivot['Ramp']
    deck,front=p[1],p[2]
    if 'Helm' in m.pivot:
        pivot=m.pivot['Helm']
        aft=min(pivot[2]+.018,center-.204)
        ferry_shell(m,deck,front,aft,w,lift,width)
        m.bone='Helm'
        m.tube([pivot-.38*Y,pivot+.063*Y,pivot+.106*Y+.216*Z],.02,'oak')
        m.spar(pivot-.091*Y-.04*Z,pivot-.349*Y-.091*Z,.106,.02,'enamel',up=X)
        m.bone='Hull'
    else:
        float_deck(m,deck,front,-.829,w)
    canopy(m,deck,center,w)
    landing(m,p,width,rise,reach)
    ensign(m,deck)
    # Sealed casks and one belayed line in the aft bay. No sail over the troop lane.
    for s in (-1,1):
        cask(m,np.array([s*.156,deck,center+.064]),.072,.153)
        p=np.array([s*(w-.098),deck,-.224])
        cord=[p+np.array([.042*cos(t),.01+.005*t,.042*sin(t)]) for t in np.linspace(0,5*pi,32)]
        m.tube(cord,.009,'cord',7)
