"""Split-level caravan court: turquoise portal, tiled merchants' gallery and a cargo yard."""
from math import cos, pi, sin, sqrt, tau

from mathutils import Vector

from building_craft import Joinery
from gen_courts import arcade, grid_face, tube
from gen_guilds import wheel
from gen_wave4_civic import basket
from gen_wave4_workshops import pitched_roof
from royal_masonry import clipped, place, spun


PAINT = {
    'fired': ('a96948', 'shingle'), 'oxide': ('965738', 'shingle'), 'clay': ('c08050', 'shingle'),
    'truss': ('59432e', 'wood'), 'honey': ('976840', 'wood'), 'wood': ('855b3c', 'wood'),
    'oak': ('885c38', 'wood'), 'sap': ('b18c59', 'wood'), 'cord': ('ba9366', 'rope'),
    'lime': ('d5b995', 'plaster'), 'brick': ('ab7555', 'masonry'), 'joint': ('9a856e', 'stone'),
    'aqua': ('378c88', 'glazed_tile'), 'azure': ('385f6b', 'glazed_tile'),
    'pale_glaze': ('88b7a7', 'glazed_tile'), 'water': ('829c91', 'glazed_tile'),
    'carpet': ('894743', 'cloth'), 'ink': ('415373', 'cloth'), 'bone': ('ddc6a0', 'cloth'),
    'sun': ('bf965c', 'silk'), 'linen': ('c8b48a', 'cloth'),
}
FLOOR = .06


def pavers(g):
    clipped(g, 0, 0, 0, 1.92, 1.92, .045, 'joint', .018)
    rows, cols = 11, 9
    for row in range(rows):
        edges = [-.95] + [-.95+(i+.5*(row%2))*1.9/cols for i in range(cols+1)
                          if 0 < i+.5*(row%2) < cols] + [.95]
        for col, (lo, hi) in enumerate(zip(edges, edges[1:])):
            c = ('road', 'pavers', 'road', 'terrace', 'pavers')[(row*3+col*7)%5]
            g.bevel_box((lo+hi)/2, -.95+(row+.5)*1.9/rows, .036,
                        hi-lo-.002, 1.9/rows-.002, .024, c, .004)


def portal(g, x, y):
    """The central void extends through the entire gateway. Ceramic bands follow the arch."""
    foot, spring, half, top = FLOOR, .53, .207, 1.00
    for side in (-1, 1):
        cx = x+side*.277
        for i in range(8):
            z = foot+i*(top-foot)/8
            clipped(g, cx, y, z, .145, .170, (top-foot)/8-.001,
                    ('sand_light', 'sand', 'terrace')[(i+(side==1))%3], .006)
        for z in (.225, .249, .850, .877):
            g.box(cx, y, z, .147, .174, .017, 'aqua' if z < .87 else 'azure')
        g.box(cx, y, foot, .175, .191, .067, 'terrace')

    def arc(t, radius, rise):
        # Two circular arcs meet at the apex of the pointed opening.
        u = sin(t*pi/2)
        h = sqrt(max(0, 2.25-(abs(u)+.5)**2))/sqrt(2)
        return x+radius*u, spring+rise*h

    steps = 20
    for i in range(steps):
        a, b = i*2/steps-1, (i+1)*2/steps-1
        for inner, outer, rise, dy, depth, tint in (
            (half, half+.039, .304, -.092, .184, 'terrace' if i%3 else 'sand_light'),
            (half+.039, half+.053, .343, -.096, .190, 'aqua' if i%3 else 'pale_glaze'),
            (half+.053, half+.083, .357, -.089, .174, 'sand_light'),
        ):
            q = [arc(a, inner, rise), arc(b, inner, rise), arc(b, outer, rise+outer-inner),
                 arc(a, outer, rise+outer-inner)]
            g.front(q, y+dy, depth, tint)
        p, q = arc(a, half+.083, .387), arc(b, half+.083, .387)
        g.front([p, q, (q[0], top), (p[0], top)], y-.075, .15, 'aqua' if i%4 else 'azure')
    for i, (width, z, h, mat) in enumerate((
            (.72,.947,.025,'aqua'), (.74,.972,.031,'terrace'), (.565,1.003,.082,'sand'),
            (.571,1.029,.018,'aqua'), (.59,1.085,.025,'terrace'), (.39,1.110,.067,'sand_light'))):
        clipped(g, x, y, z, width, .189-i*.005, h, mat, .008)
    for i in range(15):
        px = x+(i-7)*.044
        g.front([(px-.01,.959),(px,.967),(px+.01,.959),(px,.951)], y-.096, .002, 'pale_glaze')


def roof(g, x, y, z, span, length, rise, rows, cols, yaw=0):
    # Scale down the tile lips and rafters of the common workshop roof to this 2x2 courtyard.
    local = Joinery()
    scale = .47
    pitched_roof(local, 0, 0, 0, span/scale, length/scale, rise/scale, rows, cols, clay=True)
    for vert in local.verts:
        vert *= scale
    place(g, local, x, y, z, yaw)


