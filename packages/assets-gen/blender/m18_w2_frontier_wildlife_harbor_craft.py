"""Salt-weathered stone, marine joinery and the small fittings seen on both harbor sheets."""
from math import cos, pi, sin, tau

from mathutils import Vector
from royal_masonry import spun


HARBOR_PAINT = {
    'brick': ('a86447','masonry'), 'redbrick': ('925139','masonry'),
    'marl': ('caba9e','masonry'), 'chalkstone': ('e4d3ad','stone'),
    'sandblock': ('bc9e79','masonry'), 'saltrock': ('978f7a','granite'),
    'wrack': ('696d52','granite'), 'wetsill': ('6b695a','granite'),
    'slatejade': ('667e78','shingle'), 'slatebluegray': ('4d6569','shingle'),
    'slatelichen': ('838673','shingle'), 'slatepale': ('788a89','shingle'),
    'patina': ('57877d','gilt_bronze'), 'oldcopper': ('73958a','gilt_bronze'),
    'hammered': ('ac7b42','gilt_bronze'), 'sootmetal': ('4a4942','cast_iron'),
    'fir': ('a17b55','wood'), 'elm': ('b98f61','wood'),
    'sawn': ('cca473','endgrain'), 'wetbeam': ('5e503c','bark'),
    'hemp': ('bd9b66','rope'), 'darkhemp': ('96805a','rope'),
    'limewash': ('d0c2a8','plaster'), 'creamcloth': ('d7c6a2','cloth'),
}
STONES = ('sandblock', 'salt', 'marl', 'ocher', 'sandstone')
PLANKS = ('fir', 'washed', 'lumber', 'elm', 'fir')
SLATES = ('slatejade', 'slatebluegray', 'slatejade', 'slatelichen', 'slatepale')


def dressed_front(g, x, y, z, width, height, depth, color, chip=.009):
    """Project a chipped front face a few millimeters from its mortar bed."""
    w, c = width*.5, min(chip, width*.12, height*.12)
    outline = [(-w+c,0),(w-c,0),(w,c),(w,height-c),(w-c,height),
               (-w+c,height),(-w,height-c),(-w,c)]
    # The rear is set in solid mortar. Only the dressed face and its sloping reveal
    # catch light; a duplicate back and hidden side walls would just spend triangles.
    points=[(x+a*(1-inset),y+dy,z+b*(1-inset)+height*.5*inset) for dy,inset in
            ((0,.045),(depth,0)) for a,b in outline]
    g.solid(points,[tuple(range(8))]+[(j,(j+1)%8,(j+1)%8+8,j+8) for j in range(8)],color)


def iron_eye(g, x, y, z, radius, wire, tag, upright=False, sides=20):
    verts = len(g.verts)
    for i in range(sides):
        a = tau*i/sides
        for j in range(6):
            b = tau*j/6
            r = radius+wire*cos(b)
            v, w = r*sin(a), wire*sin(b)
            g.verts.append(Vector((x+r*cos(a),y+(-w if upright else v),z+(v if upright else w))))
    for i in range(sides):
        for j in range(6):
            g.faces.append(tuple(verts+(k%sides)*6+l%6 for k,l in
                                 ((i,j),(i+1,j),(i+1,j+1),(i,j+1))))
            g.materials.append(tag)


def cord(g, points, width, color='hemp', sides=6):
    pts = [Vector(p) for p in points]
    loops = []
    for i,p in enumerate(pts):
        d = (pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]).normalized()
        up = Vector((0,0,1)) if abs(d.z)<.94 else Vector((0,1,0))
        u = d.cross(up).normalized()
        v = d.cross(u)
        loops.append([p+(u*cos(tau*j/sides)+v*sin(tau*j/sides))*width*.5 for j in range(sides)])
    # Continuous swept rope can be concave. Its winding follows the local tangent.
    start = len(g.verts)
    g.verts.extend(v for loop in loops for v in loop)
    for i in range(len(loops)-1):
        for j in range(sides):
            k = (j+1)%sides
            g.faces.append(tuple(start+t*sides+s for t,s in ((i,j),(i,k),(i+1,k),(i+1,j))))
            g.materials.append(color)


def lantern(g, x, y, top, scale=1):
    profile = [(-.145,.024),(-.137,.047),(-.123,.048),(-.047,.044),
               (-.039,.054),(-.014,.026),(-.009,.012)]
    spun(g,x,y,[(top+h*scale,r*scale) for h,r in profile],6,
         ['hammered','sootmetal','glasshoney','sootmetal','hammered','sootmetal'],pi/6)
    for j in range(6):
        a = tau*j/6+pi/6
        xx,yy = x+.046*scale*cos(a),y+.046*scale*sin(a)
        g.stick((xx,yy,top-.132*scale),(xx,yy,top-.042*scale),.006*scale,'sootmetal')
    iron_eye(g,x,y,top,.012*scale,.0035*scale,'sootmetal',True,12)


def cask(g, x, y, z, r, h):
    profile = ((0,.84),(.08,.90),(.32,.99),(.56,1),(.80,.95),(.96,.86),(1,.84))
    for i in range(16):
        a,b = tau*(i+.027)/16,tau*(i+.973)/16
        loops=[]
        for t,rr in profile:
            loops.append([(x+r*s*cos(k),y+r*s*sin(k),z+t*h) for k,s in
                          ((a,rr),(b,rr),(b,rr-.08),(a,rr-.08))])
        g.rings(loops,PLANKS[(i*3)%len(PLANKS)])
    for t,rr in ((.12,.936),(.43,1.015),(.82,.951)):
        spun(g,x,y,[(z+h*t,r*rr),(z+h*(t+.022),r*(rr+.015)),(z+h*(t+.064),r*rr)],
             16,['sootmetal','iron'])
    g.pillar(x,y,z+h*.969,r*.768,r*.768,h*.025,'sawn',16)
    for i in (-.46,-.09,.28):
        d=r*(.768**2-i**2)**.5
        g.box(x+i*r,y,z+h*.992,r*.018,2*d,h*.008,'wetbeam')


def cargo(g,x,y,z,w,d,h):
    g.bevel_box(x,y,z,w,d,h,'fir',.008)
    for sx in (-1,1):
        for sy in (-1,1):
            g.box(x+sx*(w*.5-.012),y+sy*(d*.5-.012),z,.035,.035,h,'elm')
    for sy in (-1,1):
        yy=y+sy*d*.50
        for k in (.04,.91):
            g.box(x,yy,z+h*k,w+.009,.022,.026,'sawn')
        g.stick((x-w*.44,yy,z+h*.13),(x+w*.44,yy,z+h*.87),.025,'elm')
    for j in range(5):
        g.box(x+w*(j-2)/5,y,z+h,w*.193,d,.014,PLANKS[j])
