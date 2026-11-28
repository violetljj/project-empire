"""Early lowland council hall and a single-family, apsidal palm house."""

from math import ceil, cos, pi, sin, tau
from mathutils import Vector
from common_utils import add_socket
from gen_courts import terrace


PAINT = {
    'kalk': ('d6b88e', 'stone'), 'coral': ('e6cc9f', 'stone'), 'marl': ('c2a17c', 'stone'),
    'grout': ('998269', 'masonry'), 'whitewash': ('ebd7b4', 'plaster'),
    'oxide': ('ae5239', 'plaster'), 'rubbed': ('ca6c4a', 'stone'),
    'pole': ('875d3a', 'wood'), 'sapling': ('ba895a', 'wood'), 'fiber': ('c5a169', 'rope'),
    'shadow': ('392d27', 'wood'), 'umber': ('95703e', 'thatch'), 'honey': ('c99854', 'thatch'),
    'maize': ('deb26a', 'thatch'), 'ochre': ('bd8c50', 'thatch'), 'hemp': ('edcb84', 'cloth'),
    'clay': ('ab6146', 'glazed_tile'), 'kiln': ('80452f', 'glazed_tile'), 'team': ('ffffff', 'team'),
}
STONES = ('kalk', 'coral', 'kalk', 'marl', 'coral', 'kalk', 'kalk')
STRAW = ('honey', 'ochre', 'maize', 'honey', 'ochre', 'honey', 'maize', 'honey', 'ochre')


def contour(a, b, r, side, u):
    """One straight or quarter-circle segment of a rounded rectangle, CCW from front."""
    if side == 0:
        return (2*u-1)*(a-r), -b
    if side == 2:
        return a, (2*u-1)*(b-r)
    if side == 4:
        return (1-2*u)*(a-r), b
    if side == 6:
        return -a, (1-2*u)*(b-r)
    k = side//2
    angle = (k-1+u)*pi/2
    return ((1,1,-1,-1)[k]*(a-r)+r*cos(angle),
            (-1,1,1,-1)[k]*(b-r)+r*sin(angle))


def surface(g, rows, material):
    start = len(g.verts)
    cols = len(rows[0])
    g.verts.extend(Vector(p) for row in rows for p in row)
    for i in range(len(rows)-1):
        for j in range(cols-1):
            a = start+i*cols+j
            g.faces.append((a, a+1, a+1+cols, a+cols))
            g.materials.append(material)


def leaf_roof(g, y, z, a, b, h, r, rows, density):
    """Layer palm blades over a dark soffit. Each leaflet creases and splits at its cut end."""
    top_a, top_b = a*.36, b*.075

    def point(side, u, t, lift=0):
        # A slightly bowed pitch gives gathered leaves their weight.
        xx = a+(top_a-a)*t
        yy = b+(top_b-b)*t
        rad = r+(min(r,top_b*.95)-r)*t
        x0, y0 = contour(xx, yy, rad, side, u)
        return x0, y+y0, z+h*(t+.11*t*(1-t))+lift

    segments = (7,7,4,7,7,7,4,7)
    def ring(t, lift):
        return [point(s,i/n,t,lift) for s,n in enumerate(segments) for i in range(n)]
    g.rings([ring(.026,-.043), ring(0,0), ring(.5,-.003), ring(1,0)], 'umber')
    lens = (2*(a-r),r*pi/2,2*(b-r),r*pi/2)*2
    for row in range(rows):
        low, high = row/rows, (row+1)/rows
        for side,length in enumerate(lens):
            n = max(2,ceil(length*density*(1-low*.66)))
            for i in range(n):
                grain = sin((i+1)*32.73 + row*8.21 + side*17.19)
                ridges = []
                for t, amplitude in ((low,1), (low+.35/rows,.73), (high+.012/rows,.12)):
                    vertices = []
                    for j, crease in enumerate((-.001,.022,-.001)):
                        u = (i+j/2)/n
                        tip = (-.006,-.036,.004)[j] + grain*.012
                        tt = t+tip*amplitude*(1/rows)*4
                        vertices.append(point(side,u,tt, h*(.012+amplitude*.014+crease)))
                    ridges.append(vertices)
                # Fold the leading edge back underneath the leaf so the silhouette casts a shadow.
                under = [(x,y0,zz-h*.020) for x,y0,zz in ridges[0]]
                color = STRAW[(i*7+row*4+side)%len(STRAW)]
                surface(g, [under,*ridges], color)
    # The ridge roll is thatch stitched over a horizontal pole.
    g.stick((-top_a, y, z+h+.008),(top_a,y,z+h+.008),top_b*1.8,'ochre',n=12)
    for k in range(-4,5):
        xx = k*top_a*.225
        g.stick((xx,y-top_b*.95,z+h),(xx,y+top_b*.95,z+h),h*.023,'fiber',n=7)