def verandas(g):
    # Rear loggia, with open ground-floor bays, a framed upper floor and lattice balustrade.
    back = .867
    g.box(0, back, FLOOR, 1.69, .065, .931, 'lime')
    for i in range(5):
        x = (i-2)*.323
        arcade(g, x, .425, FLOOR, .250, .477, .094)
        g.box(x, back-.043, .21, .152, .038, .248, 'coffee')
        for j in range(5):
            g.box(x+(j-2)*.028, back-.067, .22, .026, .018, .229, 'cedar')
    clipped(g, 0, .636, .525, 1.69, .506, .065, 'truss', .009)
    for i in range(6):
        x = (i-2.5)*.321
        spun(g, x, .429, [(.581,.034),(.612,.032),(.628,.024),(.917,.020),
                            (.941,.035),(.967,.035)], 9, ['honey','sap','cedar','sap','honey'])
        for side in (-1, 1):
            g.stick((x,.427,.864),(x+side*.064,.427,.950),.021,'cedar')
    for i in range(5):
        x=(i-2)*.321
        for dz in (.615, .736):
            g.box(x, .418, dz, .281,.018,.016,'honey')
        for j in range(9):
            g.box(x+(j-4)*.031, .418, .63, .009,.013,.105,'honey')
        for j in range(2):
            g.box(x, .417, .66+j*.037, .281,.016,.007,'sap')
    g.box(0,.430,.947,1.72,.056,.050,'truss')
    # Plastered gable ends close the gallery right up to the pitched roof.
    for side in (-1, 1):
        end = Joinery()
        end.front([(-.229,FLOOR),(.229,FLOOR),(.229,.998),(0,1.155),(-.229,.998)],
                  -.013,.027,'lime')
        end.box(0,-.019,.574,.463,.022,.027,'cedar')
        for yy in (-.203,.203):
            end.box(yy,-.018,.592,.032,.020,.393,'wood')
        place(g,end,side*.843,.657,yaw=side*pi/2)
    for z,h in ((.072,.050),(.555,.035),(.972,.024)):
        g.box(0,.901,z,1.713,.035,h,'terrace' if z<.5 else 'wood')
    for i in range(5):
        xx=(i-2)*.305
        g.front([(xx-.058,.693),(xx+.058,.693),(xx+.058,.805),
                 (xx+.039,.836),(xx,.855),(xx-.039,.836),(xx-.058,.805)],.896,.016,'coffee')
        for j in range(4):
            g.box(xx+(j-1.5)*.025,.915,.698,.008,.010,.119,'honey')
        g.box(xx,.914,.747,.110,.011,.008,'honey')
        g.box(xx,.911,.682,.136,.030,.012,'terrace')
    roof(g, 0, .657, .998, .578, 1.84, .183, 6, 27, pi/2)
    # Lower lateral wings leave the centre clear; inset windows and brick repairs on the outer walls.
    for side in (-1, 1):
        xx=side*.814
        g.box(side*.885,-.115,FLOOR,.076,1.283,.535,'lime')
        for j in range(3):
            yy=-.506+j*.354
            arcade(g, side*.706, yy, FLOOR, .266, .497, .066, 90)
            # Recessed arched window, seen from the side elevation.
            local=Joinery()
            local.front([(-.053,.277),(.053,.277),(.053,.409),(.033,.447),(0,.461),
                         (-.033,.447),(-.053,.409)],-.012,.014,'coffee')
            for k in range(4):
                local.box((k-1.5)*.020,-.014,.280,.006,.007,.134,'honey')
            place(g, local, side*.925, yy, yaw=side*pi/2)
        for row in range(4):
            for j in range(11):
                if row > ((j*7+side)%5):
                    continue
                yy=-.69+(j+.45*(row%2))*.106
                g.box(side*.924,yy,.086+row*.034,.009,.10,.030,'brick')
        roof(g, xx,-.116,.601,.295,1.31,.086,4,20)


