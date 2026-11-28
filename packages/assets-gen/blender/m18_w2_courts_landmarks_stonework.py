"""Masonry, folded roof coverings and engraved metalwork shared by the imperial landmarks."""

from math import ceil, cos, pi, sin, tau
from mathutils import Vector
from building_craft import Joinery
from royal_masonry import clipped, place, spun


PAINT = {
    'travertine': ('d9c4a0','stone'), 'pale_cut': ('e6d5b8','marble'),
    'honey_cut': ('c5ae89','masonry'), 'lime': ('b8a68b','masonry'),
    'basalt': ('56585b','granite'), 'basaltlit': ('696a69','granite'),
    'antique': ('c49f5b','gilt_bronze'), 'gilt': ('e3ba65','gilt_bronze'),
    'giltlit': ('f4d897','gold'), 'giltshade': ('ad8649','bronze'),
    'gildedpan': ('c99d54','gilt_bronze'), 'greenlead': ('71968a','bronze'),
    'exchange_red': ('a45c41','shingle'), 'exchange_tile': ('b87350','shingle'),
    'exchange_warm': ('a86b51','shingle'), 'azure_slate': ('49515d','shingle'),
    'slate_light': ('5c6370','shingle'), 'slate_dusk': ('464f5d','shingle'),
    'ochre_render': ('bc9061','plaster'), 'marble_red': ('9a6557','porphyry'),
    'marble_black': ('435356','marble'), 'glazing': ('705945','windowlight'),
}
LIMESTONE = ('travertine','honey_cut','travertine','pale_cut','travertine')


def ashlar(g, x, y, z, width, height, rows, columns, tones=LIMESTONE, yaw=0):
    """Running bond with mitred corners, a shallow bevel and open mortar joints."""
    section=Joinery()
    for j in range(rows):
        cuts=sorted({0,1}|{(k+.5*(j%2))/columns for k in range(columns+1)
                            if 0<(k+.5*(j%2))/columns<1})
        for k,(a,b) in enumerate(zip(cuts,cuts[1:])):
            l,r=(a-.5)*width+.002,(b-.5)*width-.002
            low,high=j*height/rows+.002,(j+1)*height/rows-.002
            cut=min(.014,(r-l)*.10,(high-low)*.10)
            contour=[(l+cut,low),(r-cut,low),(r,low+cut),(r,high-cut),
                     (r-cut,high),(l+cut,high),(l,high-cut),(l,low+cut)]
            cx,cz=(l+r)/2,(low+high)/2
            depth=.012+.003*cos(8*j+13*k)
            pts=[(u,0,v) for u,v in contour]+[(cx+(u-cx)*.96,-depth,cz+(v-cz)*.91) for u,v in contour]
            faces=[tuple(range(8,16))]+[(q,(q+1)%8,(q+1)%8+8,q+8) for q in range(8)]
            section.solid(pts,faces,tones[(j*11+k*17+k*j)%len(tones)])
    place(g,section,x,y,z,yaw)


