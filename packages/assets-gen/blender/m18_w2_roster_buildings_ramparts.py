"""The rune grove and the three successive courts of the Theodosian gate fortress."""

from math import cos, pi, sin, sqrt, tau
from random import Random

from mathutils import Vector
from building_craft import Joinery
from royal_masonry import place


PAINT = {
    'rune_gneiss': ('75776b','granite'), 'rune_lichen': ('a5a076','granite'),
    'rune_shadow': ('5b605b','granite'), 'rune_ochre': ('e6ad62','stone'),
    'ash_bark': ('775238','bark'), 'ash_ridges': ('9a7652','bark'),
    'crown_shade': ('687139','bark'), 'crown_olive': ('949442','bark'),
    'crown_amber': ('c6a243','bark'), 'crown_gold': ('d7ae50','bark'),
    'imperial_lime': ('dbcaa4','stone'), 'imperial_buff': ('c8b391','stone'),
    'imperial_ivory': ('eee0bd','stone'), 'imperial_joint': ('9b8975','masonry'),
    'brick_ribbon': ('ae523d','masonry'), 'brick_lit': ('c46a49','masonry'),
    'arch_shadow': ('443c36','stone'), 'gate_oak': ('886449','wood'),
    'cross_gold': ('ecc275','gilt_bronze'), 'court_paver': ('bcad94','stone'),
}


def twisted_limb(g, path, radii, sides, phase=0):
    """Sweep a fluted, tapering cross-section along the actual branch axis."""
    loops = []
    points = list(map(Vector, path))
    for k, (p, radius) in enumerate(zip(points, radii)):
        tangent = (points[min(k+1, len(points)-1)] - points[max(k-1, 0)]).normalized()
        axis = tangent.cross(Vector((0,1,0))).normalized()
        other = tangent.cross(axis)
        row = []
        for j in range(sides):
            a = tau*j/sides + phase + k*.16
            r = radius*(1 + .13*cos(j*pi+k*.35) + .055*sin(j*3.4))
            row.append(p + (axis*cos(a)+other*sin(a))*r)
        loops.append(row)
    bands = ['ash_ridges' if (j+1)%7 == 0 else 'ash_bark'
             for _ in range(len(loops)-1) for j in range(sides)]
    g.rings(loops, ['ash_bark', *bands, 'ash_bark'])


def foliage(g, tip, angle, rng):
    """Three sprays of folded leaves resolve into a scalloped crown from game height."""
    for k in range(3):
        a = angle + (k-1)*.97 + rng.uniform(-.25,.25)
        outward = Vector((cos(a),sin(a),rng.uniform(.55,1.0)))
        end = tip + outward * rng.uniform(.07,.12)
        g.stick(tip, end, .009, 'ash_ridges', .002, n=5)
        for j in range(8):
            t = .22 + .78*((j+.5)/8)
            d = a + (-1 if j%2 else 1)*(1.14-t*.4) + rng.uniform(-.28,.28)
            length = rng.uniform(.041,.072)
            base = tip.lerp(end,t)
            axis = Vector((cos(d),sin(d),rng.uniform(-.55,.68)))*length
            side = Vector((-sin(d),cos(d),rng.uniform(-.45,.45)))*length*.31
            mid = base+axis*.48
            points = [base,mid+side,base+axis,mid-side,mid+Vector((0,0,length*.14))]
            color = rng.choices(('crown_shade','crown_olive','crown_amber','crown_gold'), (2,4,3,1))[0]
            g.solid(points,[(0,1,4),(1,2,4),(2,3,4),(3,0,4),(3,2,1,0)],color)


