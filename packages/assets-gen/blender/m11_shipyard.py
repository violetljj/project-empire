"""The shipwright's forms: clinker planking, rigged canvas and miniature deck fittings."""

from math import cos, pi, sin
from mathutils import Vector

from common_utils import make_pbr_material
from pbr_craft import finish_pbr


PAINT = {
    'wale': ('70442c', 'wood'), 'keel': ('563927', 'wood'), 'strake': ('a46437', 'wood'),
    'honey': ('bf8851', 'wood'), 'deck': ('c9a170', 'wood'), 'teak': ('a98359', 'wood'),
    'tar': ('353839', 'leather'), 'rope': ('c4a176', 'rope'), 'line': ('786043', 'rope'),
    'gilt': ('d8a546', 'bronze'), 'bronze': ('ac8145', 'bronze'), 'iron': ('525964', 'armour'),
    'slate': ('394c59', 'armour'), 'cream': ('e6cf9b', 'cloth'), 'wine': ('833f35', 'cloth'),
    'amber': ('ebb75d','amber'), 'silver': ('b3caca','armour'), 'coal': ('61342e','stone'),
}
OPEN = (False, False)


def paint(mesh):
    for tag, (name, _) in PAINT.items():
        values = [int(name[i:i+2],16)/255 for i in (0,2,4)]
        linear = [(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4) for v in values]
        mesh.palette[tag] = make_pbr_material('SHIP_' + tag, (*linear,1))


def finish(mesh, rig):
    model = next(o for o in rig.children if o.type == 'MESH')
    finish_pbr(model, ['team' if tag == 'team' else PAINT[tag][1] for tag in mesh.face_materials])


def sheet(b, rows, tag):
    # Uniform winding also works for concave, open cloth sheets and inner bulwarks.
    mesh = b.mesh
    start = len(mesh.vertices)
    count = len(rows[0])
    points = [Vector(p) for row in rows for p in row]
    mesh.vertices.extend(points)
    mesh.groups.setdefault(b.bone, []).extend(range(start,start+len(points)))
    for j in range(len(rows)-1):
        for i in range(count-1):
            a = start+j*count+i
            mesh.faces.append((a,a+1,a+1+count,a+count))
            mesh.face_materials.append(tag)


def beam(b, a, c, r, tag, r2=None, sides=6):
    b.rod(a,c,r,r if r2 is None else r2,tag,sides)


def rope(b, a, c, r=.008, sag=0, tag='line'):
    a,c = Vector(a),Vector(c)
    middle = (a+c)*.5
    middle.z -= sag
    for p,q in ((a,middle),(middle,c)):
        b.rod(p,q,r,r,tag,4,OPEN)


def box(b,x,y,z,w,d,h,tag):
    b.plate([(x-w/2,y-d/2,z+h/2),(x+w/2,y-d/2,z+h/2),
             (x+w/2,y+d/2,z+h/2),(x-w/2,y+d/2,z+h/2)],(0,0,h),tag)


def ring(b,x,y,z,r,thickness,tag,n=12):
    loops=[]
    for i in range(n+1):
        a=2*pi*i/n
        loops.append([(x+(r+dr)*cos(a),y+(r+dr)*sin(a),z+dz)
                      for dr,dz in ((thickness,0),(0,thickness),(-thickness,0),(0,-thickness))])
    b.sections(loops,tag,OPEN)


def keg(b,x,y,z,r,h,basket=False):
    levels = ((0,.75),(.12,.88),(.55,1),(.88,.93),(1,.86))
    b.loft([(x,y,z+h*t,r*s,r*s) for t,s in levels], 'honey' if basket else 'strake', 12)
    for t,s in ((.14,.90),(.73,.98),(.94,.93)):
        ring(b,x,y,z+h*t,r*s,.010,'rope' if basket else 'iron')
    if basket:
        for i in range(8):
            a=i*pi/4
            rope(b,(x+r*.80*cos(a),y+r*.80*sin(a),z+.02),(x+r*.90*cos(a),y+r*.90*sin(a),z+h),.008,tag='line')
    else:
        b.loft([(x,y,z+h,r*.8,r*.8),(x,y,z+h+.008,r*.78,r*.78)],'deck',12)