def tube(g, points, radius, mat, sides=6, close=False):
    """Sweep a narrow moulding around a carved scroll, globe or roof joint."""
    path=[Vector(p) for p in points]
    rings=[]
    for i,p in enumerate(path):
        tangent=(path[(i+1)%len(path)]-path[i-1] if close else
                 path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
        if i==0:
            ref=Vector((0,0,1)) if abs(tangent.z)<.92 else Vector((0,1,0))
            normal=tangent.cross(ref).normalized()
        else:
            normal=(normal-tangent*normal.dot(tangent)).normalized()
        bitangent=tangent.cross(normal)
        rings.append([p+radius*(normal*cos(j*tau/sides)+bitangent*sin(j*tau/sides)) for j in range(sides)])
    count=len(rings)
    offset=len(g.verts)
    g.verts.extend(v for ring in rings for v in ring)
    for i in range(count if close else count-1):
        for j in range(sides):
            g.faces.append(tuple(offset+row*sides+col for row,col in (
                (i,j),(i,(j+1)%sides),((i+1)%count,(j+1)%sides),((i+1)%count,j))))
            g.materials.append(mat)


def sun(g,x,y,z,r):
    for i in range(16):
        a=i*tau/16
        far=r*(1 if i%2==0 else .76)
        g.front([(x+.42*r*cos(a-.18),z+.42*r*sin(a-.18)),
                 (x+far*cos(a),z+far*sin(a)),
                 (x+.42*r*cos(a+.18),z+.42*r*sin(a+.18))],y,.008,'gilt')
    g.stick((x,y-.010,z),(x,y+.006,z),r*.83,'giltlit',n=24)


def hip(g,x,y,z,w,d,rise,rows,cols,tiles):
    """Four tiled hips. Successive courses overlap and roll over the eave."""
    # Orient the roof along its longer axis to leave a real ridge.
    if d>w:
        roof=Joinery()
        hip(roof,0,0,z,d,w,rise,rows,cols,tiles)
        place(g,roof,x,y,yaw=pi/2)
        return
    ridge=max(w*.04,(w-d)*.50)
    corners=[(-w/2,-d/2),(w/2,-d/2),(w/2,d/2),(-w/2,d/2)]
    ridge_ends=[(-ridge,0),(ridge,0),(ridge,0),(-ridge,0)]
    for side in range(4):
        s=(side+1)%4
        def point(u,t,offset=0):
            ax,ay=corners[side]; bx,by=corners[s]
            cx,cy=ridge_ends[side]; dx,dy=ridge_ends[s]
            return (x+(ax+(bx-ax)*u)*(1-t)+(cx+(dx-cx)*u)*t,
                    y+(ay+(by-ay)*u)*(1-t)+(cy+(dy-cy)*u)*t,
                    z+rise*t+offset)
        g.solid([point(0,0),point(1,0),point(1,1),point(0,1)],
                [(0,1,2)] if side%2 else [(0,1,2,3)],tiles[-1])
        for row in range(rows):
            lo=row/rows; hi=(row+1)/rows
            n=max(2,round(cols*((1-lo)*d/w if side%2 else 1-lo*(1-2*ridge/w))))
            cuts=sorted({0,1}|{(j+.48*(row%2))/n for j in range(n+1) if 0<(j+.48*(row%2))/n<1})
            for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                a+=.001/n; b-=.001/n; m=(a+b)/2
                # A short folded nose is visible, the back of the tile sits in the roof bed.
                pts=[point(u,t,h) for t,h in ((lo,.008),(lo,.022),(min(hi+.008,1),.017))
                     for u in (a,m,b)]
                pts[4]=(pts[4][0],pts[4][1],pts[4][2]+.007)
                pts[7]=(pts[7][0],pts[7][1],pts[7][2]+.005)
                faces=[(0,1,4,3),(1,2,5,4),(3,4,7,6),(4,5,8,7)]
                if side%2 and row==rows-1:
                    faces[-2:]=[(3,4,6),(4,5,6)]
                g.solid(pts,faces,tiles[(j*3+row*7+j*row+side)%len(tiles)])
        g.stick(point(0,0,.012),point(0,1,.014),.033,tiles[1],n=7)
    g.stick((x-ridge,y,z+rise+.024),(x+ridge,y,z+rise+.024),.040,tiles[1],n=8)


def archivolt(g,x,y,z,r,rise,band,pigments,stones=13):
    """Carved wedge stones around a semicircular opening viewed from the street."""
    for i in range(stones):
        a,b=i*pi/stones+.003,(i+1)*pi/stones-.003
        relief=.018 if i!=stones//2 else .034
        def ring(rad,t,front):
            return (x+rad*cos(t),y+front,z+(rise+rad-r)*sin(t))
        pts=[ring(rad,t,depth) for depth,k in ((0,0),(-relief,.003))
             for rad,t in ((r+k,a),(r+band-k,a),(r+band-k,b),(r+k,b))]
        g.solid(pts,[(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],pigments[i%len(pigments)])


def dressed_column(g,x,y,z,h,r):
    rings=[]
    # Broad portico columns carry sixteen flutes; small gallery shafts carry twelve.
    n=24 if r<.06 else 32
    for t,ratio,groove in ((0,1.32,0),(.04,1.32,0),(.07,1.10,0),(.10,.98,.07),
                            (.28,1,.11),(.84,.85,.11),(.87,.92,.06),(.90,1.10,0),
                            (.936,.96,0),(.961,1.2,0),(1,1.30,0)):
        rings.append([(x+r*(ratio-groove*(j%2))*cos(j*tau/n),
                       y+r*(ratio-groove*(j%2))*sin(j*tau/n),z+t*h) for j in range(n)])
    g.rings(rings,'pale_cut')
    clipped(g,x,y,z+h,r*2.92,r*2.75,.051,'pale_cut',r*.17)
    for sign in (-1,1):
        for rear in (-1,1):
            pts=[]
            segments=10 if r<.06 else 16
            for k in range(segments+1):
                t=k/segments; a=sign*(t*tau*1.12-.5*pi)
                rad=r*(.44-.33*t)
                pts.append((x+sign*r*.91+rad*cos(a),y+rear*r*.98,z+.958*h+rad*sin(a)))
            tube(g,pts,min(.009,r*.14),'travertine',5)


def inlaid_walk(g):
    clipped(g,0,0,.067,3.73,3.73,.09,'basalt',.044)
    for row in range(14):
        for col in range(14):
            x=(col-6.5)*.262; y=(row-6.5)*.262
            g.bevel_box(x,y,.153,.261,.261,.023,'travertine' if (col+3*row)%7 else 'honey_cut',.003)


def mould(g,x,y,z,w,d):
    for dz,over,h,stone in ((0,0,.053,'honey_cut'),(.052,.025,.034,'pale_cut'),
                             (.085,.012,.024,'travertine'),(.107,.047,.045,'pale_cut')):
        clipped(g,x,y,z+dz,w+over,d+over,h,stone,.018)