def ash_tree(g):
    rng = Random(18187)
    origin = Vector((0,.04,.16))
    for j in range(10):
        a = tau*j/10
        end = Vector((.49*cos(a+.15), .04+.49*sin(a+.15), .14))
        twisted_limb(g,[origin+Vector((.06*cos(a-.4),.06*sin(a-.4),.27)),
                        origin+Vector((.17*cos(a),.17*sin(a),.075)),end],
                     [.082,.064,.009],8,a)
    path = [(0,.04,.14),(-.058,.018,.33),(-.065,.06,.49),(.02,.082,.69),
            (.042,.09,.88),(-.036,.105,1.04),(.012,.10,1.20)]
    twisted_limb(g,path,[.18,.145,.132,.126,.115,.087,.067],14)
    for k in range(3):
        ridges=[]
        for j,(center,r) in enumerate(zip(path,(.135,.113,.097,.093,.08,.065,.037))):
            a=tau*k/3+.51*j
            ridges.append(Vector(center)+Vector((r*cos(a),r*sin(a),0)))
        twisted_limb(g,ridges,[.042,.035,.033,.027,.022,.016,.009],6,k*.62)
    for i in range(9):
        a = i*2.39996
        start = Vector(path[3+i%3])
        reach = .50+.25*(1-(i%3)*.38)
        up = .19+.10*(i%3)
        def bud(r, h, da=0):
            return start+Vector((r*cos(a+da),r*sin(a+da),h))
        elbow, shoulder, fork = bud(.14,up*.57,-.25), bud(reach*.56,up*.81), bud(reach*.75,up*1.21,.10)
        twisted_limb(g,[start,elbow,shoulder,fork],[.086,.063,.044,.026],9,a)
        for j in range(3):
            b = a+(j-1)*.75
            start2 = shoulder.lerp(fork,(j+1)/4)
            rise = rng.uniform(.10,.19)
            knuckle = start2+Vector((.12*cos(b-.17),.12*sin(b-.17),rise*.44))
            twig = knuckle+Vector((.09*cos(b+.1),.09*sin(b+.1),rise*.56))
            twisted_limb(g,[start2,knuckle,twig],[.032,.02,.008],7)
            for s in range(4):
                d = b+(s-1.5)*1.15
                tip = twig+Vector((.085*cos(d),.085*sin(d),rng.uniform(.025,.092)))
                g.stick(twig,tip,.012,'ash_bark',.004,n=5)
                foliage(g,tip,d,rng)


def sector_paver(g, a, b, r0, r1, bottom, top, color):
    outline = [(r*cos(t),r*sin(t)) for r,t in ((r0,a),(r1,a),(r1,b),(r0,b))]
    loops = []
    for z,scale in ((bottom,.96),(bottom+.012,1),(top-.009,1),(top,.94)):
        x = sum(v[0] for v in outline)/4
        y = sum(v[1] for v in outline)/4
        loops.append([(x+(u-x)*scale,y+(v-y)*scale,z) for u,v in outline])
    g.rings(loops,color)


def rune_stone(g, k, h):
    """Flatten the carved face; the summit and back break into asymmetric chips."""
    outline = [(-.085,-.064),(.082,-.064),(.124,-.03),(.117,.047),
               (.064,.086),(-.082,.073),(-.126,.023),(-.119,-.035)]
    loops = []
    for z, sx, sy, dx in ((0,1,1,0),(.11,1.04,1.04,0),(h*.65,.91,1,0),
                          (h*.87,.72,.76,.012),(h,.26,.43,.023)):
        loops.append([(x*sx+dx, y*sy,z+(.012*sin(i*1.91+k) if z==h else 0))
                      for i,(x,y) in enumerate(outline)])
    colors = ['rune_gneiss']
    for j in range(4):
        colors += [('rune_lichen' if (j==3 or j==0) and (k+i)%4==0 else
                    'rune_shadow' if i in (3,6) else 'rune_gneiss') for i in range(8)]
    g.rings(loops,colors+['rune_lichen'])
    # Double interlace, cut on the front and back faces. A forked sun or a spear caps each stone.
    for side,y in ((1,-.068),(-1,.084)):
        for mirror in (-1,1):
            offset = len(g.verts)
            for i in range(13):
                t=i/12
                x=mirror*.047*sin(t*2.65*pi+.2)
                z=.085+t*h*.41
                dx=mirror*.047*2.65*pi*cos(t*2.65*pi+.2)
                v=Vector((h*.41,0,-dx)).normalized()*.0054
                p=Vector((x,y,z))
                g.verts.extend((p-v,p+v))
                if i:
                    a=offset+2*i-2
                    face=(a,a+1,a+3,a+2)
                    g.faces.append(face if side==1 else face[::-1])
                    g.materials.append('rune_ochre')
        center = Vector((.009,y,h*.66))
        for j in range(6):
            a = tau*j/6+k%2*pi/6
            v = Vector((.052*cos(a),0,.069*sin(a)))
            g.stick(center,center+v,.009,'rune_ochre')
            if j%2==0:
                g.stick(center+v*.61,center+v*.77+Vector((.012*side,0,.009)),.007,'rune_ochre')


def standard(g,x,y,z,w,h):
    g.stick((x-w*.66,y,z+.009),(x+w*.66,y,z+.009),w*.078,'cross_gold',n=8)
    def fabric(u,v):
        return (x+u*w, y-.016*cos(u*2*pi+v)*sin(v*pi*.91),
                z-v*h+.11*h*abs(u*2)*v**4)
    for i in range(6):
        a,b=i/6-.5,(i+1)/6-.5
        for j in range(4):
            c,d=j/4,(j+1)/4
            p=[fabric(a,c),fabric(b,c),fabric(b,d),fabric(a,d)]
            g.rings([p,[(u,v-.004,t) for u,v,t in p]],'team')
    for a,b,c,d in ((0,.18,0,.49),(-.23,.28,.23,.28),(-.41,.70,0,.57),(0,.57,.41,.70),
                    (-.41,.79,0,.66),(0,.66,.41,.79)):
        p,q = (Vector(fabric(u,v))-Vector((0,.009,0)) for u,v in ((a,b),(c,d)))
        g.stick(p,q,w*.057,'cross_gold',n=4)