class Hull:
    """Raised stems, a curved sheer and individually coloured horizontal strakes."""
    def __init__(self, b, halfbeam, depth, stern=.18, plated=False, open_boat=False):
        self.b, self.halfbeam, self.depth, self.stern = b, halfbeam, depth, stern
        stations = [-1,-.91,-.73,-.49,-.23,0,.27,.52,.76,.92,1]
        levels = ((.00,.11),(.17,.51),(.36,.78),(.58,.93),(.77,1),(.94,.996),(1,.98))
        def point(y,t,scale,side):
            w,z = self.width(y),self.sheer(y)
            rocker=.07*abs(y)**2.5
            return (side*w*scale,y,rocker+(z-rocker)*t)
        for side in (-1,1):
            for k,((t0,w0),(t1,w1)) in enumerate(zip(levels,levels[1:])):
                color = ('keel','strake','wale','honey','strake','gilt')[k]
                if plated and k in (1,2,3): color = ('iron','slate','iron')[k-1]
                rows=[[point(y,t,w,side) for y in stations] for t,w in ((t0,w0),(t1,w1))]
                sheet(b,rows if side<0 else rows[::-1],color)
                if k in (1,3,5):
                    for a,c in zip(rows[1],rows[1][1:]): beam(b,a,c,.010 if k<5 else .016,'bronze' if plated else 'wale',sides=4)
            # Inner face of the gunwale; the recessed deck leaves daylight around the thwarts.
            rows=[[point(y,1,.98,side) for y in stations],
                  [(side*self.width(y)*.89,y,self.floor(y,open_boat)) for y in stations]]
            sheet(b,rows if side<0 else rows[::-1],'strake')
        for y in (-1,1):
            outline=[point(y,t,w,-1) for t,w in levels]+[point(y,t,w,1) for t,w in reversed(levels)]
            b.plate(outline,(0,.017,0),'wale')
        sheet(b,[[point(y,0,.11,s) for y in stations] for s in (-1,1)],'keel')
        for i in range(6):
            lo,hi=-.895+i*.30,-.895+(i+1)*.30-.010
            sheet(b,[[(u*self.width(y),y,self.floor(y,open_boat)) for u in (lo,hi)] for y in stations],
                  'deck' if i%3 else 'teak')
        for y in (-1,1):
            beam(b,(0,y*.94,.055),(0,y*1.025,self.sheer(y)+.07),.041,'honey',.029)

    def width(self,y):
        # A fine forefoot and a fuller, independent transom. All fittings use the same mould.
        fore=.045 if y<0 else self.stern
        return self.halfbeam*(fore+(1-fore)*max(0,1-abs(y)**2.45)**.72)

    def sheer(self,y):
        return self.depth + abs(y)**3*(.18 if y<0 else .16)

    def floor(self,y,open_boat=False):
        return self.sheer(y)-(.145 if open_boat else .055)


def pennant(b,y,z,length):
    beam(b,(0,y,z-.12),(0,y,z+.04),.015,'gilt',.011)
    sheet(b,[[(.01,y,z+.018),(.045,y+length*.5,z-.015),(.004,y+length,z-.055)],
             [(.01,y,z-.090),(.045,y+length*.5,z-.088),(.004,y+length,z-.064)]],'team')


def mast(mesh, name, y, bottom, top, anchor, radius=.028):
    b=mesh.brush('Hull')
    beam(b,(0,y,bottom),(0,y,top+.025),radius,'honey',radius*.55,8)
    for z in (bottom+.045,top-.035):
        b.loft([(0,y,z,radius*1.22,radius*1.22),(0,y,z+.022,radius*1.22,radius*1.22)],'rope',8)
    for s in (-1,1): rope(b,(0,y,top-.04),(s*anchor,y+.19,bottom+.02),.009)
    mesh.bone(name,(0,y,top),'Hull')
    return mesh.brush(name)


def lateen(mesh,y,foot,peak,reach,turn=.38,emblem=False):
    b=mast(mesh,'Lateen',y,foot,peak,.31)
    def p(u,v):
        t=u*(1-v*.98)
        return (turn*t+.10*sin(pi*u)*sin(pi*v),y+reach*t,foot+.10+(peak-foot-.10)*v+.11*t)
    sheet(b,[[p(i/8,j/5) for i in range(9)] for j in range(6)],'team')
    for a,c in ((p(0,1),p(1,0)),(p(0,0),p(1,0))):
        beam(b,a,c,.014,'honey',.010,6)
    for i in range(6):
        a,c=p(i/6,0),p((i+1)/6,0)
        rope(b,a,c,.007,tag='rope')
    if emblem:
        pts=[p(u,v) for u,v in ((.37,.48),(.62,.40),(.50,.29),(.27,.37))]
        b.plate([(x+.012,yy,z) for x,yy,z in pts],(.008,0,0),'cream')


def square_sail(mesh,name,y,foot,peak,width,height,emblem=False,angle=.18,topsail=0):
    b=mast(mesh,name,y,foot,peak,width*.40,.038)
    def p(u,v):
        w=width*(1-.13*(1-v)**2)
        x=u*w/2
        return (x,y+x*angle-.025-.15*(1-u*u)*sin(pi*v)-.055*(1-u*u)*(1-v),
                peak-height*(1-v)-.065*(1-u*u)*(1-v))
    sheet(b,[[p(i/4-1,j/6) for i in range(9)] for j in range(7)],'team')
    for u in (-1,1):
        rope(b,p(u,0),p(u,1),.011,tag='rope')
        rope(b,p(u,0),(u*width*.33,y+.14,foot+.035),.008,sag=.025)
    beam(b,p(-1.10,1),p(1.10,1),.022,'honey',.018)
    if emblem:
        # The cog's cream lozenge follows the belly of the sail instead of crossing the folds.
        rows=[]
        for j in range(9):
            v=.25+j*.065
            w=.013+.29*(1-abs(j-4)/4)
            rows.append([(x,yy-.021,z) for x,yy,z in (p(-w,v),p(0,v),p(w,v))])
        sheet(b,rows,'cream')
    if topsail:
        def upper(u,v):
            x=u*width*(.43-.14*v)
            return (x,y+x*angle-.019-.075*(1-u*u)*sin(pi*v),
                    peak+.067+topsail*v+.035*u*u*(1-v))
        sheet(b,[[upper(i/4-1,k/4) for i in range(9)] for k in range(5)],'team')
        beam(b,upper(-1.08,1),upper(1.08,1),.015,'honey',.012)
        ring(mesh.brush('Hull'),0,y,peak+.054,.059,.010,'gilt',10)
    flag=peak+.17+topsail
    pennant(mesh.brush('Hull'),y,flag,.27)
    beam(mesh.brush('Hull'),(0,y,peak),(0,y,flag),.013,'honey')
