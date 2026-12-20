"""Common hand-cut parts on the river. Coordinates are local Blender tiles."""
from math import cos, sin, pi, tau


def lathe(k, x, y, z, profile, paints, sides=10):
    """Outside from heel to crown; use a return lip on hollow vessels."""
    def p(n, pair):
        r, h = pair
        return x+r*cos(tau*n/sides), y+r*sin(tau*n/sides), z+h
    for j, (u,v) in enumerate(zip(profile,profile[1:])):
        for n in range(sides):
            k.panel([p(n,u), p(n+1,u), p(n+1,v), p(n,v)], paints[j])


def cask(k,x,y,z,s=1.,brew='oak'):
    rows=[(.148,0),(.153,.06),(.164,.064),(.164,.09),(.155,.09),(.169,.22),
          (.155,.335),(.164,.335),(.164,.362),(.153,.362),(.148,.42),(.131,.407)]
    lathe(k,x,y,z,[(r*s,h*s) for r,h in rows],
          [brew,'tar','shade','tar',brew,brew,'tar','shade','tar',brew,'cut'],9)
    k.panel([(x+s*.135*cos(i*tau/9),y+s*.135*sin(i*tau/9),z+s*.408)
             for i in range(9)],'oak')


def sheaf(k,x,y,z,scale=1.,mat='linen'):
    profile=[(.125,0),(.177,.071),(.164,.255),(.067,.34),(.047,.357),(.073,.419),(.009,.401)]
    lathe(k,x,y,z,[(r*scale,h*scale) for r,h in profile],
          ('oak',mat,mat,'tar',mat,'shade'),7)


def rope(k,a,b,sag,mat='cut',n=6,w=.014):
    last=a
    for i in range(1,n+1):
        t=i/n
        q=tuple((1-t)*u+t*v-(4*t*(1-t)*sag if j==2 else 0) for j,(u,v) in enumerate(zip(a,b)))
        k.beam(last,q,w,w,mat)
        last=q


def bell(k,x,y,h,s=1.):
    """Suspension height is measured to the underside of the oak yoke."""
    rows=[(.029,-.49),(.242,-.52),(.291,-.581),(.328,-.577),(.333,-.542),
          (.27,-.498),(.223,-.431),(.221,-.405),(.201,-.39),(.163,-.175),
          (.17,-.158),(.164,-.128),(.13,-.099),(.042,-.074)]
    lathe(k,x,y,h,[(r*s,z*s) for r,z in rows],
          ['shade','tar','gold','gold','gold','gold','oak','gold','gold','oak','gold','gold','gold'],16)
    k.box((x,y,h-.051*s),(.093*s,.1*s,.135*s),'tar')
    k.box((x,y,h-.545*s),(.04*s,.04*s,.196*s),'shade')
    k.beam((x,y,h-.68*s),(x,y,h-.598*s),.078*s,.078*s,'gold',True)


def awning(k,x,y,z,w,d,paint):
    """Two-colour sagging cloth on four staves, alternating small tabs."""
    for sign in (-1,1):
        u=x+sign*(w/2-.06)
        for edge in (-1,1):
            v=y+edge*(d/2-.038)
            k.beam((u,v,z),(u+sign*.023,v,z+.926),.045,.047,'oak')
        k.beam((u,y-d*.5,z+.906),(u,y+d*.5,z+.906),.043,.042,'oak')
    def p(j,t):
        return x+w*(j/7-.5),y+d*t/2,z+1.225-.29*abs(t)**.65-.082*sin(pi*j/7)
    for j in range(7):
        mat=paint if j not in (1,5) else 'linen'
        for t in (-1,-.45,0,.45):
            b=t+.45 if t in (-.45,0) else t+.55
            panel=[p(j,t),p(j+1,t),p(j+1,b),p(j,b)]
            k.panel(panel,mat)
            k.panel(panel[::-1],mat)
        a,b=p(j,-1),p(j+1,-1)
        k.panel([a,(a[0],a[1],a[2]-.071),((a[0]+b[0])/2,a[1],a[2]-.115),
                 (b[0],b[1],b[2]-.067),b],mat)
    k.beam((x-w/2-.069,y,z+1.235),(x+w/2+.069,y,z+1.235),.036,.036,'cut')


def roof(k,x,y,h,span,run,fall,surface,*,turned=False,sections=5,courses=5):
    """Split-batten ridge, sprung eaves, ragged reed tips and overlapping courses.
    span is the ridge half-length, run is horizontal ridge to drip edge.
    """
    grass=surface=='reed'
    def p(u,v,offset=0.):
        a,b=u*span,v*run
        lip=(.107 if span>.6 else .041)*abs(u)**2.4-.015*cos(6*u)
        h0=h+lip-fall*(1-max(0.,1-abs(v))**1.25)
        return x+(-b if turned else a),y+(a if turned else b),h0+offset
    def timber(a,b,w,d,mat):
        k.beam(p(*a),p(*b),w,d,mat)
    for i in range(sections):
        a,b=2*i/sections-1,2*(i+1)/sections-1
        ridge='cut' if grass else ('gold' if surface=='jade' else 'oak')
        timber((a,0,.039),(b,0,.039),.12,.095,ridge)
        for side in (-1,1):
            timber((a,side,-.083),(b,side,-.083),.112,.101,'oak')
            timber((a,side,-.145),(b,side,-.145),.109,.03,'tar')
            for row in range(courses):
                v0=row/courses*side
                v1=((row+1)/courses+(.012 if row+1<courses else .0))*side
                extra=.021 if row+1<courses else .031
                pts=[p(a,v0),p(b,v0),p(b,v1,extra),p(a,v1,extra)]
                mat=surface
                if surface=='moss_tile':
                    value=(i*13+row*7+i*row+side)%17
                    if value in (0,7,9,14):
                        mat='slate'
                    elif value in (2,11):
                        mat='umber_tile'
                k.extrude(pts if side<0 else pts[::-1],(0,0,-(.108 if grass else .069)),mat)
            if grass:
                for m in range(6):
                    u=a+(b-a)*(m+.5)/6
                    curl=cos(u*73)
                    timber((u,side*(.764+.102*curl),.021),(u+.007*curl,side*(1.034+.039*cos(u*45)),-.051+.031*curl),
                           .083+.042*curl,.038,'reed' if m%4 else 'cut')
            elif span>.76:
                timber((a,side,-.041),(b,side,-.041),.094,.044,'gold' if surface=='jade' else 'cut')
    for sign in (-1,1):
        for side in (-1,1):
            for t in (0,.5):
                timber((sign,t*side,-.06),(sign,(t+.5)*side,-.06),.077,.141,'oak')
            timber((sign,0,-.019),(sign,.2*side,-.222),.081,.091,'cut')
    for n in (-.73,0,.73):
        for side in (-1,1):
            timber((n,-.065*side,.09),(n,.23*side,.038),.052,.054,'oak')