def runestone_circle(g):
    for r0,r1,n in ((.032,.29,12),(.29,.49,19),(.49,.70,24),(.70,.909,30)):
        for k in range(n):
            a = tau*(k+.31*(n%3))/n
            color = ('rune_gneiss','rune_lichen','court_paver','rune_gneiss')[(k*7+n)%4]
            sector_paver(g,a+.002,a+tau/n-.002,r0+.002,r1-.002,.005,.125+.004*sin(k*2.1),color)
    for k in range(3):
        g.bevel_box(0,-.948+k*.048,.003,.46-k*.014,.145,(k+1)*.04,'rune_gneiss',.012)
    for i in range(9):
        a = (i+1)*tau/10
        part = Joinery()
        rune_stone(part,i,.52+.12*(1-cos(a))+.05*sin(i*2.2))
        place(g,part,.76*sin(a),-.76*cos(a),.102,a)
    for sign in (-1,1):
        x = sign*.282
        g.stick((x,-.68,.12),(x,-.68,.638),.026,'ash_bark',n=7)
        standard(g,x,-.694,.61,.119,.294)
    ash_tree(g)


def face_block(g,x,y,z,w,h,color,relief=.012):
    """A dressed stone's visible face and chamfer, mounted on its mortar bed."""
    front=[(x-w/2,y,z),(x+w/2,y,z),(x+w/2,y,z+h),(x-w/2,y,z+h)]
    e = min(.009,w*.09,h*.12)
    cap=[(x-w/2+e,y-relief,z+e),(x+w/2-e,y-relief,z+e),
         (x+w/2-e,y-relief,z+h-e),(x-w/2+e,y-relief,z+h-e)]
    g.solid(front+cap,[(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],color)


def courses(g,w,h,y,z0=0,gate=None):
    rows=round(h/.127)
    for j in range(rows):
        z=z0+h*j/rows
        band = j%5==2
        cuts = [-w/2]
        n=max(2,round(w/(.18 if band else .25)))
        cuts.extend(-w/2+w*(k+(.5 if j%2 else 0))/n for k in range(0 if j%2 else 1,n))
        cuts.append(w/2)
        for i,(left,right) in enumerate(zip(cuts,cuts[1:])):
            zc=z+h/rows*.5
            if gate:
                radius,spring=gate
                nearest=max(left,-right,0)
                if nearest<radius and zc < spring+sqrt(max(0,radius**2-nearest**2))+.04:
                    continue
            color=(('brick_ribbon','brick_ribbon','brick_lit') if band else
                   ('imperial_lime','imperial_buff','imperial_lime','imperial_ivory'))
            face_block(g,(left+right)/2,y,z+.002,right-left-.005,h/rows-.004,
                       color[(j*7+i*3)%len(color)])


def crenels(g,w,y,z):
    n=max(2,round(w/.22))
    for i in range(n):
        x=(i+.5)*w/n-w*.5
        g.bevel_box(x,y,z,w/n*.59,.109,.138,'imperial_lime',.012)
        g.box(x,y,z+.119,w/n*.64,.12,.032,'imperial_ivory')


def arc_frame(g,x,y,z,r,spring,band,depth,small=False):
    n=7 if small else 13
    for s in (-1,1):
        g.box(x+s*(r+band/2),y+depth*.5,z,band,depth,spring,'imperial_buff')
    for j in range(n):
        a,b=pi*j/n+.006,pi*(j+1)/n-.006
        shape=[(x+radius*cos(t),z+spring+radius*sin(t))
               for radius,t in ((r,a),(r+band,a),(r+band,b),(r,b))]
        g.front(shape,y,depth,'brick_ribbon' if small and j%2==0 else 'imperial_ivory')


def slit(g,x,y,z):
    g.front([(x-.025,z),(x+.025,z),(x+.025,z+.098),(x,z+.133),(x-.025,z+.098)],y-.014,.013,'arch_shadow')
    arc_frame(g,x,y-.030,z,.026,.100,.016,.020,True)
    g.box(x,y-.024,z-.012,.094,.046,.019,'imperial_ivory')


def tower(g,x,y,z,w,h,show_banner=False):
    g.box(x,y,z,w-.012,w-.012,h,'imperial_joint')
    for j in range(4):
        face=Joinery()
        courses(face,w,h,-w/2)
        crenels(face,w-.085,-w/2+.033,h+.04)
        for level in ([.43,.79] if h>1.5 else [.62]):
            for u in (-.24,.24):
                slit(face,w*u,-w/2-.014,h*level)
        if show_banner and j in (0,1):
            standard(face,0,-w*.5-.045,h-.090,w*.36,h*.54)
        place(g,face,x,y,z,j*pi/2)
    g.bevel_box(x,y,z+h-.027,w+.061,w+.061,.088,'imperial_ivory',.012)
    g.box(x,y,z+h+.055,w-.13,w-.13,.018,'court_paver')


def gate_leaf(g,x,y,z,r,spring):
    for k in range(12):
        a,b=x-r+2*r*k/12,x-r+2*r*(k+1)/12
        top=lambda u: z+spring+sqrt(max(0,r*r-(u-x)**2))
        g.front([(a+.001,z),(b-.001,z),(b-.001,top(b)),(a+.001,top(a))],
                y+.076,.018,'gate_oak' if k%3 else 'ash_bark')
    for t in (.21,.65):
        for s in (-1,1):
            g.box(x+s*r*.51,y+.069,z+spring*t,r*.89,.034,.026,'iron')


def gate_wall(g,y,z,w,h,r):
    d=.19
    spring=h*.40
    g.box(-(w/2+r)/2,y,z,w/2-r,d,h,'imperial_joint')
    g.box( (w/2+r)/2,y,z,w/2-r,d,h,'imperial_joint')
    for j in range(12):
        a,b=pi*j/12,pi*(j+1)/12
        x0,x1=r*cos(a),r*cos(b)
        g.front([(x1,z+spring+r*sin(b)),(x0,z+spring+r*sin(a)),(x0,z+h),(x1,z+h)],
                y-d/2,d,'imperial_joint')
    panel=Joinery()
    courses(panel,w,h,0,gate=(r,spring))
    place(g,panel,0,y-d/2-.004,z)
    place(g,panel,0,y+d/2+.004,z,pi)
    gate_leaf(g,0,y-d/2,z,r,spring)
    arc_frame(g,0,y-d/2-.037,z,r,spring,.064,.071)
    rear=Joinery()
    arc_frame(rear,0,-.036,0,r,spring,.064,.071)
    place(g,rear,0,y+d/2,z,pi)
    for sign in (-1,1):
        slit(g,sign*w*.35,y-d/2-.014,z+h*.49)
    g.box(0,y,z+h-.021,w+.012,d+.06,.061,'imperial_ivory')
    crenels(g,w,y-.035,z+h+.04)


def theodosian_bastion(g):
    # Three inhabited gate courts unite at the flank stairs, leaving both courtyards open.
    g.bevel_box(0,0,0,2.79,2.74,.113,'imperial_buff',.036)
    for rank,(y,z,h,w) in enumerate(((-1.093,.095,.85,.46),(-.12,.355,1.14,.50),
                                      (1.03,.62,1.85,.60))):
        for s in (-1,1):
            tower(g,s*1.11,y,.091,w,h+z-.091,rank==2)
        gate_wall(g,y,z,2.00,h*(.72 if rank==2 else .83),(.252,.279,.309)[rank])
        if rank:
            g.box(0,y,.088,2.00,.20,z-.087,'imperial_joint')
            sill=Joinery()
            courses(sill,2.00,z-.088,0)
            place(g,sill,0,y+.102,.088,pi)
            place(g,sill,0,y-.102,.088)
        if rank==2:
            continue
        length=(.973,1.15)[rank]
        yard_mid=y+length/2
        g.box(0,yard_mid,.047,2.49,length,z-.047,'imperial_joint')
        for row in range(5):
            count=9
            for i in range(count):
                g.bevel_box((i-(count-1)/2)*.233,y+(row+.5)*length/5,z-.006,
                            .228,length/5-.005,.025,'court_paver' if (i+row)%3 else 'imperial_buff',.008)
        for s in (-1,1):
            for j in range(8):
                g.box(s*.822,y+length*.59+(j+.5)*length*.41/8,z,.235,length*.41/8+.003,
                      .274*(j+1)/8,'imperial_lime')
            flank=Joinery()
            wall_h=h*.66
            if rank:
                courses(flank,length,z-.05,-.10,.05-z)
            flank.box(0,0,0,length,.19,wall_h,'imperial_joint')
            courses(flank,length,wall_h,-.098)
            crenels(flank,length,-.026,wall_h+.012)
            place(g,flank,s*1.15,yard_mid,z,s*pi/2)
