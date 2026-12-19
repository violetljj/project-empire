"""Three riverbank clumps: rain, a leaning bank and young culms.

Each culm is authored from the ground up. Branches are attached at nodes,
not points scattered in a volume. A shoot comes in pairs: the leader
reaches past a short, oblique spray. Leave the lower internodes exposed.
Both forest levels follow the same centrelines, bends and leaf strokes.
"""
from math import cos, pi, sin, tau
from random import Random
from typing import NamedTuple

import numpy as np

from bamboo_paint import foliage


UP = np.array([0.,0.,1.])


class Cane(NamedTuple):
    base: tuple
    end: tuple
    height: float
    radius: float
    arch: tuple      # Mid-height displacement from a straight culm.
    azimuth: float   # Direction of the lowermost leaf group, in radians.
    colour: int


CLUMPS = {
    1: (
        Cane(( .06, .16),(.096, .223), 3.81, .068,(-.058, .019), .41, 0),
        Cane((-.31, .04),(-.53, .275), 2.92, .055,( .053,-.027),2.14, 1),
        Cane(( .28,-.18),(.487,-.362), 2.39, .047,(-.078,-.041),-.65, 2),
    ),
    2: (
        Cane((-.026,.161),(.657,-.073),3.39, .065,(-.223, .053),2.16, 1),
        Cane(( .21,-.24),(.714,-.471), 2.83, .056,(-.084, .068),-.96, 2),
        Cane((-.384,.081),(-.656,.074),2.19, .054,( .029,-.055),3.84, 0),
    ),
    3: (
        Cane(( .12, .12),(.191, .392), 3.61, .055,(-.061,-.081),1.36, 2),
        Cane((-.33, .07),(-.62, .357), 3.02, .054,( .038,-.083),3.02, 0),
        Cane(( .31,-.17),(.474,-.399), 2.33, .048,(-.051, .064), .05, 1),
        Cane((-.09,-.31),(-.24,-.528), 1.81, .041,( .012, .032),4.75, 2),
    ),
}


# Cuticle in shade, body, glaucous bloom at a raised joint, upper cane.
SKIN = (
    ('#284735','#46734b','#b4bf79','#779647'),
    ('#354830','#738342','#d3c17b','#94a653'),
    ('#365342','#56885a','#c6cd83','#95ac55'),
)


def _direction(angle):
    return np.array((cos(angle),sin(angle),0.))


def _at(cane,t):
    u,v = cane.base
    x,y = cane.end
    a,b = cane.arch
    bend = 4.*t*(1.-t)
    return np.array((u+(x-u)*t+a*bend,v+(y-v)*t+b*bend,t*cane.height))


def _radius(cane,t):
    return cane.radius*(1.-.23*t-.617*t**4)


def _joints(height):
    if height > 3.22:
        return (.065,.147,.249,.36,.482,.608,.722,.823,.901,.966)
    if height > 2.54:
        return (.074,.176,.298,.439,.576,.704,.816,.924)
    if height > 2.:
        return (.095,.219,.368,.537,.697,.834,.948)
    return (.119,.283,.476,.669,.867)


def _blade_fold(g,p,azimuth,width,lift,out,colour,shadow):
    """A curling bract: the ridge and tip break away from the stem."""
    axis = _direction(azimuth)
    span = _direction(azimuth+pi*.5)*width*.5
    ridge = p+axis*out*.32+UP*lift*.71
    tip = p+axis*out+UP*lift+span*.78
    # Two faces per fold, outside and inside.
    for tri, dye in [((p-span,p+span,ridge),colour),
                     ((p+span,tip,ridge),shadow),((ridge,tip,p-span),colour)]:
        g.face(tri,dye)
        g.face(tri[::-1],shadow)


def _culm(g,cane,lod):
    shade,body,bloom,upper = SKIN[cane.colour]
    points,radii,colours = [],[],[]

    def ring(t,scale,tint):
        points.append(_at(cane,t))
        radii.append(_radius(cane,t)*scale)
        colours.append(tint)

    # The first millimetres are below the soil even on an inclined tile.
    ring(-.054/cane.height,1.24,shade)
    if not lod:
        # The first, weather-stained node sits just above the litter. A
        # short culm sheath tears at one side, exposing the green beneath.
        ring(.018/cane.height,1.20,'#575334')
        ring(.042/cane.height,1.11,'#857247')
        ring(.051/cane.height,1.13,'#9b8b53')
        ring(.061/cane.height,1.021,shade)
        ring(.111/cane.height,1.00,body)
        for angle, length in ((cane.azimuth+.19,.073), (cane.azimuth-2.43,.042)):
            heel = _at(cane, .033/cane.height) + _direction(angle)*cane.radius*.92
            _blade_fold(g, heel, angle, cane.radius*.85, length, .035, '#98814a', '#77623a')
    for j,t in enumerate(_joints(cane.height)):
        size = (.54+.59*(1.-t))*cane.radius / cane.height
        green = body if t < .68 else upper
        if lod:
            if t < .51:
                ring(t-size*.54,1.,green)
                ring(t,1.177,bloom)
                ring(t+size*.61,1.,green)
            else:
                ring(t,1.052,green)
        else:
            ring(t-size*.84,1.,green)
            ring(t-size*.33,1.049,shade)
            ring(t,1.177,bloom)
            ring(t+size*.33,1.111,bloom)
            ring(t+size*.74,.991,green)
            if t < .49 and (j+cane.colour)%2 == 0:
                a = cane.azimuth + j*2.63
                origin = _at(cane,t)+_direction(a)*_radius(cane,t)*.96
                _blade_fold(g,origin,a,.059,.134,.064,'#b29a5a','#786642')
    ring(1.,.674,upper)
    g.twig(points,radii,colours,sides=4 if lod else 7)


