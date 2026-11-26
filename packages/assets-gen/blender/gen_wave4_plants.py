"""Redcurrant canes and an oasis coconut palm for the natural-resource catalogue."""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generator_cli import generator_args, selected_assets
from hero_ecology import build_ecology, limb


UP = Vector((0, 0, 1))
SWATCHES = {
    'bark': {'cane':'593f30', 'spur':'806043', 'trunk':'9b8362', 'scar':'7b624c'},
    'leaf': {'hazel':'678951', 'blade':'749b52', 'lime':'9db361', 'under':'537947',
             'fern':'648c54', 'palm':'438066', 'jade':'589273', 'heart':'8bab58',
             'ripe':'b09e62', 'litter':'a07d48', 'petiole':'9a9953', 'rachis':'72915e'},
    'earth': {'mould':'725e47', 'humus':'81704a'},
    'rope': {'coir':'83704f', 'bract':'b29765'},
    'wood': {'cut':'b69f74'},
    'berry_skin': {'currant':'b63347','ruby':'a2223c','garnet':'871e35','coral':'cd4b51'},
    'leather': {'husk':'89934c','coconut':'b59858','blossom':'573638'},
}
COLORS = {tag: color for tags in SWATCHES.values() for tag,color in tags.items()}
PROFILES = {tag: surface for surface,tags in SWATCHES.items() for tag in tags}


def sheet(g, points, faces, tints):
    """Preserve ordered winding on open folded leaf surfaces."""
    start = len(g.verts)
    g.verts.extend(points)
    g.faces.extend(tuple(start+i for i in face) for face in faces)
    g.materials.extend(tints)


def fruit(g, pos, r, height, n, phase, color, calyx=False):
    # The smooth waxy skin is slightly indented at the blossom pole.
    points = [pos-UP*height]
    for z, radius in ((-.47,.86),(.39,.95)):
        points.extend(pos+Vector((cos(a)*radius*r,sin(a)*radius*r,height*z))
                      for a in (phase+j*tau/n for j in range(n)))
    points.append(pos+UP*height*.93)
    faces, tints = [], []
    for i in range(n):
        j = (i+1)%n
        faces.extend(((0,1+j,1+i),(1+i,1+j,1+n+j,1+n+i),(1+n+i,1+n+j,2*n+1)))
        tints.extend((color,color,color))
    g.solid(points,faces,tints)
    if calyx:
        # A dried three-point calyx sits on the shoulder facing out of the bunch.
        f = Vector((cos(phase),sin(phase),-.74)).normalized()
        u = Vector((-sin(phase),cos(phase),0)); v = f.cross(u)
        center = pos+f*r*.989
        p=[center+UP*.001]
        for i in range(6):
            a=i*pi/3
            p.append(center+(u*cos(a)+v*sin(a))*(.29 if i%2==0 else .10)*r)
        sheet(g,p,[(0,1+i,2+i) for i in (0,2,4)],['blossom']*3)


def currant_leaf(g, p, angle, length, slope, roll, color, vein=True):
    f = Vector((cos(angle),sin(angle),slope))
    s = Vector((-sin(angle),cos(angle),roll))
    # Three primary lobes and two smaller basal lobes rise from the petiole.
    outline = [(0,0),(.02,-.26),(.22,-.42),(.31,-.35),(.62,-.40),
               (.65,-.22),(1,0),(.65,.22),(.64,.39),(.31,.35),(.22,.42),(.02,.26)]
    def leaf_point(x,y):
        return p + length*(f*x+s*y+UP*(.15*sin(pi*x)-.19*x*x-.14*abs(y)))
    points = [leaf_point(x,y) for x,y in outline]
    points.append(leaf_point(.43,0)+UP*length*.060)
    faces=[(12,i,(i+1)%12) for i in range(12)]
    sheet(g,points,faces,[color]*12)
    if vein:
        ridge=points[-1]+UP*.0007
        strip=[points[0]+UP*.001,ridge-s*length*.012,ridge+s*length*.012,
               points[6]+UP*.001]
        sheet(g,strip,[(0,2,1),(1,2,3)],['lime','hazel'])


