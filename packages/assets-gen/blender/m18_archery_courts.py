"""The timber company yard and its later royal, six-bay shooting cloister."""
from math import cos, pi, sin, tau

from building_craft import Joinery, shield
from gen_m15_core_buildings import HOUSE_PAINT, house_roof
from gen_wave2_timber import breeze
from gen_wave3_yards import quiver
from m9c_fort_helpers import relief, shingle_roof
from royal_masonry import clipped, crest_banner, opening, place, spun


PAINT = HOUSE_PAINT | {
    'claypipe': ('b7754c', 'shingle'), 'clayfire': ('96573c', 'shingle'),
    'claywash': ('c68a62', 'shingle'), 'archstone': ('d2bf9e', 'stone'),
    'chalk': ('e2d4b6', 'marble'), 'patio': ('b09e85', 'granite'),
    'buttsand': ('ad936b', 'earth'), 'buttgrass': ('99956a', 'earth'),
    'blazon': ('dca657', 'gilt_bronze'), 'ringblue': ('385a77', 'cloth'),
    'ringred': ('b45c45', 'cloth'), 'cord': ('b59b72', 'rope'),
    'mortar': ('827d6e', 'masonry'), 'creamstone': ('cfc0a8', 'stone'),
    'ashlar': ('b2a78f', 'masonry'), 'shell': ('cabca3', 'stone'),
    'mossstone': ('a49d86', 'stone'), 'slateblue': ('455772', 'shingle'),
    'shale': ('67748a', 'shingle'), 'lead': ('788189', 'steel'),
    'bone': ('e7d6b1', 'cloth'), 'adze': ('ae8a60', 'wood'),
}


def bonded_wall(g, x, y, z, width, depth, height, rows, cols, angle=0):
    """Dress both long faces; the stone backing fills the narrow mortar lines."""
    segment = Joinery()
    segment.box(0, 0, z, width, depth, height, 'mortar')
    for face in range(2):
        relief(segment, 0, (face - .5)*depth, z, width, height, rows, cols,
               face*pi, seed=rows+face, bonded=True)
    clipped(segment, 0, 0, z+height, width+.008, depth+.025, .033, 'shell', .01)
    place(g, segment, x, y, yaw=angle)


def yard(g, imperial):
    clipped(g, 0, 0, 0, 2.84, 2.84, .05, 'soil', .14)
    clipped(g, 0, 0, .04, 2.80, 2.8, .034, 'buttgrass' if imperial else 'buttsand', .14)
    for sign in (-1, 1):
        bonded_wall(g, sign*1.30, -.14, .069, 2.18, .100, .30, 4, 14, pi/2)
        if imperial:
            bonded_wall(g, sign*.99, -.99, .07, .62, .115, .22, 3, 5)
        else:
            bonded_wall(g, sign*.84, -1.30, .07, 1.00, .108, .23, 3, 7)
    if imperial:
        # Fan-set entrance cobbles in four segmental bands, stopped by the clipped curb.
        for row in range(4):
            radius = 1.99 + row*.073
            for j in range(26):
                angles = [(j-13+.03)*.044, (j-12-.03)*.044]
                points = [(r*sin(t), .86-r*cos(t)) for r,t in (
                    (radius,angles[0]), (radius,angles[1]), (radius+.069,angles[1]), (radius+.069,angles[0]))]
                g.horizontal(points, .072, .013+.003*((row+j)%3), ('patio','stone','ashlar')[(3*row+j)%3])
        for i in range(3):
            clipped(g, 0, -.965+.036*i, .071+.021*i, 1.39-.02*i, .17-.023*i, .029, 'archstone', .016)


