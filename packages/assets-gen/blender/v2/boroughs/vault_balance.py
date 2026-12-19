"""At the customs yard: a heavy balance, ingots, assay chest and sealed doors.

Fixed arm lengths, tilted beam and gravity-vertical pans. The travelling
and courtyard balances share the fittings, not the load-bearing structure.
"""
from math import sin, cos, tau
from siege_fittings import turn
from keep_stone import roundel, courses


def bullion(k,x,y,z,w=.214):
    """A cast bar with sloped sides, wider at the foot."""
    def layer(r,h):
        return [(x+u*w*r,y+v*w*r,z+h*w)
                for u,v in ((-.50,-.28),(.5,-.28),(.5,.28),(-.5,.28))]
    k.join(layer(1.,0.),layer(.757,.414),'cut')
    k.panel(layer(.757,.414),'gold')


def disc(k,x,y,z,r,n=12):
    """Outward normal is -Y. A dark rim, brass edge and broad unbroken face."""
    def ring(size,d):
        return [(x+r*size*cos(t*tau/n),y-r*d,z+r*size*sin(t*tau/n)) for t in range(n)]
    k.join(ring(.947,-.174),ring(1.,.042),'iron')
    k.join(ring(1.,.042),ring(.812,.137),'cut')
    k.panel(ring(.812,.137),'gold')
    return y-r*.141


def balance(k,x,y,z,*,angle,depth=.573,arm=.418,r=.183,wood='tar',brass='gold'):
    """A yoke with pointed ends. Three bridles meet each suspension hook."""
    start=len(k.verts)
    high=z+.143
    k.beam((0.,.272,high-.023),(0.,-.024,high+.049),.087,.084,wood)
    k.beam((0.,.009,z-.042),(0.,.012,high+.114),.068,.101,'cut')
    k.beam((-arm-.069,0.,z+.071),(arm+.069,0.,z-.071),.092,.068,wood,True)
    k.beam((-arm-.113,-.008,z+.102),(0.,-.008,high+.031),.034,.034,'cut')
    k.beam((arm+.113,-.008,z-.045),(0.,-.008,high+.031),.034,.034,'cut')
    disc(k,0.,-.056,z,.105,8)
    for s in (-1,1):
        u=arm*s
        hook=z-s*.061
        k.box((u,0.,hook),(.083,.123,.108),'cut')
        k.box((u,0.,hook+.018),(.091,.137,.031),brass)
        v=hook-depth
        bowl=roundel(u,0.,10)
        courses(k,bowl,[(v,.548*r,None),(v+r*.226,.824*r,'cut'),
                         (v+r*.461,r,brass),(v+r*.584,1.032*r,brass),
                         (v+r*.596,.88*r,'linen'),(v+r*.245,.713*r,'sill')],
                bottom=True,top=True)
        for j in range(3):
            a=j*tau/3+.492
            k.beam((u,0.,hook-.036),(u+r*.947*cos(a),r*.947*sin(a),v+r*.501),
                   .014,.016,'cut')
        if s<0:
            bullion(k,u,0.,v+r*.267,r*1.294)
        else:
            k.drum((u,0.,v+r*.237),.579*r,.343*r,.691*r,8,'iron')
            k.drum((u,0.,v+r*.926),.429*r,.482*r,.249*r,8,'sill')
    turn(k,start,x,y,angle)


def weigh(k,x,y,z=.037,*,angle=-.544,h=1.473,stone='stone',wood='tar',arm=.418):
    """Footing behind the pivot; the loaded dishes swing in front of the upright."""
    start=len(k.verts)
    for a,b,c,d,m in [(.0,.127,.498,.488,stone),(.114,.138,.334,.361,stone),
                      (.245,.064,.397,.391,'cut'),(.307,h-.134,.144,.148,wood)]:
        k.box((0.,.241,z+a+b*.5),(c,d,b),m)
    for s in (-1,1):
        k.beam((s*.193,.243,z+.108),(0.,.244,z+.737),.071,.091,'oak')
        k.beam((s*.168,.241,z+.27),(0.,.241,z+.956),.054,.062,'cut')
    k.beam((0.,.252,z+h-.297),(0.,.036,z+h+.113),.072,.081,'oak')
    k.box((0.,.246,z+h+.145),(.182,.239,.105),'cut')
    k.drum((0.,.241,z+h+.184),.111,.016,.158,6,'gold')
    turn(k,start,x,y,angle)
    balance(k,x,y,z+h,angle=angle,arm=arm,r=arm*.445,wood=wood)


