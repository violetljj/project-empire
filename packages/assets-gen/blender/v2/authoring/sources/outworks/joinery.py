"""Workshop parts, in tiles. South (-Y) faces the street; the garden sits to the north."""
from math import cos, pi, sin, tau
from book import Kit, cross, factor, plus, unit

BOTH = (-1, 1)


def shift(k, start, x=0., y=0., angle=0., z=0.):
    c, s = cos(angle), sin(angle)
    k.verts[start:] = [(x+u*c-v*s, y+u*s+v*c, z+w) for u,v,w in k.verts[start:]]


def circles(k, sections, mats, base=True, cap=True):
    if base:
        k.panel(sections[0][::-1], mats[0])
    for lo, hi, mat in zip(sections, sections[1:], mats):
        k.join(lo, hi, mat)
    if cap:
        k.panel(sections[-1], mats[-1])


class Yard(Kit):
    def rod(self, start, end, radius, mat='oak', sides=10, taper=None):
        self.lathe(start, end, [(0,radius),(1,radius if taper is None else taper)], [mat], sides)

    def lathe(self, start, end, profile, mats, sides=16, close=True):
        v = plus(end, factor(start,-1))
        d = unit(v)
        normal = unit(cross(d, (0,0,1) if abs(d[2])<.92 else (1,0,0)))
        b = cross(d, normal)
        rays = [plus(factor(normal,cos(tau*i/sides)), factor(b,sin(tau*i/sides))) for i in range(sides)]
        rings = [[plus(plus(start, factor(v,t)), factor(ray,r)) for ray in rays] for t,r in profile]
        circles(self, rings, mats, close, close)

    def cord(self, points, radius=.008, mat='cut', n=6, loop=False):
        """Tube with mitred joints; the section follows the bent rope."""
        rings = []
        for i,p in enumerate(points):
            a = points[i-1] if i or loop else p
            b = points[(i+1)%len(points)] if i<len(points)-1 or loop else p
            heading = unit(plus(b, factor(a,-1)))
            if i == 0:
                axis = (0,0,1) if abs(heading[2])<.91 else (1,0,0)
            across = unit(cross(heading,axis))
            axis = unit(cross(across, heading))
            rings.append([plus(p,plus(factor(axis,radius*cos(tau*j/n)),factor(across,radius*sin(tau*j/n)))) for j in range(n)])
        if loop:
            rings.append(rings[0])
        circles(self, rings, [mat]*len(rings), not loop, not loop)

    def loop(self, x,y,z, rx,rz, r=.009, mat='cut', skew=0., n=24):
        self.cord([(x+rx*cos(t)+skew*sin(t), y, z+rz*sin(t)) for t in [tau*i/n for i in range(n)]],r,mat,loop=True)

    def lantern(self,x,y,z,h=.27,r=.057):
        self.lathe((x,y,z-h),(x,y,z),[(0,r*.4),(.12,r*.84),(.17,r*.84),(.22,r),
                   (.65,r),(.81,r*.5),(.85,r*.17),(1,r*.14)],
                   ['bronze','gold','bronze','honey','bronze','gold','iron'],12)
        for i in range(6):
            a=tau*i/6
            u,v = x+r*cos(a),y+r*sin(a)
            self.rod((u,v,z-.79*h),(u,v,z-.34*h),.004,'iron',5)

    def flag(self,x,y,z,w=.22,h=.4,mark='fork',drop=.05,angle=0.):
        start=len(self.verts)
        self.rod((-w*.65,0,.01),(w*.65,0,.01),.014,'cut')
        for s in BOTH:
            self.rod((s*w*.6,0,.01),(s*w*.68,0,.01),.019,'gold',8,.01)
        def p(u,v):
            edge = (.96-u*u*.14) if mark=='peak' else (.96-.21*(1-abs(u)))
            return u*w/2, -.008-drop*v*(.76+.24*sin(4*u+v))-.011*cos(6*u), -h*v*edge
        for i in range(10):
            a,b=i/5-1,(i+1)/5-1
            for lo,hi in ((0,.09),(.09,.38),(.38,.62),(.62,.91),(.91,1)):
                self.sheet([p(a,lo),p(a,hi),p(b,hi),p(b,lo)],'gold' if lo in (0,.91) else 'team')
        for s in BOTH:
            self.cord([plus(p(t*s*.61,.39+.28*(1-t)),(0,-.006,0)) for t in (0,.25,.5,.75,1)],.008,'linen')
            self.cord([p(s,t) for t in (0,.25,.5,.75,1)],.005,'gold')
        shift(self,start,x,y,angle,z)

    def bundle(self,x,y,z=.043,n=7):
        for i in range(n):
            a=tau*i/n
            self.rod((x+.052*cos(a),y+.052*sin(a),z),(x+.08*cos(a),y+.08*sin(a),z+.32+.019*cos(3*a)),.027,'reed',7)
        self.rod((x,y,z+.057),(x,y,z+.294),.062,'straw',10)
        for h in (.10,.125,.23):
            self.rod((x,y,z+h),(x,y,z+h+.015),.095 if h<.2 else .105,'tar',14)

    def sack(self,x,y,z=.042,r=.1,h=.24):
        # Gathered pleats continue past the tie into the shadow of the mouth.
        profile=[(.68,0,0),(.92,.08,.024),(1,.32,.037),(.94,.52,.047),(.69,.73,.115),
                 (.26,.8,.052),(.23,.87,.025),(.51,1,.12),(.36,1,.11),(.1,.91,.033)]
        def point(i,p):
            u,t,j=profile[p]
            a=tau*i/18+.25*t
            l=r*(u+j*(cos(7*a)+.24*sin(5*a)))
            return x+l*cos(a),y+l*sin(a),z+h*(t+max(0,t-.87)*.39*sin(4*a))
        circles(self,[[point(i,p) for i in range(18)] for p in range(len(profile))],
                ['linen']*8+['tar'])
        for i in range(0,18,3):
            self.cord([point(i,p) for p in range(2,6)],.003,'reed',4)
        for t in (.814,.858):
            self.rod((x,y,z+t*h),(x,y,z+(t+.043)*h),r*.326,'cut',12)

    def hinge(self,x,y,z,w):
        self.box((x,y,z),(w,.019,.029),'iron')
        for offset in (-.38,0,.38):
            self.rod((x+w*offset,y,z),(x+w*offset,y-.016,z),.009,'bronze',6)

    def stockade(self,x0,x1,y,z=.04,station=.235,height=.36):
        count=max(1,round((x1-x0)/station))
        for h in (.25,.72):
            self.beam((x0,y,z+height*h),(x1,y,z+height*h),.032,.045,'oak',True)
        for i in range(count+1):
            x=x0+i*(x1-x0)/count
            self.rod((x,y,z-.015),(x,y,z+height+.019*cos(5*i)),.03,'cut',9,.023)
            for h in (.21,.68,.77):
                self.rod((x,y,z+height*h),(x,y,z+height*h+.021),.034,'tar',9)

    def arch_stones(self, x, y, z, span, rim, depth, mat, key, lift, n=13):
        for i in range(n):
            def point(t, thick):
                a = pi*t/n
                return (x+(span+thick)*cos(a),y+.5*depth,z+(lift+thick)*sin(a))
            keystone = i==n//2
            r = rim*(1.32 if keystone else .99)
            self.extrude([point(i+.014,0),point(i+.014,r),point(i+.986,r),point(i+.986,0)],
                         (0,-depth-(.015 if keystone else 0),0),key if keystone else mat)

    def tiles(self, x,y,z,w,d,rise, mat, count, courses, eaves='tar'):
        """Real staggered slates laid from gutter to ridge. Ridge line runs north."""
        self.roof((x,y,z),w,d,rise,mat,eaves,axis='y')
        for s in BOTH:
            def p(v,u,h):
                return (x+s*(1-u)*w*.5, y+d*(v-.5), z+rise*u+h)
            for i in range(courses):
                a, b = i/courses, (i+1.13)/courses
                for j in range(count+(i%2)):
                    lo=max(0.,(j-.5*(i%2))/count)+.001
                    hi=min(1.,(j+1-.5*(i%2))/count)-.001
                    if i==courses-1:
                        b=1.
                    pts=[p(lo,a,.028),p(hi,a,.028),p(hi,b,.01),p(lo,b,.01)]
                    self.extrude(pts if s>0 else pts[::-1],(0,0,.010),mat)
            for v in (0,1):
                self.beam(p(v,0,.027),p(v,1,.027),.056,.061,'cut',True)
            for j in range(count):
                v=(j+.5)/count
                self.beam(p(v,0,-.031),p(v,.28,-.031),.034,.043,'cut',True)
        for j in range(count):
            a=y+d*(j/count-.5)
            self.rod((x,a,z+rise+.031),(x,a+d/count-.002,z+rise+.031),.055,eaves,10,.049)

    def stone_step(self,x,y,z,w,d,h,mat='quarry'):
        self.box((x,y,z+h/2),(w,d,h),mat)
        self.box((x,y,z+h-.01),(w+.035,d+.027,.04),'chalk')
