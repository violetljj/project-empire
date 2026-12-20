"""Mead hall, 3×3. Recessed hearth door and two pent galleries under the
long nave, with the drinking benches facing the outdoor cookfire."""
from math import cos, pi, sin, tau

from northern_oaths import hearth, shield, slab
from northern_oaths_keel import AXIS, hull, roof
from picket_joinery import pin, timber


def posts(k, side):
    """Raking feet, timber shoes and paired knee braces below the wall plate."""
    for i,x in enumerate((-1.116,-.542,.392,1.116)):
        bay=x/1.354
        foot=AXIS+side*.976
        _,top,z=hull(bay,side,-.046)
        slab(k,(x,foot,.023),.242,.245,.162,'sill',chip=.195)
        timber(k,(x,foot,.151),(x,top,z),.126,.142,'oak',.021)
        k.beam((x,foot,.166),(x,foot,.242),.146,.167,'tar',bevel=True)
        k.beam((x,top,z-.149),(x,top,z+.044),.156,.19,'cut',bevel=True)
        pin(k,(x,top+side*.09,z-.095),side,.029,.022,'iron')
        # Load travels from the projecting eave back to the wall posts,
        # and from each unsupported opening to its neighbouring pier.
        k.beam((x,AXIS+side*.967,z-.382),(x,AXIS+side*.611,z-.067),
               .093,.118,'tar',bevel=True)
        for direction in (-1,1):
            if 0<=i+direction<4:
                target=x+direction*.237
                k.beam((x,AXIS+side*.944,z-.311),hull(target/1.354,side,-.022),
                       .078,.099,'oak',bevel=True)
        if side<0:
            k.beam((x,AXIS-.954,z-.016),(x,AXIS+.947,z-.016),.092,.122,'tar',bevel=True)


def nave(k):
    slab(k,(0,.274,.022),2.354,1.628,.163,'sill',chip=.074)
    k.box((0,.249,.205),(2.218,1.542,.055),'tar')
    for j in range(3):
        k.beam((-1.166,-.493-.094*j,.174),(1.166,-.493-.094*j,.174),
               .094,.093,'oak' if j!=1 else 'tar',bevel=True)
    for i in range(3):
        slab(k,(-.059,-.779-i*.115,.027),.846+.077*i,.163,.18-i*.054,
             'quarry' if i==0 else 'sill',angle=.011*(i-1),chip=.16)
    # Adzed pine, left dark below the eaves. The door actually recesses to
    # a second wall; a pair of swung leaves frame the opening.
    for j in range(6):
        h=.28+.147*j
        for x in (-1.08,1.08):
            k.beam((x,-.379-.009*(j%2),h),(x,1.061+.012*sin(3.78*j+1.),h),.127,.158,'oak' if j in (1,3,4) else 'tar',bevel=True)
        k.beam((-1.108,1.005,h),(1.108,1.005,h),.108,.16,'oak' if j%4 else 'tar',bevel=True)
        for a,b in ((-1.116,-.51),(.366,1.116)):
            k.beam((a,-.354,h),(b,-.354,h),.087,.164,'oak' if j!=2 else 'tar',bevel=True)
    k.box((-.069,.123,.614),(.968,.081,.889),'shade')
    for s in (-1,1):
        u=-.072+s*.397
        timber(k,(u,-.386,.173),(u,-.386,1.041),.107,.122,'cut')
        k.box((u+s*.061,-.112,.613),(.076,.488,.792),'tar')
        a,b=(u,-.349),(u-s*.093,.002)
        for j in range(4):
            z=.306+.179*j
            k.beam((*a,z),(*b,z),.058,.184,'oak' if j%2 else 'tar',bevel=True)
        for h in (.354,.766):
            k.beam((a[0]-.024*s,a[1],h),(b[0]-.027*s,b[1],h),.047,.048,'iron')
    timber(k,(-.575,-.414,1.008),(.422,-.414,1.008),.115,.113,'cut')
    for i in range(6):
        x=-.217+i*.067
        k.box((x,.076,.56),(.054,.025,.442),'spice' if i%3 else 'honey')
    for s in (-1,1):
        posts(k,s)
        # The gable ends have a second, inward load path for the kingpost.
        k.beam((1.144*s,AXIS,.156),(1.144*s,AXIS,1.185),.134,.137,'tar',bevel=True)
        for t in (-1,1):
            k.beam((1.153*s,AXIS+t*.679,.21),(1.153*s,AXIS+t*.123,1.08),
                   .078,.114,'oak',bevel=True)
    shield(k,(.733,-.406,.584),.222)
    shield(k,(-.743,-.41,.564),.188,paint='oxblood')
    shield(k,(-.783,1.069,.694),.231,pi)
    shield(k,(-1.212,AXIS,.898),.272,-pi*.5)