def chest(k,x,y,z=.037,angle=.114,wood='oak',*,sealed=False):
    """Closed strongbox or an open inventory of stacked cast bars ready to count."""
    start=len(k.verts)
    k.box((0.,0.,z+.097),(.629,.507,.134),'tar')
    k.box((0.,0.,z+.249),(.589,.471,.308),wood)
    k.box((0.,0.,z+.392),(.637,.514,.073),'iron')
    for s in (-1,1):
        k.box((s*.228,0.,z+.25),(.069,.506,.369),'cut')
        k.box((s*.228,-.257,z+.197),(.044,.027,.042),'gold')
    k.box((0.,-.251,z+.341),(.129,.078,.177),'iron')
    k.box((0.,-.295,z+.367),(.078,.026,.061),'gold')
    if sealed:
        k.box((0.,0.,z+.451),(.594,.473,.121),'tar')
        for s in (-1,1):
            k.box((s*.227,0.,z+.469),(.078,.497,.121),'cut')
        k.box((0.,0.,z+.523),(.516,.059,.038),'wine')
        k.drum((0.,0.,z+.542),.077,.084,.037,8,'madder')
    else:
        k.box((0.,0.,z+.434),(.521,.429,.041),'wine')
        k.box((0.,.252,z+.607),(.621,.085,.469),'tar')
        k.box((0.,.194,z+.629),(.491,.039,.314),'oak')
        for s in (-1,1):
            for j in (-1,0,1):
                bullion(k,s*.122,j*.137,z+.455,.227)
        for j in (-1,1):
            bullion(k,0.,j*.073,z+.549,.219)
    turn(k,start,x,y,angle)


def seal(k,x,y,z,w,h,*,wood='tar',plate='iron',edge='cut',round_key=True):
    """Twelve pegs, split bands, a raised lock and the keeper's keyhole."""
    k.box((x,y,z+h*.504),(w+.042,.129,h+.063),'shade')
    for s in (-1,1):
        for i in range(4):
            a=x+s*w*(.066+i*.121)
            k.box((a,y-.076,z+.496*h),(.116*w,.057,.982*h),wood)
        k.box((x+s*.516*w,y-.067,z+.51*h),(.095,.219,h*1.062),plate)
        for u in (.069,.411):
            k.box((x+s*w*u,y-.113,z+h*.496),(.051,.064,h*.979),plate)
        for t in (.151,.523,.867):
            k.box((x+s*.252*w,y-.149,z+h*t),(.483*w,.058,.078*h),plate)
            for u in (.109,.383):
                k.box((x+s*u*w,y-.187,z+h*t),(.044,.029,.043),edge)
    k.box((x,y-.077,z+1.015*h),(w+.191,.187,.103),edge)
    k.box((x,y-.124,z+.029),(w+.232,.312,.076),'quarry')
    center=z+h*.515
    r=w*.237
    front=disc(k,x,y-.207,center,r,16)
    if round_key:
        k.panel([(x+r*.299*cos(i*tau/8),front-.006,center+r*(.173+.299*sin(i*tau/8)))
                 for i in range(8)],'shade')
        k.panel([(x+r*u,front-.006,center+r*v)
                 for u,v in [(-.219,-.547),(.219,-.547),(.097,-.049),(-.097,-.049)]],'shade')
    else:
        k.box((x,front-.007,center),(.629*r,.02,.629*r),plate)