def sun(g,x,y,z,r,stone='coral',ground='oxide',face=False):
    g.stick((x,y,z),(x,y-.024,z),2*r,stone,n=32)
    g.stick((x,y-.023,z),(x,y-.031,z),1.84*r,ground,n=32)
    for j in range(14):
        a = tau*j/14
        outline = [(x+r*scale*cos(a+shift),z+r*scale*sin(a+shift))
                   for scale,shift in ((.46,-.17),(.89,0),(.46,.17))]
        g.front(outline,y-.041,.012,stone)
    g.stick((x,y-.032,z),(x,y-.049,z),.82*r,stone,n=20)
    if face:
        for s in (-1,1):
            g.stick((x+s*r*.09,y-.052,z+r*.10),(x+s*r*.26,y-.052,z+r*.084),
                    r*.043,ground,n=6)
        g.front([(x,z+r*.12),(x-r*.062,z-r*.051),(x+r*.070,z-r*.051)],y-.061,.014,ground)
        g.stick((x-r*.121,y-.054,z-r*.15),(x+r*.121,y-.054,z-r*.15),r*.040,ground,n=6)


def banner(g, x, y, z):
    w, h = .37, .58
    g.stick((x-w*.69,y,z),(x+w*.69,y,z),.049,'sapling',n=9)
    # Folds run lengthwise through the banner with a slightly heavier centre.
    def clothrow(t):
        return [(x+w*(i/8-.5),y-.023-.014*cos(i*pi/2)-.027*t,
                 z-h*t-.015*sin(i*pi/8)*t) for i in range(9)]
    surface(g,[clothrow(t) for t in (1,.8,.3,0)],'team')
    for t in (.12,.82,.89):
        g.box(x,y-.07,z-t*h,w,.009,.011,'hemp')
    sun(g,x,y-.068,z-.29,.09,'hemp','oxide')
    for j in range(6):
        dx = w*(j-2.5)/6
        g.pillar(x+dx,y-.06,z-h-.076,.020,.008,.072,'hemp',7)


def platform(g):
    terrace(g,0,0,0,3.86,3.86,.082,'grout',.29)
    for row in range(4):
        w, d, z = 3.70-.042*row,3.06-.04*row,.074+.132*row
        terrace(g,0,.14,z,w-.113,d-.104,.132,'grout',.062)
        for end in (-1,1):
            n = 14+row%2
            for j in range(n):
                x = (j+.5-n/2)*w/n
                g.bevel_box(x,.14+end*d/2,z,w/n-.005,.113,.13,STONES[(j+row)%7],.016)
            n = 12-row%2
            for j in range(n):
                yy = .14+(j+.5-n/2)*(d-.115)/n
                g.bevel_box(end*(w/2-.053),yy,z,.12,(d-.115)/n-.006,.13,
                            STONES[(j*3+row)%7],.016)
    terrace(g,0,.14,.584,3.66,3.01,.096,'coral',.045)
    for i in range(11):
        for j in range(9):
            x,y=(i-5)*.322,.14+(j-4)*.323
            tile=[(x+dx,y+dy) for dx,dy in ((-.15,-.16),(.15,-.16),(.16,-.15),(.16,.15),
                                              (.15,.16),(-.15,.16),(-.16,.15),(-.16,-.15))]
            g.horizontal(tile,.668,.039,STONES[(i+j*4)%7])
    for j in range(8):
        py,z = -1.847+j*.077,.080+j*.078
        g.bevel_box(0,py,z,1.373,.162,.079,'kalk',.012)
        for s in (-1,1):
            g.bevel_box(s*.741,py,z,.134,.166,.13,'rubbed' if j%3==0 else 'oxide',.014)
    for s in (-1,1):
        sun(g,s*1.28,-1.427,.32,.156,'coral','marl')
        for j in range(6):
            x = s*(.805+j*.176)
            g.box(x,-1.354,.504,.143,.033,.045,'oxide')
            g.box(x+s*.051,-1.354,.47,.039,.033,.043,'oxide')
        for j in range(5):
            x=s*(1.065+j*.123)
            g.bevel_box(x,-.949,.706,.116,.136,.162,'oxide',.010)
        for yy in (-.88,.75):
            g.bevel_box(s*1.608,yy,.704,.143,.642,.166,'oxide',.012)
            g.bevel_box(s*1.608,yy,.865,.165,.672,.044,'rubbed',.009)