def _spray(g,p,azimuth,elevation,length,roll,sweep,dye,lod):
    """Fold a painted fan over a bent spine. The last row meets the twig."""
    axis = _direction(azimuth)
    along = axis*cos(elevation)+UP*sin(elevation)
    side = _direction(azimuth+pi*.5)
    up = UP*cos(elevation)-axis*sin(elevation)
    width = side*cos(roll)+up*sin(roll)
    uvx,uvy = (dye%2)*.5,(dye//2)*.5
    rows = []
    bow = .731 if dye in (1,2) else .464
    for t in ((1.,.5,0.) if lod else (1.,.75,.5,.25,0.)):
        # Start inside the supporting twig. A little transparent margin on
        # the sheet keeps the four groups apart during minification.
        u = t-.023*(1.-t)
        middle = p+length*(along*u+u*(1.-u)*(up*bow+side*sweep))
        span = length*(.403-.031*t)
        row = [middle+span*(width*j - up*.148*j*j*t)
               for j in ((-1,1) if lod else (-1,0,1))]
        rows.append(row)
    g.patch(rows,(uvx,uvy,uvx+.5,uvy+.5))


def _branches(g,cane,lod,variant,rng):
    wind = .282 if variant == 2 else .075
    joints = [t for t in _joints(cane.height) if .417<t<.954]
    scale = (.66+.34*cane.height/3.81)*(.972 if variant==3 else 1.)
    for i,t in enumerate(joints):
        # Distichous shoots alternate up the culm. Give their plane a slow
        # twist; positions and number of random draws never depend on LOD.
        a = cane.azimuth+pi*i+.342*i+rng.uniform(-.45,.45)
        a -= wind*sin(a+.37)
        ax = _direction(a)
        side = _direction(a+pi*.5)
        span = scale*(1.203-.446*t)*rng.uniform(.828,1.132)
        hinge = rng.choice((-1,1))
        p = _at(cane,t)
        elbow = p+span*(ax*.154+UP*.186)
        end = elbow+span*(ax*.19+UP*.061+side*.052*hinge)
        thick = .022*scale
        g.twig([p,elbow,end],[thick,thick*.62,.007],
               ['#536638','#708444','#898b47'],sides=3 if lod else 5)
        kind = rng.choice((2,1)) if t<.602 else rng.choice((0,1,3))
        _spray(g,end,a+.11*hinge,rng.uniform(-.554,.164)+.238*t,
               .849*span,rng.uniform(-.53,.53),-.32*hinge,kind,lod)
        _spray(g,elbow,a+hinge*rng.uniform(.672,1.153),rng.uniform(.148,.713),
               .734*span,-hinge*.69,.28*hinge,rng.choice((2,1,0)),lod)
        if t>.675 and (variant != 3 or cane.height > 2.5):
            _spray(g,end,a-hinge*.844,.021+.292*(i%2),.747*span,
                   .447*hinge,-.29*hinge,1,lod)
        if not lod:
            _blade_fold(g,p+ax*_radius(cane,t)*.88,a,.034,.074,.059,
                        '#b2ad62','#796440')
    a = cane.azimuth-.913
    tip = _at(cane,1.)
    _spray(g,tip,a,.734,.658*scale,.317,-.327,0,lod)
    _spray(g,tip,a+2.49,.55,.624*scale,-.456,.214,3,lod)
    _spray(g,tip,a+4.59,.283,.686*scale,.442,-.261,1,lod)


def _shoot(g,origin,angle,height,lod):
    # A cone of overlapping sheaths, opening to reveal one rolled blade.
    axis = UP+_direction(angle)*.142
    p = np.array((*origin,-.029))
    steps = (0.,.308,.592,.812,1.)
    g.twig([p+axis*t*height for t in steps],[.086,.069,.041,.022,.004],
           ['#54482b','#a78b42','#9ca44c','#9cb956','#beda72'],sides=4 if lod else 7)
    if lod:
        return
    for j,t in enumerate((.068,.22,.374,.512,.657)):
        a = angle+j*2.56
        size = .094-.08*t
        tip = p+axis*height*(t+.301)+_direction(a)*size*1.205
        for k in range(6):
            u = a+(k-3)*.789
            v = u+.789
            def edge(theta):
                return p+axis*t*height+_direction(theta)*size
            face = (edge(u),edge(v),tip)
            g.face(face,('#ad8a4f','#bd984b','#a7a545','#a4b75c','#afbd55')[j])
            g.face(face[::-1],'#806936')
        _blade_fold(g,tip-axis*.033,a,.035,.097,.035,'#bea85e','#816942')


def _litter(g,rng):
    for _ in range(12):
        a = rng.uniform(0.,tau)
        axis = _direction(a)
        p = axis*rng.uniform(.12,.367)+UP*.019
        sign = rng.choice((-1,1))
        cross = _direction(a+sign*1.21)
        tip = p+axis*.126+cross*.029+UP*rng.uniform(.012,.055)
        bottom = p-axis*.078
        for i,colour in ((1,'#938046'),(-1,'#9f9254')):
            g.face([bottom,p-cross*.024*i,tip][::sign*i],colour)


def build(g,variant,lod):
    rng = Random(11381+variant*37)
    for cane in CLUMPS[variant]:
        _culm(g,cane,lod)
        _branches(g,cane,lod,variant,rng)
    shoot, angle, height = {
        1: ((-.16,-.307),4.4,.685),
        2: ((.311,.112),1.3,.447),
        3: ((-.048,.343),2.2,.557),
    }[variant]
    _shoot(g,shoot,angle,height,lod)
    if not lod:
        _litter(g,rng)