def currant_truss(g, p, angle, count, rng):
    f = Vector((cos(angle),sin(angle),0)); s=Vector((-sin(angle),cos(angle),0))
    tip = p+f*.082-UP*(.094+.023*count)
    elbow = p+f*.060-UP*.040
    limb(g,[(*p,.009),(*elbow,.007),(*tip,.003)],3,'petiole')
    for i in range(count):
        t=(i+.28)/count
        neck=elbow.lerp(tip,t)
        sign=1 if i%2==0 else -1
        r=(.036 if i<3 else .030)*rng.uniform(.92,1.08)
        center=neck+s*sign*(.033 if i<count-1 else .008)+f*.013-UP*(r*.76)
        end=center+UP*(r*.65)
        # A folded green pedicel tucks into the berry, hiding both of its ends.
        sheet(g,[neck-s*.003,neck+f*.003,neck+s*.003,end-s*.002,end+f*.002,end+s*.002],
              [(0,1,4,3),(1,2,5,4)],['petiole','petiole'])
        fruit(g,center,r,r*1.04,5,angle+sign*.47,
              ('currant','ruby','garnet','coral')[(i+rng.randrange(3))%4],i%2==0)


def berry_bush(g):
    rng=Random(612)
    # Distinct older canes arch out of one stool and arch downward under the fruit.
    # Upper spurs grow upright and keep light between the layers.
    for i,(angle,reach,height) in enumerate(((-1.77,.29,.46),(-.67,.35,.43),
               (.25,.33,.53),(1.39,.31,.49),(2.59,.30,.45),(-2.83,.32,.53))):
        f=Vector((cos(angle),sin(angle),0)); s=Vector((-sin(angle),cos(angle),0))
        root=f*.033+s*.019
        elbow=root+f*reach*.35+s*.035+UP*height*.54
        fork=f*reach*.78-s*.022+UP*height
        tip=f*reach+s*.036+UP*(height-.038)
        limb(g,[(*root,.032),(*elbow,.024),(*fork,.017),(*tip,.007)],5,'cane',i*.38)
        angle2=angle+(.87 if i%2==0 else -.87)
        sidebud=elbow.lerp(fork,.68)+Vector((cos(angle2)*.090,sin(angle2)*.090,.122))
        limb(g,[(*elbow.lerp(fork,.42),.014),(*sidebud,.005)],4,'spur',angle)
        for n,(p,a,h) in enumerate(((fork,angle-.88,.175),(fork,angle+.82,.167),
                         (tip,angle+.10,.165),(sidebud,angle2+.63,.177),
                         (sidebud,angle2-.97,.148),(elbow.lerp(fork,.46),angle2+1.30,.173))):
            currant_leaf(g,p,a,h*rng.uniform(1.07,1.24),.32 if n in (2,3) else rng.uniform(-.48,.14),
                         rng.uniform(-.54,.54),('blade','hazel','lime','blade','fern','under')[(n+i)%6],n%2==0)
        currant_truss(g,tip,angle,4 if i%3 else 5,rng)
    for i in range(3):
        a=i*tau/3+.28
        f=Vector((cos(a),sin(a),0))
        base=f*.04+UP*.12; bud=f*.075+UP*(.59+.042*sin(a))
        limb(g,[(*base,.015),(*(base.lerp(bud,.57)+f*.025),.011),(*bud,.005)],4,'spur')
        for k in range(3):
            currant_leaf(g,bud-UP*(k*.037),a+k*1.84,.132+.009*k,.35-k*.28,
                         .44*sin(a+k),'lime' if i==0 and k==0 else 'hazel',k==0)
    # A low irregular patch of humus and curled fallen leaves grounds the intertwined stems.
    g.rings([[(cos(i*tau/9)*r*(1+.09*sin(i*2.3)),sin(i*tau/9)*r*.84,z)
              for i in range(9)] for z,r in ((0,.193),(.016,.156))],'mould')
    for i in range(7):
        a=i*2.4
        p=Vector((cos(a)*(.16+.014*(i%4)),sin(a)*.19,.023))
        currant_leaf(g,p,a+.40,.091+.013*(i%4),.16,.17,'litter' if i%3 else 'under',False)


