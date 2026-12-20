"""Hand-hewn mine way. Four flush ends on the same 1 m Cartesian grid.

The cart can route across any shared edge. Two long runners and a pair
of scarfed through-ties share the historic .444 gauge and .178 tread.
The horse walks on crowned gravel between the flanges, not on a board.
"""
from math import sin, cos, tau

GAUGE = .222
CROWN = .178


def _road(k):
    # Two low embankments meet at a clay crossing. Cut timber rebates into
    # the surface, even in the middle, so the tops can never z-fight it.
    section = ((.106,CROWN),(.137,.159),(.164,.107),
               (.193,.084),(.222,.076),(.251,.081),(.268,.091),(.315,.068),
               (.372,.056),(.432,.047),(.5,.037))
    points = [(-x,z) for x,z in section[::-1]]+list(section)

    def at(i,j):
        x,h = points[i]
        y,t = points[j]
        base = max(h,t)
        if min(abs(abs(x)-GAUGE),abs(abs(y)-GAUGE))<.01:
            base = min(base,.107)
        elif abs(x)>.125 and abs(y)>.125:
            base += .011*sin(25*x+7*y)*cos(48*y)
        # A common section on opposite edges of the plot, including gravel.
        if abs(x)==.5 or abs(y)==.5:
            base = max(h,t)
        return x,y,base

    n = len(points)-1
    for i in range(n):
        for j in range(n):
            a,b,c,d = at(i,j),at(i+1,j),at(i+1,j+1),at(i,j+1)
            r = min(abs((a[0]+c[0])/2),abs((a[1]+c[1])/2))
            m = 'loam' if r<.136 or r>.334 else 'soot' if r<.245 else 'sill'
            k.panel([a,b,c,d],m)
    for a,b in ((1,0),(0,1),(-1,0),(0,-1)):
        for i in range(n):
            def edge(p,h):
                # A small undercut behind the square endgrain prevents
                # coincident mud and oak faces on an exposed end of track.
                run = .492 if h==.018 else .5
                return p*a+b*run,p*b-a*run,h
            x,z = points[i]
            y,w = points[i+1]
            if max(z,w)>.037:
                k.panel([edge(x,.018),edge(y,.018),edge(y,w),edge(x,z)],'loam')


def _rails(k):
    # Rounded wear edges and a narrow pale band worn in the heartwood.
    # Through-ties shoulder against the full-length timbers on both faces.
    profile = [(-.039,.058),(.039,.058),(.039,.162),(.029,CROWN),
               (.019,CROWN),(-.022,CROWN),(-.029,CROWN),(-.039,.161)]
    for sign in (-1,1):
        for axis in (0,1):
            def rail(u,v,h):
                v += sign*GAUGE
                if axis and h==CROWN:
                    # Top cheeks overhang the lower tenon and close the
                    # canted edges of the crossing timber without overlap.
                    u = {-.261:-.251,-.183:-.193,.183:.193,.261:.251}.get(u,u)
                return (-v,u,h) if axis else (u,v,h)
            joints = (-.5,-.261,-.183,.183,.261,.5) if axis else (-.5,.5)
            for lo,hi in zip(joints[::2],joints[1::2]):
                left = [rail(lo,v,h) for v,h in profile]
                right = [rail(hi,v,h) for v,h in profile]
                if lo==-.5:
                    k.panel([left[i] for i in (7,6,3,2,1,0)],'tar')
                if hi==.5:
                    k.panel([right[i] for i in (0,1,2,3,6,7)],'tar')
                for i,mat in enumerate(('tar','oak','oak','oak','cut','oak','oak','tar')):
                    if axis:
                        mat = 'tar' if i in (0,1,2,7) else 'oak'
                    j = (i+1)%len(left)
                    k.panel([left[i],left[j],right[j],right[i]],mat)
        for u in (-.412,-.131,.132,.414):
            # Debarked half-sleepers sit in the gravel; oak pegs pin the
            # flanges from outside, below both the wheel and the towpath.
            d = (.408+.032*sin(u*9+sign))*sign
            end = (u+.009*sign,d,.102)
            k.beam((u,.13*sign,.099),end,.084,.079,'oak',True)
            k.beam((u,.259*sign,.147),(u+.016,.349*sign,.141),.041,.039,'cut',True)
            k.drum((u+.009,sign*.294,.127),.021,.016,.048,7,'tar')
            if abs(u)>.3:
                k.beam((u-.032,.361*sign,.137),(u+.041,d,.121),.022,.023,'tar')
        for x in (-.222,.222):
            k.beam((x-.068,.373*sign,.099),(x+.073,.379*sign,.098),.051,.062,'oak',True)
            k.drum((x+.053,.375*sign,.117),.016,.012,.024,6,'cut')


def _bank(k):
    # Dark slag and pale split ballast gather only at the four banks.
    for s in (-1,1):
        for t in (-1,1):
            for j in range(17):
                a = 5*j+t*13+s
                x,y = s*(.369+.086*cos(a)),t*(.37+.087*sin(2*a))
                if abs(x)>.393 and abs(y)<.402:
                    continue
                r = .026+.015*cos(13*a)
                low = [(x+r*cos(i*tau/5),y+.85*r*sin(i*tau/5),.049) for i in range(5)]
                top = [(x+.71*r*cos(i*tau/5+.43),y+.64*r*sin(i*tau/5+.43),
                        .073+r*(.732+.54*cos(7*i+2*a))) for i in range(5)]
                k.join(low,top,'soot' if j%3 else 'stone')
                k.panel(top,('sill','quarry','iron','stone')[j%4])

    # One small cloth survey mark tied over the end peg. No flagpole or
    # stacked roadside marker through the saddle on the neighbouring tile.
    k.drum((.404,-.39,.029),.042,.037,.197,8,'oak')
    k.beam((.309,-.402,.199),(.489,-.402,.193),.032,.032,'cut')
    def flag(j,t):
        return (.322+.039*j,-.406-.049*t-.009*cos(5*j*t),
                .208-.1*t+.013*sin(5*j)*t)
    def tie(j):
        return .343+.028*j,-.303+.01*cos(3*j),.169+.009*cos(5*j)
    for i in range(4):
        k.sheet([flag(i,0),flag(i,1),flag(i+1,1),flag(i+1,0)],'team')
        k.sheet([flag(i,0),flag(i+1,0),tie(i+1),tie(i)],'team')


def crossing(k):
    _road(k)
    _rails(k)
    _bank(k)
