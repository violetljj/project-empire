"""Miniature building details for the north, Bosporus and solar highlands."""
import math
from mathutils import Vector

from gen_courts import grid_face


def face(g, pts, mat, normal):
    grid_face(g,pts,[tuple(range(len(pts)))],mat,Vector(normal))


def roof(g, art, x,y,z,w,d,rise,kind, rows=4, cols=8,hip=0):
    """Lapped, staggered courses with individually irregular tile/sheaf edges."""
    edge={"shingle":"dark","sod":"wood","tile":"tile","thatch":"rush"}[kind]
    eave={"shingle":"oak","sod":"sap","tile":"red","thatch":"rush"}[kind]
    for s in (-1,1):
        def point(t, a, lift=0):
            # On a hip, narrow the ridge in plan while keeping the eave rectangular.
            yy=y+(a-.5)*d*(1-hip*(1-t))
            return (x+s*w*.5*t, yy, z+rise*(1-t)+lift)
        base=[point(t,a) for t,a in [(0,0),(0,1),(1,1),(1,0)]]
        g.rings([base,[(i,j,k-.052) for i,j,k in base]],edge)
        for row in range(rows):
            cuts=[0]+[v for c in range(cols) if 0<(v:=(c+(row%2)*.5)/cols)<1]+[1]
            for c,(a,b) in enumerate(zip(cuts,cuts[1:])):
                h=(row*19+c*13+(s+1)*3)%11
                t0=row/rows
                t1=(row+1)/rows
                rough=.013 if kind in ("thatch","sod") else .0035
                outline=[(t0,a+.001,.011),(t0,b-.001,.011),
                         (t1+(h%3)*.003,b-.001,.039),
                         (t1+(2+h%4)*rough,(a+b)*.5,.044),
                         (t1+(h%2)*.004,a+.001,.038)]
                pts=[point(t,f,lift) for t,f,lift in outline]
                # Each patch carries continuous ridge-to-eave brush strokes.
                uv=[(.01,.98),(.99,.98),(.99,.05),(.51,.01),(.01,.05)]
                if (Vector(pts[1])-Vector(pts[0])).cross(Vector(pts[2])-Vector(pts[0])).z<0:
                    pts.reverse()
                    uv.reverse()
                art.surface(kind,pts,uv)
                a1,b1=point(t1,a,0),point(t1,b,0)
                face(g,[point(t1,a,.037),point(t1,b,.037),b1,a1],eave,(s,0,1))
        for a in (0,1):
            g.stick(point(0,a,.050),point(1,a,.017),.05,eave)
        g.stick(point(1,0,-.030),point(1,1,-.030),.075,edge)
    for sign in (-1,1):
        ey=y+sign*d/2
        apex=(x,y+sign*d/2*(1-hip),z+rise)
        if hip:
            face(g,[(x-w/2,ey,z),(x+w/2,ey,z),apex],eave,(0,sign,1))
            def hip_pt(u,t,lift=0):
                return (x+u*w*.5*(1-t),ey+(apex[1]-ey)*t,z+rise*t+lift)
            for row in range(rows):
                t0,t1=row/rows,min(.994,(row+1)/rows)
                count=max(2,round((1-t0)*8))
                for col in range(count):
                    u0,u1=col*2/count-1,(col+1)*2/count-1
                    coords=[hip_pt(u0,t0,.037),hip_pt(u1,t0,.037),hip_pt(u1,t1,.010),hip_pt(u0,t1,.010)]
                    uv=[(0,0),(1,0),(1,1),(0,1)]
                    if sign>0:
                        coords.reverse()
                        uv.reverse()
                    art.surface(kind,coords,uv)
        else:
            g.front([(x-w/2,z),(x+w/2,z),(x,z+rise)],ey-.014,.028,edge)
    g.stick((x,y-d*.5*(1-hip)-.035,z+rise+.035),
            (x,y+d*.5*(1-hip)+.035,z+rise+.035),.095,eave,n=6)