def hall_posts(g):
    for s in (-1,1):
        for yy in (-.86,.57):
            x = s*1.14
            g.bevel_box(x,yy,.706,.254,.254,.134,'coral',.016)
            g.bevel_box(x,yy,.84,.204,.204,.684,'pole',.016)
            for t in range(3):
                g.bevel_box(x,yy,1.364+t*.027,.218,.218,.021,'fiber',.008)
            for sign in (-1,1):
                g.stick((x,yy+sign*.060,1.35),(x,yy+sign*.242,1.64),.084,'sapling')
                g.stick((x+sign*.061,yy,1.35),(x+sign*.268,yy,1.64),.089,'sapling')
            g.bevel_box(x,yy,1.50,.294,.31,.114,'pole',.013)
        g.bevel_box(s*1.14,-.155,1.61,.18,1.87,.136,'pole',.019)
    for yy in (-.86,.57):
        g.bevel_box(0,yy,1.613,2.91,.174,.133,'pole',.017)
    for j in range(13):
        xx = (j-6)*.226
        g.stick((xx,-1.11,1.663),(xx,.93,1.663),.078,'sapling',n=8)
    g.bevel_box(0,-.986,1.65,1.80,.115,.136,'oxide',.013)
    for j in range(-5,6):
        xx=j*.147
        g.box(xx,-1.05,1.688,.101,.014,.015,'coral')
        g.box(xx+.046,-1.05,1.694,.013,.014,.043,'coral')
    for s in (-1,1):
        banner(g,s*.81,-1.02,1.65)
    g.front([(-.46,1.67),(-.46,1.77),(-.26,1.77),(-.26,1.85),
             (.26,1.85),(.26,1.77),(.46,1.77),(.46,1.67)],-1.223,.22,'oxide')
    sun(g,0,-1.231,1.803,.229,face=True)


def town(g):
    platform(g)
    hall_posts(g)
    leaf_roof(g,-.13,1.733,1.545,1.087,.794,.145,5,37)
    # Stores occupy the rear terrace below the council's open hall.
    g.bevel_box(0,1.08,.704,1.65,.735,.509,'whitewash',.031)
    g.box(0,1.441,.734,1.59,.028,.069,'oxide')
    g.box(.22,1.457,.709,.285,.02,.397,'shadow')
    leaf_roof(g,1.104,1.205,.925,.459,.30,.115,3,20)
    add_socket('SOCKET_RALLY',(0,-1.84,.13))


def clay_jar(g,x,y,z,r,h):
    bands = [(0,.48),(.075,.67),(.34,.98),(.54,1),(.70,.83),(.84,.44),
             (.92,.42),(.95,.54),(1,.55),(1,.39),(.94,.36)]
    for i,((t,a),(tt,b)) in enumerate(zip(bands,bands[1:])):
        shell = [[(x+r*rr*cos(k*tau/18),y+r*rr*sin(k*tau/18),z+h*level)
                  for k in range(19)] for level,rr in ((t,a),(tt,b))]
        surface(g,shell,'kiln' if i in (4,7,9) else 'clay')
    g.pillar(x,y,z+h*.93,r*.36,r*.36,.005,'shadow',18)


