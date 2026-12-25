"""The weigh hall: a shipwright's timber cradle with a sailcloth roof.

The crown is pulled up to windward by two unequal king posts. The ground
floor shares the elm market's front booths, right-hand pitch and banner rail.
"""
from math import cos, sin, pi, tau
from ford_fair import fair
from ford_granary_goods import lathe, sack, barrel
from ford_spur_wood import banner


def bow(k, a, b):
    # Laminate a curved timber between uprights. One underside, no boxes
    # hidden inside the splice; the end grain runs into the two springers.
    dx, dy = b[0]-a[0], b[1]-a[1]
    d = .057/(dx*dx+dy*dy)**.5
    for i in range(9):
        angle = pi*(1-i/8)
        def pt(s, outer):
            t = .5+(.449+.047*outer)*cos(angle)
            return (a[0]+dx*t-d*dy*s, a[1]+dy*t+d*dx*s,
                    1.12+(.724+.105*outer)*sin(angle))
        edge = [pt(-1,0),pt(1,0),pt(1,1),pt(-1,1)]
        if i:
            for j in range(4):
                k.panel([prev[j-1],prev[j],edge[j],edge[j-1]], 'cut' if j%2 else 'oak')
        prev = edge


def frame(k):
    from ford_courses import shoe
    # Leave x > 1.004 clear to the height of the live side vendor.
    xs, ys = (-1.142,.805), (-.371,1.017)
    for x in xs:
        for y in ys:
            k.box((x,y,.172),(.352,.336,.204),'sill')
            k.box((x,y,.356),(.279,.285,.174),'quarry')
            k.box((x,y,.456),(.318,.316,.069),'fossil')
            k.box((x,y,1.247),(.169,.177,1.552),'oak')
            shoe(k,x,y,.49,.179,.185,.105,.061,'tar')
            for h in (.569,1.106,1.873):
                k.box((x,y,h),(.198,.201,.066),'cut')
            # Outer knee supporting the cantilevered eaves.
            k.beam((x,y,1.38),(x*.76,y*.74-.48,2.018),.092,.117,'oak')
        bow(k,(x,ys[0]),(x,ys[1]))
        k.box((x,.272,1.963),(.122,2.025,.143),'oak')
    for y in ys:
        bow(k,(xs[0],y),(xs[1],y))
        k.box((-.055,y,1.984),(2.546,.134,.116),'cut')
    for x in (-.69,.69):
        k.box((x,-.189,2.042),(.109,2.061,.116),'oak')
        k.beam((x,-.36,1.916),(x,-1.189,2.044),.085,.092,'cut')
    # Twelve straight ring segments, including the precise windcloth rail
    # at apothem 1.387, z 2.10 used by life/craft.rs.
    for i in range(12):
        def rim(t,z,r):
            a = (i+t)*tau/12
            return (r*cos(a),.016+r*sin(a),z)
        k.beam(rim(0,2.067,1.388),rim(1,2.067,1.388),.106,.134,'oak')
        k.beam(rim(0,2.138,1.439),rim(1,2.138,1.439),.056,.041,'cut')
        k.box(rim(0,2.063,1.383),(.099,.097,.161),'cut')


def ridge(u):
    return (.69*u, .016, 2.936+.258*u-.161*(1-u*u))