def target(g, x, y, r, painted):
    """A bound straw boss with concentric raised cords and inset dyed rounds."""
    h = .105 + r*1.48
    for sign in (-1, 1):
        g.stick((x+sign*r*.73,y-.042,.079), (x+sign*r*.15,y+.025,h+.11), .030, 'oak')
    g.stick((x,y+.17,.078),(x,y+.035,h+.075),.029,'wood')
    g.stick((x,y+.051,h),(x,y-.016,h),r*2,'rush',n=32)
    colors = ('wheat', 'straw', 'ringblue' if painted else 'wheat',
              'ringred' if painted else 'straw', 'brass' if painted else 'ringred')
    for ring, color in enumerate(colors):
        rr = r*(.98-.178*ring)
        face = y-.023-.004*ring
        g.stick((x,face+.008,h),(x,face,h),2*rr,color,n=32)
        # The helical straw is visible beyond the painted central rounds.
        if ring < (2 if painted else 4):
            for j in range(25):
                a, b = j*tau/25, (j+1)*tau/25
                g.stick((x+rr*.94*cos(a),face-.002,h+rr*.94*sin(a)),
                        (x+rr*.94*cos(b),face-.002,h+rr*.94*sin(b)), .008, 'cord', n=4)


def terracotta_roof(g, x, y, eave, width, depth, rise):
    """Rolled clay pantiles, darker at the head where the next course laps over."""
    hw, hd = width/2, depth/2
    g.solid([(x+a*hw, y+b*hd, eave) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
            + [(x-hw,y,eave+rise),(x+hw,y,eave+rise)],
            [(0,3,2,1),(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)], 'wood')
    cols, rows = 22, 6
    for side in (-1,1):
        for row in range(rows):
            for col in range(cols):
                left = x-hw+width*col/cols
                loops = []
                for t,lift in ((row/rows,.003),((row+1)/rows+.012,.011)):
                    yy = y+side*t*hd
                    z = eave+rise*(1-t)+lift
                    profile = [(0,.004),(.25,.001),(.49,.003),(.65,.019),(.82,.029),(1,.007)]
                    top = [(left+s*width/cols,yy,z+dz) for s,dz in profile]
                    loops.append(top+[(top[-1][0], yy, z-.007),(left,yy,z-.007)])
                g.rings(loops, ('claypipe','clayfire','claypipe','claywash')[(col*13+row*5+col//3)%4])
    for j in range(12):
        left = x-hw+j*width/12
        g.stick((left,y,eave+rise+.014),(left+width/12-.002,y,eave+rise+.014),.052,'claypipe',n=10)


def lookout(g):
    x, y = -.96, .93
    g.box(x,y,.07,.66,.68,1.00,'mortar')
    for side in range(4):
        angle = side*pi/2
        relief(g,x+.34*sin(angle),y-.34*cos(angle),.078,.67,.988,9,5,angle,seed=side)
    clipped(g,x,y,1.062,.74,.75,.072,'archstone')
    for side in range(4):
        face = Joinery()
        for j in range(8):
            face.box((j-3.5)*.085,0,1.14,.081,.041,.225,'wood' if j%3 else 'oak')
        for xx in (-.315,0,.315):
            face.box(xx,0,1.12,.050,.053,.56,'oak')
        for zz in (1.133,1.355,1.673):
            face.box(0,0,zz,.69,.061,.043,'wood')
        for sign in (-1,1):
            face.stick((sign*.32,0,1.53),(sign*.214,0,1.67),.030,'oak')
        a = side*pi/2
        place(g,face,x+.344*sin(a),y-.344*cos(a),yaw=a)
    roof = Joinery()
    shingle_roof(roof,1.705,.84,.84,.46,hip=True,slate=True)
    place(g,roof,x,y)
    breeze(g,x,y,2.36,.31,.078)


def castle_range(g):
    lookout(g)
    x, y, w, d = .357, .92, 1.89, .77
    bonded_wall(g,x,y,.07,w,d,.46,5,14)
    g.box(x,y+d*.45,.51,w,.064,.63,'plaster')
    for sign in (-1,1):
        g.box(x+sign*w*.49,y,.51,.052,d,.67,'plaster')
    for bay in range(4):
        px = x+w*(bay/3-.5)
        for yy in (y-.35,y+.35):
            g.box(px,yy,.51,.075,.075,.70,'wood')
            for sign in (-1,1):
                if not (bay==0 and sign<0 or bay==3 and sign>0):
                    g.stick((px,yy,.96),(px+sign*.16,yy,1.16),.049,'oak')
        g.box(px,y,1.145,.065,d+.02,.061,'oak')
    for yy in (y-.365,y+.36):
        g.box(x,yy,.70,w,.071,.051,'oak')
        g.box(x,yy,1.164,w+.08,.070,.055,'wood')
    terracotta_roof(g,x,y,1.204,w+.10,d+.13,.34)
    for i in range(7):
        g.box(x,y-.432,.079+i*.065,w-.014,.069,.059, ('wood','oak','wood')[i%3])
    for i in range(4):
        px=x+(i/3-.5)*w
        g.stick((px,y-.51,.073),(px,y-.414,.55),.047,'oak')
    for px in (-.30,.34,.98):
        target(g,px,.282,.202,False)
    # A low service bench and a quiver by the open entrance.
    for px in (-.97,-.51):
        for yy in (-.93,-.77):
            g.stick((px,yy,.078),(px,yy,.256),.041,'wood')
    for i in range(3):
        g.bevel_box(-.74,-.945+i*.084,.242,.56,.082,.036,'oak',.006)
    quiver(g,-.42,-.78)


def conical_slates(g,x,y,z,r,h):
    g.pillar(x,y,z,r,.006,h,'slateblue',20)
    for row in range(7):
        lo,hi=row/7,(row+1)/7
        count=4+row*2
        for j in range(count):
            a = tau*(j+.5*(row%2))/count
            b = a+tau/count-.006
            mid=(a+b)/2
            def tip(t,theta,lip):
                rr=.004+r*t+lip
                return x+rr*cos(theta),y+rr*sin(theta),z+h*(1-t)
            p=[tip(lo,t,.004) for t in (a,mid,b)]+[tip(hi,t,.010) for t in (a,mid,b)]
            p += [tip(hi,t,.001) for t in (a,mid,b)]
            g.solid(p,[(0,1,4,3),(1,2,5,4),(3,4,7,6),(4,5,8,7)],
                    ('slateblue','shale','bluegrey')[(row+j)%3])
    spun(g,x,y,[(z+h-.024,.024),(z+h+.010,.019),(z+h+.029,.031),(z+h+.085,.002)],
         8,['blazon']*3)


def staircase_turret(g,x,y):
    r=.184
    spun(g,x,y,[(.071,r*1.12),(.113,r*1.12),(.15,r),(.96,r),(.99,r*1.13),
                (1.04,r*1.14),(1.12,r*1.07),(1.60,r*1.07),(1.64,r*1.2)],
         16,['mortar','chalk','mortar','archstone','chalk','archstone','mortar','chalk'])
    for row in range(12):
        base=.15+row*.115
        rr=r if base<.94 else r*1.07
        for j in range(9):
            a=(j+.5*(row%2))*tau/9+.012
            b=a+tau/9-.022
            mid=(a+b)*.5
            for pts in ((a,mid),(mid,b)):
                q=[(x+rad*cos(t),y+rad*sin(t),zz) for rad,zz in
                   ((rr+.009,base+.004),(rr+.009,base+.109),(rr-.009,base+.114))
                   for t in pts]
                g.solid(q,[(0,1,3,2),(2,3,5,4)],('archstone','ashlar','shell')[(row*3+j)%3])
    for j in range(4):
        f=Joinery()
        f.front([(-.016,1.236),(.016,1.236),(.016,1.385),(0,1.405),(-.016,1.385)],-.015,.022,'dark')
        a=j*pi/2
        place(g,f,x+(r+.008)*sin(a),y-(r+.008)*cos(a),yaw=a)
    conical_slates(g,x,y,1.646,.245,.44)


def badge_gable(g):
    for i, width in enumerate((.78,.64,.50,.36,.23,.105)):
        zz=1.402+i*.116
        g.box(0,.588,zz,width,.157,.117,'archstone')
        g.bevel_box(0,.582,zz+.093,width+.031,.182,.033,'chalk',.008)
        if i<4:
            relief(g,0,.511,zz,width,.094,1,2 if i>1 else 4,seed=i,bonded=True)
    shield(g,0,.478,1.47,.275,.322)
    g.stick((0,.583,2.10),(0,.583,2.36),.017,'blazon',n=8)
    g.stick((-.107,.583,2.27),(.114,.583,2.27),.013,'blazon',n=6)
    g.front([(-.124,2.269),(-.069,2.296),(-.069,2.243)],.571,.022,'blazon')
    g.front([(.057,2.286),(.121,2.325),(.121,2.297),(.078,2.266)],.571,.022,'blazon')


def imperial_range(g):
    # Gallery deck and an open flight of steps facing the target court.
    bonded_wall(g,0,.95,.072,2.54,.73,.325,4,18)
    for i in range(3):
        clipped(g,0,.427+i*.057,.075+i*.092,2.44,.38-i*.05,.097,'archstone',.012)
    g.box(0,1.257,.399,2.52,.069,1.01,'archstone')
    relief(g,0,1.296,.40,2.52,1,9,17,pi,bonded=True)
    for side in (-1,1):
        staircase_turret(g,side*1.195,.645)
    pitch=.387
    for j in range(6):
        xx = (j-2.5)*pitch
        opening(g,xx,.572,.400,.164,.497,.247,.030,.116,True)
        opening(g,xx,.561,.405,.162,.492,.245,.012,.022,True)
        # A trefoil of pierced roundels between the arch crowns and cornice.
        for k in range(3):
            cx,cz = xx+(k-1)*.087,1.246
            n=10
            for l in range(n):
                a,b=tau*l/n,tau*(l+1)/n
                g.front([(cx+r*cos(t),cz+r*sin(t)) for r,t in (
                    (.045,a),(.045,b),(.033,b),(.033,a))],.566,.044,'chalk')
    for j in range(7):
        xx = (j-3)*pitch
        for zz,r0,r1,h in ((.395,.078,.057,.10),(.492,.055,.048,.395),(.883,.049,.074,.05)):
            g.pillar(xx,.623,zz,r0,r1,h,'chalk',8)
        g.box(xx,.592,1.131,.062,.109,.22,'ashlar')
        spun(g,xx,.581,[(1.346,.043),(1.385,.041),(1.417,.023),(1.438,.031),(1.50,.002)],
             8,['chalk','archstone','blazon','blazon'])
    for zz in (1.172,1.296):
        g.box(0,.615,zz,2.44,.145,.040,'chalk')
    house_roof(g,0,.96,1.335,.84,2.52,.469,True,8,25)
    badge_gable(g)
    bonded_wall(g,0,.029,.073,2.47,.102,.35,4,20)
    for x in (-.54,0,.54):
        target(g,x,-.125,.168,True)
    for sign in (-1,1):
        px=sign*.974
        g.bevel_box(px,-.096,.14,.256,.047,.376,'iron',.012)
        for dx in (-.097,.097):
            g.stick((px+dx,-.152,.077),(px+dx,-.097,.44),.023,'wood')
            for zz in (.19,.464):
                g.stick((px+dx,-.123,zz),(px+dx,-.132,zz),.020,'metal',n=8)
        px=sign*1.218
        g.bevel_box(px,-1.012,.075,.182,.183,.51,'archstone',.014)
        clipped(g,px,-1.012,.57,.218,.218,.049,'chalk',.019)
        spun(g,px,-1.012,[(.614,.041),(.65,.033),(.669,.045),(.73,.003)],8,['chalk','blazon','blazon'])
        crest_banner(g,px,-1.137,.575,.172,.346)


def archery(g, imperial=False):
    yard(g,imperial)
    if imperial:
        imperial_range(g)
    else:
        castle_range(g)