def archrow(g, x,y,z, bays,pitch,spring,depth, side=False, dark=False):
    """A continuous arcade with open arch throats and square-to-round capitals."""
    def p(u,v,h):
        return (x-v,y+u,z+h) if side else (x+u,y+v,z+h)
    for i in range(bays+1):
        u=(i-bays/2)*pitch
        a,b,_=p(u,0,0)
        r=pitch*.083
        g.box(a,b,z,r*2.95,r*2.95,.075,"slate" if dark else "lightstone")
        g.pillar(a,b,z+.07,r*1.04,r*.83,spring-.11,"pinewood" if dark else "limestone",6)
        g.pillar(a,b,z+spring-.062,r*.84,r*1.65,.080,"oak" if dark else "lightstone",6)
        g.box(a,b,z+spring+.010,r*3.0,r*3.0,.045,"brass" if dark else "stone")
    rad=pitch*.42
    for i in range(bays):
        cx=(i+.5-bays/2)*pitch
        for j in range(8):
            a,b=math.pi*j/8,math.pi*(j+1)/8
            t=[(cx+math.cos(a)*rad,spring+math.sin(a)*rad),
               (cx+math.cos(b)*rad,spring+math.sin(b)*rad),
               (cx+math.cos(b)*(rad+.058),spring+math.sin(b)*(rad+.058)),
               (cx+math.cos(a)*(rad+.058),spring+math.sin(a)*(rad+.058))]
            tag=("oak" if j in (3,4) else "wood") if dark else ("lightstone" if j%3 else "tile")
            # Adjacent radial faces are shared, and the extrados is buried
            # under the spandrel. Keep the front, rear and visible soffit.
            front=[p(u,-depth/2,h) for u,h in t]
            rear=[p(u,depth/2,h) for u,h in t]
            normal=(1,0,0) if side else (0,-1,0)
            face(g,front,tag,normal)
            face(g,rear,tag,tuple(-k for k in normal))
            face(g,[front[0],front[1],rear[1],rear[0]],tag,
                 (0,-math.cos((a+b)/2),-1) if side else (-math.cos((a+b)/2),0,-1))
        for sign in (-1,1):
            for j in range(4):
                a,b=j*math.pi/8,(j+1)*math.pi/8
                aa,bb=rad+.052,rad+.052
                q=[(cx+sign*aa*math.cos(a),spring+aa*math.sin(a)),
                   (cx+sign*bb*math.cos(b),spring+bb*math.sin(b))]
                top=spring+rad+.10
                face(g,[p(u,-depth*.32,h) for u,h in (q[0],q[1],(q[1][0],top),(q[0][0],top))],
                     "wood" if dark else "limestone",(1,0,0) if side else (0,-1,0))
    a=p(-pitch*bays*.5-depth*.50,0,spring+rad+.08)
    b=p(pitch*bays*.5+depth*.50,0,spring+rad+.08)
    g.stick(a,b,depth*1.18,"oak" if dark else "lightstone")


def banner(g,x,y,top,w,h):
    # Two folded tails flank a red/gold binding; white dye is reserved for the client.
    loop=[(x-w/2,y,top),(x+w*.04,y-.038,top+.015),(x+w/2,y+.01,top),
          (x+w*.43,y+.018,top-h*.82),(x+w*.17,y-.008,top-h),
          (x,y-.03,top-h*.82),(x-w*.19,y-.024,top-h*.99),(x-w*.44,y,top-h*.83)]
    face(g,loop,"team",(0,-1,0))
    g.stick((x-w*.57,y,top+.02),(x+w*.57,y,top+.02),.037,"brass")
    for s in (-1,1):
        g.stick((x+s*w*.455,y-.008,top-.025),(x+s*w*.39,y+.001,top-h*.76),.015,"brass")
    g.front([(x,top-h*.16),(x+w*.13,top-h*.35),(x,top-h*.54),(x-w*.13,top-h*.35)],y-.045,.01,"brass")


def front_disc(g,x,y,z,r,mat,n=12):
    g.front([(x+r*math.cos(i*math.tau/n),z+r*math.sin(i*math.tau/n)) for i in range(n)],y,.015,mat)


def stair(g,x,y,z,w,n,run,rise,tag="lightstone"):
    for i in range(n):
        g.box(x,y+(i+.5)*run,z,w,run+.004,(i+1)*rise,tag if i%3 else "stone")