def canvas(k):
    # Paired gores meet the sloping keel at the same stitch on both sides.
    # Tension lines run up the seams; the centre of each gore sags below.
    for i in range(12):
        def sail(t,f):
            angle=(i+t)*tau/12
            u,v=cos(angle),sin(angle)
            x,y,h=ridge(u)
            bow=sin(f*pi)
            r=1.435*(1-f)-.084*bow
            return (u*r+f*x,y+v*r,
                    2.157*(1-f)+f*h-.104*bow-.052*bow*sin(t*pi))
        # Alternate broad sun-faded gores and narrow madder borders. Carry
        # every stitched end to the same ring that holds the moving cloth.
        for a,b in [(0,.12),(.12,.44),(.44,.77),(.77,.96)]:
            if a==0:
                dye='oxblood' if i%3==0 else 'madder'
            else:
                dye='madder' if i in (1,4,7,10) else 'linen'
            for p,q in [(0,.48),(.48,1.)]:
                pts=[sail(p,a),sail(q,a),sail(q,b),sail(p,b)]
                k.panel(pts,dye)
                k.panel([(x,y,z-.022) for x,y,z in pts[::-1]],'cut')
            k.beam(sail(0,a),sail(0,b),.038,.041,'oak' if i%3==0 else 'reed')
        # A suspended brass diamond on a doubled leather tab at the splice.
        def rivet(t,h):
            u=(i+t)*tau/12
            return 1.464*cos(u),.016+1.464*sin(u),2.09+h
        k.panel([rivet(-.083,.059),rivet(-.083,-.068),rivet(0,-.155),
                 rivet(.083,-.068),rivet(.083,.059)],'oxblood')
        k.panel([(x*1.001,y*1.001,z) for x,y,z in
                 [rivet(-.05,-.021),rivet(0,-.095),rivet(.05,-.021),rivet(0,.046)]],'gold')
        # Sloped metal flashing overlaps the top edge of the canvas.
        for a,b in [(0,.5),(.5,1)]:
            def cover(t,f):
                x,y,z=sail(t,f)
                return x,y,z+.023
            k.panel([cover(a,.84),cover(b,.84),cover(b,1.),cover(a,1.)],'oxblood')
    for i in range(8):
        k.beam(ridge(i*.25-1.),ridge(i*.25-.75),.103,.101,'gold')
    for s in (-1,1):
        x,y,h=ridge(s)
        k.beam((x,y,2.),(x,y,h+.069),.121,.119,'oak')
        k.beam((x,-.808,2.087),(x,y,h-.038),.077,.098,'cut')
        k.beam((x,.829,2.087),(x,y,h-.038),.077,.098,'cut')
        k.box((x,y,h+.04),(.148,.144,.094),'gold')
    # A small gilded fish vane, tail to the river. Readable above the white
    # sail even when the full building is barely a hundred pixels across.
    x,y,h=ridge(1)
    k.beam((x,y,h),(x,y,h+.442),.048,.048,'tar')
    k.box((x,y,h+.405),(.074,.073,.084),'gold')
    for outline in [
        [(-.291,0.),(-.061,-.106),(.19,-.027),(.19,.033),(-.085,.094)],
        [(.131,0.),(.324,-.112),(.291,.0),(.324,.112)],
    ]:
        k.extrude([(x+u,y+.021,h+.288+z) for u,z in outline],(0,-.043,0),'gold')


def steelyard(k):
    # Hung from the spring of the front arch. Barely tilted, with two
    # brass pans and stone weights on the long arm.
    y=-.478
    k.box((-.122,y,1.705),(.052,.049,.379),'tar')
    k.beam((-.792,y,1.509),(.551,y,1.641),.059,.072,'gold')
    k.box((-.121,y,1.574),(.131,.103,.132),'cut')
    for s in (-1,1):
        x=-.121+s*.549
        h=1.107+.054*s
        lathe(k,x,y,h,[(0,.077,None),(.085,.217,'gold'),(.104,.229,'honey')],8)
        for u,v in ((-.168,-.112),(.168,-.112),(0,.204)):
            k.beam((x+u,y+v,h+.091),(x,y,h+.468),.019,.019,'gold')
    k.box((-.133,.496,.329),(1.179,.671,.478),'oak')
    k.box((-.133,.496,.606),(1.284,.749,.077),'cut')
    for i in range(4):
        lathe(k,-.532+.231*i,.406,.639,[(0,.079,None),(.157-.023*i,.094,'jade'),
               (.184-.023*i,.072,'gold')],6)
    barrel(k,-.823,.711,.09)
    sack(k,.631,.436,.09,.196,.562)
    sack(k,-.738,.041,.09,.224,.713,'reed')


def build(k):
    k.box((0,0,.046),(2.965,2.957,.092),'sill')
    start=len(k.verts)
    fair(k)
    k.verts[start:]=[(.826*.866*x-.242,.77*y-.978,.09+.863*z) for x,y,z in k.verts[start:]]
    frame(k)
    steelyard(k)
    canvas(k)
    banner(k,-1.285,.404,1.826,.431,.749,-tau/4)