def oath_cloth(k):
    """The east gable carries the colours under the truss, never above
    the ridge. Continuous split hem and a cream, angular oath knot."""
    for t in (-1,1):
        u=AXIS+t*.296
        k.beam((1.178,u,1.433),(1.316,u,1.433),.074,.073,'tar')
    k.beam((1.297,AXIS-.373,1.435),(1.297,AXIS+.373,1.435),.06,.067,'cut')

    def cloth(u,v,d=0.):
        fold=.016*sin(7.*u+.54*v)+.007*cos(13.*u+v)
        return (1.297+.077*v*v+fold+d,
                AXIS+.253*u+.044*v*v,
                1.436-.674*v-.026*(1.-u*u)-.119*abs(u)*v**4)
    # Cut the knot directly into the mesh: no decal above the cloth,
    # including where the two branches fold around the same crease.
    def course(u):
        gap=.221-.184*min(1.,abs(u)/.75)
        return (0.,.411-gap,.469-gap,.411+gap,.469+gap,.843,.891,1.)
    for i in range(8):
        a,b=(i-4)/4.,(i-3)/4.
        u,v=course(a),course(b)
        for j in range(7):
            seam=j==5 or (0<i<7 and j in (1,3))
            k.sheet([cloth(a,u[j]),cloth(b,v[j]),cloth(b,v[j+1]),cloth(a,u[j+1])],
                    'linen' if seam else 'team')


def cask(k,x,y,r):
    def ring(h,a):
        return [(x+r*a*cos(i*tau/9),y+r*a*sin(i*tau/9),.035+h*r) for i in range(9)]
    prev=ring(0.,.862)
    for h,a,m in ((.244,.914,'oak'),(.391,.967,'iron'),(1.16,1.,'tar'),
                  (1.94,.957,'oak'),(2.089,.941,'iron'),(2.39,.849,'oak'),
                  (2.309,.736,'tar')):
        pts=ring(h,a)
        k.join(prev,pts,m)
        prev=pts
    k.panel(prev,'cut')


def supper(k):
    # Two trestles, a cleft plank table and benches. Keep the path open
    # from the steps straight past the embers to the edge of the plot.
    for x in (-1.184,-.617):
        for s in (-1,1):
            u=x+.024*s  # half-lapped, not two flush rails in one plane
            k.beam((u,-1.068+s*.135,.033),(u,-1.068-s*.088,.339),.063,.053,'tar',bevel=True)
            k.beam((x,-1.068+s*.252,.033),(x,-1.068+s*.252,.202),.086,.095,'oak')
    for s in (-1,1):
        timber(k,(-1.356,-1.068+s*.068,.341),(-.457,-1.068+s*.068,.341),.139,.058,'oak')
        timber(k,(-1.313,-1.068+s*.252,.211),(-.431,-1.068+s*.252,.211),.113,.057,'cut')
    k.pot(-1.204,-1.036,.368,.072,.17,'potsherd')
    for x,y in ((-.986,-1.14),(-.697,-1.018)):
        k.drum((x,y,.366),.032,.042,.098,7,'cut')
        k.drum((x,y,.46),.032,.033,.006,7,'tar')
    k.drum((-.861,-1.054,.367),.076,.099,.029,8,'tar')
    for s in (-1,1):
        k.dome((-.866+.021*s,-1.058+.016*s,.389),.046,.032,7,'honey',rings=2)
    cask(k,1.234,-.953,.128)
    cask(k,1.14,-1.225,.109)


def kettle(k):
    x,y=.673,-1.092
    for i in range(8):
        a=i*tau/8
        slab(k,(x+.251*cos(a),y+.251*sin(a),.026),
             .192,.123,.083+.024*cos(4.517*i),'sill' if i%3 else 'quarry',a+pi/2,chip=.273)
    hearth(k,(x,y,.041),.229)
    # The legs meet above a hanging cauldron. The flame is deliberately
    # visible below and beside the bowl instead of filling its mouth.
    for i in range(3):
        a=.54+tau*i/3.
        k.beam((x+.329*cos(a),y+.329*sin(a),.031),
               (x-.027*cos(a),y-.027*sin(a),.796),.037,.044,'tar',bevel=True)
    k.drum((x,y,.696),.051,.046,.048,7,'iron')
    k.beam((x,y,.682),(x,y,.544),.027,.027,'iron')
    for t in (-1,1):
        k.beam((x,y,.556),(x+t*.133,y,.389),.017,.021,'iron')
    k.drum((x,y,.258),.074,.147,.089,9,'iron')
    k.drum((x,y,.347),.147,.13,.067,9,'iron')
    k.drum((x,y,.413),.125,.116,.007,9,'soot')


def hall(k):
    nave(k)
    roof(k)
    oath_cloth(k)
    supper(k)
    kettle(k)
