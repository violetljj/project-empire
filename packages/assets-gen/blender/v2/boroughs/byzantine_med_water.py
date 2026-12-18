"""Vaulted drum over the crossing and the stepped, water-fed side apses."""
from math import sin,cos,pi,tau


def _reveal(k,x,y,z,angle,w,h,edge):
    # Local +U is the several openings' chord, local +V looks out to the
    # street. Stone hoods stand out in front of a dark, recessed lunette.
    ux,uy = -sin(angle),cos(angle)
    def p(u,v,depth=0):
        return x+ux*w*u+uy*depth,y+uy*w*u-ux*depth,z+v*h
    def arch(i,extra):
        t = pi*i/5
        return p((.74+extra)*cos(t),.64+(.235+extra*.445)*sin(t),extra*.052)
    inner = [arch(i,0) for i in range(6)]
    k.panel([p(-.74,0),p(.74,0),*inner],'shade')
    if edge:
        for i in range(5):
            k.panel([inner[i],arch(i,.26),arch(i+1,.26),inner[i+1]],edge)
        for s in (-1,1):
            k.panel([p(.74*s,0),p(s,0,.014),p(s,.64,.014),p(.74*s,.64)][::s],edge)


def high_drum(k,x,y,z,r,h):
    # Alternating single and paired lights above an octagonal shoulder.
    n = 10
    k.drum((x,y,z-.009),r,r,h,n,'brick')
    k.drum((x,y,z-.027),r*1.072,r*1.02,.103*h,n,'chalk')
    k.drum((x,y,z+.882*h),r*1.018,r*1.062,.115*h,n,'lime')
    for i in range(n):
        a = tau*(i+.5)/n
        ux,uy = cos(a),sin(a)
        reach = r*cos(pi/n)+.008
        for offset in ([-.126,.126] if i%2 else [0]):
            _reveal(k,x+reach*ux-r*offset*uy,y+reach*uy+r*offset*ux,
                    z+h*.137,a,r*(.111 if i%2 else .158),h*.735,'snow')
        v = tau*i/n
        k.drum((x+r*cos(v),y+r*sin(v),z+.047*h),.034,.039,h*.87,5,'plaster')


def shoulder(k,h,rank):
    if rank:
        k.drum((0,.694,1.519),1.117,1.088,h-1.552,8,'snow')
        k.drum((0,.694,h-.083),1.109,1.094,.087,8,'brick')
        k.drum((0,.694,h-.016),1.119,1.097,.053,8,'chalk')
        for i in range(8):
            a = tau*(i+.5)/8
            _reveal(k,1.043*cos(a),.694+1.043*sin(a),1.63,a,.136,h-1.741,'lime')


def apse(k,x,top,rank):
    if x<0:
        for y in [.407,.919,1.431]:
            _reveal(k,-1.854,y,.348,pi,.222,top-.589,'lime')
        for y in [.171,.67,1.176,1.677]:
            k.box((-1.859,y,(top-.064)*.5),(.115,.103,top-.163),'chalk')
            k.box((-1.871,y,top-.235),(.153,.153,.097),'plaster')
    if not rank:
        return
    height = .306 if rank==1 else .567
    k.drum((x,.791,top-.022),.514,.494,height,8,'snow')
    k.drum((x,.791,top+height-.056),.499,.523,.089,8,'gold')
    for i in range(8):
        a = tau*(i+.5)/8
        _reveal(k,x+.476*cos(a),.791+.476*sin(a),top+.047,
                a,.112,height-.114,None)
    k.dome((x,.791,top+height+.022),.526,.496,12,'copper')


def residential_lane(k,v):
    # Service windows open to the back lane. These sit on the real return
    # walls, not on the footprint perimeter, so an offset bay stays readable.
    rows = {
        'tier1': [(.782,.353,[-.485,.096]), (.601,.263,[.686])],
        '': [(.826,.813,[-.514,.064]), (.759,.32,[.635]), (.826,.378,[-.211])],
        'v2': [(.848,.497,[.046,.544]), (.686,.392,[-.492])],
        'v3': [(.789,.875,[-.539]), (.792,.349,[.062,.579])],
        'tier3': [(.815,.618,[-.515,-.027,.458])]
    }
    for y,z,xs in rows[v]:
        for x in xs:
            _reveal(k,x,y+.011,z,.5*pi,.162,.389,'oxblood')
            k.box((x,y+.034,z-.023),(.347,.102,.051),'chalk')
            k.box((x,y+.026,z+.134),(.026,.028,.303),'cut')
            k.box((x,y+.043,z+.128),(.258,.031,.031),'oak')
    x = {'tier1':.865,'':.865,'v2':.799,'v3':.865,'tier3':.846}[v]
    _reveal(k,x+.012,.132,.282,0,.171,.365,'oxblood')
    k.box((x+.046,.132,.284),(.128,.363,.048),'chalk')
    if v=='tier1':
        for y in [-.617,.618]:
            k.arch((.656,y,.773),.253,.047,.076,'clay',7,.232)
        for i in range(4):
            k.drum((-.721+i*.124,-.836,.618+.027*(i%2)),.014,.056,.179,6,'wine')
    elif not v:
        k.box((.016,-.541,.76),(.728,.052,.041),'cut')
        for i in range(4):
            k.box((-.815,-.648+.19*i,.349+i*.14),(.097,.067,.211),'cut')
        k.beam((-.813,-.702,.419),(-.813,.053,.995),.063,.053,'oak')
        k.shrub(-.846,-.065,.857,.147,'rose')
        k.shrub(-.852,-.228,.718,.145,'herb')
    elif v=='v2':
        for y in [-.183,.315,.823]:
            k.arch((.295,y,1.219),.573,.046,.052,'clay',8,.56)
        k.box((-.786,-.389,.211),(.218,.394,.079),'cut')
        for j in [-1,1]:
            k.box((-.804,-.389+j*.153,.115),(.146,.043,.135),'oak')
            k.pot(-.783,-.376+j*.093,.254,.089,.189,'clay')
    elif v=='v3':
        # Press screw under the grape arbour.
        k.drum((.541,-.434,.295),.164,.163,.062,8,'cut')
        k.drum((.541,-.434,.343),.047,.046,.414,7,'oak')
        for j in (-1,1):
            k.box((.541+.212*j,-.434,.391),(.056,.065,.451),'oak')
        k.box((.541,-.434,.615),(.508,.085,.069),'cut')
        k.beam((.478,-.628,.726),(.59,-.243,.726),.033,.031,'oak')