def hut_wall(g):
    a,b,r,cy=.773,.445,.408,.105
    nside=(11,10,2,10,11,10,2,10)
    for side,n in enumerate(nside):
        for j in range(n):
            # Three bays stay clear down to the threshold. The inside of the house is visible.
            gap=side==0 and 5<=j<=8
            for z,h,thick,mat in ((.095,.058,.040,'kalk'),(.153,.049,.009,'oxide'),
                                  (.201,.396,0,'whitewash'),(.597,.045,.006,'oxide'),
                                  (.642,.087,0,'whitewash')):
                if gap and z<.59:
                    continue
                points=[]
                for inset,u in ((thick,j/n),(thick,(j+1)/n),(-.05,(j+1)/n),(-.05,j/n)):
                    x,y=contour(a+inset,b+inset,r,side,u)
                    points.append((x,cy+y))
                g.horizontal(points,z,h,mat)
    for x in (-.040,.225):
        g.stick((x,-.35,.103),(x,-.35,.645),.049,'pole',n=8)
    g.box(.096,-.137,.105,.51,.016,.505,'shadow')
    g.box(.091,-.295,.597,.32,.086,.056,'pole')
    sun(g,-.222,-.35,.404,.088,'rubbed','coral')
    # Porch canopy casts a coloured shadow beside the entry.
    for x in (.295,.725):
        g.stick((x,-.651,.076),(x,-.665,.508),.035,'sapling',n=8)
        g.stick((x,-.641,.455),(x,-.337,.624),.037,'pole',n=7)
    for j in range(9):
        x=.264+j*.057
        def hem(t):
            return [(x+i*.057,-.364-t*.313,.641-.137*t-.027*sin(pi*t)
                     -.009*i) for i in (0,1)]
        surface(g,[hem(t) for t in (1,.67,.33,0)],'team' if j%3!=1 else 'hemp')
        g.stick((x+.027,-.678,.504),(x+.026,-.676,.470),.013,'hemp',n=6)
    for x in (-.049,.232):
        g.stick((x,-.432,.08),(x,-.446,.68),.052,'pole',n=9)
        g.stick((x,-.438,.492),(x-.07,-.438,.642),.031,'sapling',n=7)
    g.stick((-.118,-.449,.667),(.286,-.449,.667),.073,'pole',n=9)


def house(g):
    rings = []
    for z,a,b in ((0,.88,.733),(.046,.949,.78),(.096,.91,.753)):
        rings.append([(a*cos(k*tau/48),b*sin(k*tau/48),z) for k in range(48)])
    g.rings(rings,'marl')
    for k in range(46):
        p=k*tau/46
        xy=[((.894+dr)*cos(p+dt),(.733+dr)*sin(p+dt))
            for dt,dr in ((-.064,-.054),(.064,-.054),(.064,.025),(-.064,.025))]
        g.horizontal(xy,.062,.047,STONES[k%7])
    hut_wall(g)
    leaf_roof(g,.105,.699,.927,.562,.610,.49,4,72)
    # Woven fence enclosing the cooking hearth, with alternating over-and-under courses.
    for j in range(6):
        x=-.844+j*.065
        g.stick((x,-.45,.076),(x,-.45,.33+.013*sin(j*3)),.024,'pole',n=6)
    for row in range(8):
        for j in range(5):
            x=-.844+j*.065
            yy=(-1)**(row+j)*.013
            g.stick((x,-.45+yy,.113+row*.027),(x+.067,-.45-yy,.114+row*.027),
                    .019,'sapling' if row%3 else 'fiber',n=6)
    for x,y,r,h in ((-.609,-.455,.097,.205),(-.495,-.494,.077,.147),(-.65,-.575,.065,.120)):
        clay_jar(g,x,y,.098,r,h)