def canopy(g, x, width, dye):
    # A stitched panel can sag between uprights and scallop at its free edge.
    near, far = -.878, -.545
    def xyz(u,v):
        return (x+(u-.5)*width, far+(near-far)*v,
                .617-.108*v-.054*sin(pi*v)-.011*sin(pi*7*u)**2)
    verts = [xyz(i/28,j/6) for j in range(7) for i in range(29)]
    faces, colors = [], []
    for j in range(6):
        for i in range(28):
            k=j*29+i
            faces.append((k,k+1,k+30,k+29))
            colors.append(dye if (i//4)%2==0 else 'bone')
    grid_face(g,verts,faces,colors,Vector((0,-.25,1)))
    for i in range(28):
        u,v=i/28,(i+1)/28
        a,b=xyz(u,1),xyz(v,1)
        def hem(p, t):
            return (p[0],p[1]-.006,p[2]-.019-.020*abs(sin(7*pi*t)))
        grid_face(g,[a,b,hem(b,v),hem(a,u)],[(0,1,2,3)],colors[i],Vector((0,-1,0)))
    for s in (-1,1):
        xx=x+s*width*.49
        for yy, z in ((near,.51),(far,.620)):
            spun(g,xx,yy,[(FLOOR,.024),(.090,.024),(.117,.017),(z-.045,.014),
                          (z-.022,.021),(z+.018,.018),(z+.037,.006)],9,
                 ['coffee','sap','cedar','brass','honey','brass'])
        g.stick((xx,near,.481),(xx,far,.598),.020,'cedar')
    g.stick((x-width/2,near,.489),(x+width/2,near,.489),.018,'wood')


def amphora(g, x, y, z, radius, h, mat):
    profile = [(0,.46),(.04,.51),(.12,.55),(.42,.93),(.65,1),(.79,.83),(.88,.47),
               (.942,.37),(.965,.51),(1,.49),(1,.35),(.94,.27)]
    spun(g,x,y,[(z+t*h,r*radius) for t,r in profile],16,[mat]*9+['dyed_clay','coffee'])
    for s in (-1,1):
        tube(g,[(x+s*r*radius,y,z+t*h) for r,t in ((.40,.92),(.71,.926),(.95,.84),(.97,.74))],
             radius*.085,mat,5)


def cargo(g):
    for x,dye in ((-.048,'ink'),(.465,'carpet')):
        canopy(g,x,.492,dye)
        for yy in (-.823,-.641):
            for dx in (-.193,.193):
                g.box(x+dx,yy,FLOOR,.026,.028,.145,'cedar')
        g.bevel_box(x,-.728,.197,.441,.226,.029,'honey',.008)
    # Carpet bolts with elliptical end grain, silk binding and alternating borders.
    for i in range(5):
        cx=-.19+(i%3)*.123
        z=.255+(i//3)*.059
        tint=('carpet','ink','silk')[i%3]
        g.stick((cx,-.824,z),(cx,-.634,z),.073,tint,n=16)
        for yy in (-.800,-.776,-.658):
            g.stick((cx,yy,z),(cx,yy+.008,z),.075,'sun',n=16)
        for layer,(d,mat) in enumerate(((.048,'bone'),(.028,tint),(.011,'coffee'))):
            end = -.824-layer*.001
            g.stick((cx,end-.001,z),(cx,end,z),d,mat,n=12)
    for j in range(4):
        x=.333+j*.082
        clipped(g,x,-.728,.229,.077,.123,.069+(.017 if j%2 else 0),'linen',.012)
        g.box(x,-.728,.297+(.017 if j%2 else 0),.008,.125,.005,'cord')
    for x,y,r,h in ((-.23,-.907,.039,.14),(.308,-.902,.043,.155),(.728,-.824,.054,.168),
                    (.799,-.70,.041,.111),(-.598,.467,.046,.142),(-.494,.509,.038,.107)):
        amphora(g,x,y,FLOOR,r,h,'dyed_clay')
    basket(g,.613,-.899,FLOOR,.045,.077)
    basket(g,-.481,.273,FLOOR,.062,.104)
    for i in range(6):
        x=-.56+(i%3)*.105
        z=FLOOR+(i//3)*.079
        clipped(g,x,.635,z,.106,.163,.077,'linen',.010)
        g.box(x,.635,z+.073,.015,.166,.007,'cord')


def handcart(g):
    local=Joinery()
    for s in (-1,1):
        wheel(local,s*.092,0,.081,.074,n=18)
        local.stick((s*.063,.148,.139),(s*.048,-.349,.048),.018,'wood')
        for j in range(3):
            local.box(s*.072,0,.149+j*.025,.014,.234,.023,'honey' if j%2 else 'wood')
        for yy in (-.103,.103):
            local.box(s*.081,yy,.13,.013,.015,.092,'coffee')
    for j in range(5):
        local.box((j-2)*.031,0,.130,.030,.222,.020,'wood')
    local.box(0,.111,.15,.153,.014,.062,'honey')
    place(g,local,.096,-.028,FLOOR,pi*.32)


def court(g):
    pavers(g)
    verandas(g)
    portal(g,-.567,-.787)
    cargo(g)
    handcart(g)
    # The caravan trough sits outside the right wing, clear of both shop fronts.
    x,y=.936,-.259
    g.box(x,y,FLOOR,.076,.492,.042,'sand')
    for s in (-1,1):
        g.box(x+s*.032,y,.10,.014,.496,.041,'terrace')
        g.box(x,y+s*.239,.10,.072,.017,.041,'terrace')
    g.box(x,y,.111,.051,.460,.003,'water')