def coconut_palm(g):
    rng=Random(821)
    def axis(t):
        return Vector((-.24+.54*t-.083*sin(tau*t),.025-.109*sin(pi*t),1.49*t))
    # A continuous tapered trunk. Each old leaf base leaves an oblique, raised seam.
    rings, colors = [], []
    n=7; scars=12
    for i in range(scars):
        for j,(step,flare) in enumerate(((0,1.08),(.14,.98),(.86,.96))):
            t=(i+step)/scars
            r=(.064+.062*(1-t)**4+.010*sin(pi*t))*flare
            ring=[]
            for k in range(n):
                a=(k+.25)*tau/n
                shift=.012*sin(a+.41*i)*min(t*scars,1)
                ring.append(axis(t)+Vector((r*cos(a),r*sin(a),shift)))
            rings.append(ring)
            if i or j:
                colors.extend(['scar','cut','trunk'][j] for _ in range(n))
    g.rings(rings,['scar']+colors+['scar'])
    crown=axis(1)
    for i in range(7):
        a=i*tau/7+.31
        f=Vector((cos(a),sin(a),0)); s=Vector((-sin(a),cos(a),0))
        p=crown-UP*.105
        # Interleaving almond-shaped leaf boots reveal fibrous edges below the live crown.
        q=p+f*.094; tip=p+f*.053+UP*(.105+.014*sin(i))
        sheet(g,[p+f*.047-UP*.047,q-s*.036,q+UP*.044+f*.008,q+s*.036,tip],
              [(0,1,2),(0,2,3),(1,4,2),(2,4,3)],['coir','bract','coir','bract'])
    for i in range(6):
        a=.40+i*2.38
        f=Vector((cos(a),sin(a),0)); pos=crown+f*(.078+.025*(i%2))-UP*(.09+(i%3)*.046)
        fruit(g,pos,.059+(i%2)*.008,.075,6,a,'coconut' if i%3==0 else 'husk')
    # Low mature fronds carry sweeping dark leaflets; pale young fans rise above the crown.
    for tier,nfronds in enumerate((7,6,2)):
        for i in range(nfronds):
            a=.21+(i+.46*tier)*tau/nfronds+rng.uniform(-.06,.06)
            f=Vector((cos(a),sin(a),0)); s=Vector((-sin(a),cos(a),0))
            length=(.691,.535,.322)[tier]*rng.uniform(.92,1.08)
            drift=rng.uniform(-.072,.072); fall=(.25,.034,-.189)[tier]+.04*cos(i*2.4)
            def spine(t):
                return crown+f*length*t+s*drift*t*t+UP*(.207*sin(pi*t)-fall*t*t+.025*tier)
            segments=(8,7,5)[tier]
            rows=[]
            for j in range(segments+1):
                t=j/segments
                width=.013*(1-.81*t)
                rows.extend([spine(t)-s*width,spine(t)+UP*.005,spine(t)+s*width])
            faces=[(j*3+k,j*3+3+k,j*3+4+k,j*3+1+k) for j in range(segments) for k in (0,1)]
            sheet(g,rows,faces,['rachis' if tier<2 else 'petiole']*len(faces))
            for j in range(segments):
                t=.068+.86*j/segments
                for sign in (-1,1):
                    u=t+(.03 if sign==1 else 0)
                    p=spine(u)
                    extension=length*(.119+.204*sin(pi*u))*(1-.22*tier)*rng.uniform(.92,1.05)
                    sweep=length*(.085+.09*u)
                    mid=p+sign*s*(extension*.64)+f*(sweep*.45)-UP*(extension*.14)
                    tip=p+sign*s*extension+f*sweep-UP*(extension*(.40+.14*u))
                    wide=length*(.029+.024*sin(pi*u))
                    points=[p-f*wide*.60,mid-f*wide,mid+UP*(.010+.006*sin(pi*u)),
                            p+f*wide*1.20,tip]
                    shade=(('palm','jade','fern'),('jade','heart','fern'),('heart','lime','heart'))[tier]
                    tint=shade[(j+i+(sign==1))%3]
                    inds=[(0,1,2),(0,2,3),(2,1,4),(3,2,4)]
                    sheet(g,points,[face[::-1] for face in inds] if sign==1 else inds,
                          [tint,tint,shade[(j+i)%3],tint])


RECIPES = (('berry_bush',berry_bush,1.14),('palm_tree',coconut_palm,1.37))


if __name__=='__main__':
    directory,only=generator_args()
    for name,sculpt,span in selected_assets(RECIPES,only):
        build_ecology(directory/(name+'.glb'),name,sculpt,span,COLORS,PROFILES)
