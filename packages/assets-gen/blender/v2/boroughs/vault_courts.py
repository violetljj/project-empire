"""On the examination stair the imperial seal takes the shape of a coin.
On the terraces, a band of turquoise gold-workers' lozenges marks the vault.
"""
import east_asia_roofs as roof
import meso_sun_stone as sun
from bastion_standards import standard
from keep_stone import courses, loopholes, oblong
from vault_balance import chest, seal, weigh


def guardian(k,x,y,z):
    """Crouching stone guardian on a low base: swept mane, paws and short muzzle."""
    k.box((x,y,z+.066),(.35,.383,.144),'stone')
    k.box((x,y,z+.154),(.382,.423,.057),'chalk')
    sun.taper(k,x,y+.042,z+.166,.301,.341,.304,'quarry',.042,.055)
    for s in (-1,1):
        k.box((x+s*.089,y-.109,z+.244),(.097,.136,.126),'lime')
        k.box((x+s*.111,y-.038,z+.511),(.079,.087,.153),'stone')
    k.drum((x,y-.064,z+.347),.16,.182,.136,8,'sill')
    k.drum((x,y-.064,z+.438),.187,.116,.122,8,'lime')
    k.box((x,y-.189,z+.436),(.148,.107,.111),'quarry')
    for s in (-1,1):
        k.box((x+s*.071,y-.202,z+.487),(.042,.034,.031),'tar')
    k.box((x,y-.239,z+.453),(.066,.034,.046),'stone')


def ingot_hall(k):
    x,y=.0,.473
    roof.plinth(k,x,y,2.642,1.834,.326)
    court=oblong(x,y,1.089,.709,.119)
    courses(k,court,[(.313,.114,None),(.621,.043,'stone'),(.715,.057,'chalk'),
                     (.778,.009,'stone'),(1.189,.009,'snow')])
    loopholes(k,court,.009,1.189,1.82,[0,0,3,0,4,0,3,0],.157,.352,'snow','stone')
    courses(k,court,[(1.82,.009,None),(1.904,.038,'tar'),
                     (1.961,.068,'cut'),(2.091,.109,'oxblood')],top=True)
    for s in (-1,1):
        for j in (0,1,2):
            t=y+.611*(j-1)
            roof.post(k,s*1.129,t,.329,2.101,size=.107,ornate=(j==0))
        for t in (y-.308,y+.308):
            roof.screen(k,1.112*s,t,1.069,.363,.568,side=s,paper='tar',wood='oak')
            k.box((1.156*s,t,.854),(.109,.509,.062),'oxblood')
            k.box((1.153*s,t,1.804),(.141,.544,.048),'cut')
        for t in (-1,1):
            k.box((s*.567,y+t*.679,1.197),(.151,.138,1.602),'oxblood')
            k.box((s*.567,y+t*.679,1.716),(.192,.189,.067),'cut')
        guardian(k,s*.766,-.443,.323)
        k.box((s*.906,-.262,1.429),(.327,.142,.763),'tar')
        standard(k,'east_asia',(s*.907,-.414,1.834),.351,.726)
        roof.lamp(k,s*1.229,-.223,2.068,.396)
    roof.tiles(k,(x,y,2.106),2.811,1.895,.873,.175,'jade',detail=2,gilt=True)
    # A stone hatch stays shut under the shallow inspection roof.
    k.box((x,-.296,.988),(1.141,.171,1.381),'tar')
    k.box((x,-.331,1.529),(1.379,.334,.171),'oxblood')
    k.box((x,-.377,1.606),(1.488,.383,.059),'cut')
    roof.tiles(k,(x,-.409,1.642),1.595,.711,.296,.071,'coal',detail=0)
    for j in range(-3,4):
        k.box((j*.179,-.422,1.542),(.064,.201,.082),'cut')
    seal(k,.0,-.374,.336,.921,1.041,wood='oxblood',plate='tar',round_key=False)
    sun.stairs(k,.0,-1.229,.034,.844,.707,.307,5,.086)
    standard(k,'east_asia',(.0,1.287,1.788),.606,.862,(-1.,0.))
    weigh(k,.883,-1.077,h=1.351,arm=.392,stone='stone',wood='oxblood')
    chest(k,-.934,-1.036,angle=-.425,wood='oxblood')


def inlay(k, x, y, z, scale):
    """A continuous bevel set into the splayed face of the central lintel."""
    def diamond(s, d):
        return [(x+u*s, y-d-.632*v*s, z+v*s) for u, v in
                ((0., -.724), (1., 0.), (0., .724), (-1., 0.))]

    a, b, c = diamond(scale, -.009), diamond(.78*scale, .016), diamond(.419*scale, .025)
    k.join(a, b, 'sand')
    k.join(b, c, 'peacock')
    k.panel(c, 'gold')


def grating(k, x, y, z, sign):
    """A lintelled slit, cut through the side of a thick battered wall."""
    def p(a, d, h):
        return x+sign*d, y+sign*a, z+h

    # Counterclockwise as seen from outside the chamber.
    def frame(w, h, d):
        return [p(u*w, d, v*h) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    outside = frame(.185, .405, 0.)
    inside = frame(.123, .312, .074)
    cut = frame(.083, .259, .052)
    root = frame(.059, .207, -.075)
    k.join(frame(.184, .397, -.136), outside, 'quarry')
    k.join(outside, inside, 'chalk')
    k.join(inside, cut, 'sill')
    k.join(cut, root, 'quarry')
    # Narrow bars behind the splay and a drip groove over the opening.
    for u in (-.037, .037):
        k.beam(p(u, -.047, -.25), p(u, -.047, .25), .019, .022, 'copper')
    k.beam(p(-.181, .02, .391), p(.181, .02, .391), .114, .069, 'fossil')


def openwork(k, y, z):
    """A pierced, bevelled jade countermark, braced between the two ears.

    The bright inner lip and dark soffit surround open sky. The shape on a
    foreshortened roof is legible without a decal or a closed coloured disc.
    """
    contour = [(0., -.466), (.397, -.102), (.391, .086), (.0, .489),
               (-.391, .086), (-.397, -.102)]
    def rim(scale, v):
        return [(scale*u, y+v, z+scale*h) for u, h in contour]

    layers = [(.40, .096), (.83, .096), (1., .057), (1., -.057), (.868, -.139),
              (.660, -.141), (.607, -.152), (.443, -.151), (.395, -.091), (.40, .096)]
    for a, b, tone in zip(layers, layers[1:],
                          ('gold', 'fossil', 'quarry', 'sand', 'peacock', 'cut', 'gold', 'cut', 'sill')):
        k.join(rim(*a), rim(*b), tone)
    for s in (-1, 1):
        # The bending ribs lean IN, away from the skyline of a step pyramid.
        for i in range(3):
            x = .39+.217*i
            w = .237-.023*i
            h = .705-.119*i+.055*(i == 2)
            low = z-.404
            curve = ((x, .0), (x+w, .0), (x+w-.016, h*.53), (x+.095, h*.948),
                     (x-.052, h), (x-.181, h*.841), (x-.072, h*.587))
            points = [(s*u, y+.134, low+v) for u, v in curve]
            k.extrude(points[::s], (.0, -.252, .0), ('chalk', 'lime', 'quarry')[i])
            for side in (-1, 1):
                at = y+side*.113+.008
                facing = -s*side
                prev = None
                for size, tone in ((.79, None), (.63, 'peacock'), (.34, 'copper')):
                    edge = [(s*(x+.02+(u-x-.02)*size), at, low+h*.57+(v-h*.57)*size)
                            for u, v in curve][::facing]
                    if prev:
                        k.join(prev, edge, tone)
                    at += side*.027
                    prev = edge
                k.panel(prev, 'gold')
        k.beam((s*.177, y, z-.322), (s*.378, y, z-.296), .158, .111, 'sill')
        k.drum((s*.229, y, z-.404), .119, .085, .139, 7, 'copper')


def sun_steps(k):
    """The assay house. A low, dark strongroom under a hollow stone comb."""
    # A single sloped course, split where the flight meets the old platform.
    sun.taper(k, .0, .38, .014, 2.785, 1.936, .167, 'sill', .043, .152)
    sun.taper(k, .0, .38, .160, 2.69, 1.821, .321, 'quarry', .114, .152)
    sun.taper(k, .0, .38, .455, 2.553, 1.704, .113, 'fossil', .014, .128)
    sun.stairs(k, .0, -1.376, .032, .867, .969, .538, 6, .066)
    # Door set back at the end of a shaded landing. Keep the scale behind
    # the right jamb low enough to see the latch from the game camera.
    sun.taper(k, .0, .611, .563, 2.16, 1.165, 1.154, 'sill', .028, .123)
    k.box((.0, -.017, 1.05), (1.126, .231, 1.017), 'shade')
    seal(k, 0., -.118, .583, .858, .934, wood='tar', plate='copper')
    for s in (-1, 1):
        sun.taper(k, s*.82, -.151, .553, .661, .591, 1.015, 'lime', .065, .083)
        # Sloped shoulders, interrupted by the portal instead of a stack
        # across the whole façade. The fabric sits off the stone face.
        sun.taper(k, s*.842, -.217, .551, .669, .528, .178, 'quarry', .057, .063)
        sun.taper(k, s*.793, -.217, 1.388, .586, .481, .236, 'chalk', -.077, .055)
        sun.taper(k, s*.777, -.197, 1.592, .717, .676, .109, 'peacock', -.019, .063)
        standard(k, 'meso_sun', (s*.82, -.581, 1.569), .388, .699)
        for j in range(3):
            grating(k, s*1.094, .19+j*.371, 1.094, s)
        for a in (.062, 1.009):
            sun.taper(k, s*1.109, a, .555, .235, .252, .246, 'sand', .051, .063)
            k.box((s*1.1, a, 1.53), (.146, .195, .092), 'copper')
        # The scuppers are grooved channels with two cheeks and a lip.
        for x in (s*.644, s*.798):
            k.beam((x, 1.137, .748), (x, 1.326, .136), .074, .083, 'chalk')
        k.beam((s*.721, 1.107, .675), (s*.721, 1.296, .131), .147, .069, 'stone')
    sun.taper(k, .0, -.094, 1.516, 1.119, .588, .239, 'sill', -.151, .073)
    for i in range(-2, 3):
        inlay(k, .242*i, -.494, 1.684, .105)
    standard(k, 'meso_sun', (.0, 1.263, 1.566), .468, .684, (-1., 0.))
    # Wide sun-break overhang with a shadow underneath. Water leaves to
    # either side of the crest where the low roof turns down to the eaves.
    sun.taper(k, .0, .341, 1.69, 2.379, 1.741, .178, 'quarry', -.125, .142)
    sun.taper(k, .0, .34, 1.853, 2.689, 2.025, .089, 'fossil', .013, .168)
    sun.taper(k, .0, .337, 1.927, 2.419, 1.823, .277, 'clay', .34, .132)
    sun.taper(k, .0, .489, 2.084, 2.163, .637, .179, 'sill', .043, .113)
    for s in (-1, 1):
        for i in range(6):
            x = s*(.074+.171*i)
            k.beam((x, .251, 2.217), (1.161*x, -.513, 1.928), .059, .068, 'terra', bevel=True)
        sun.agave(k, s*1.187, -.369, .49, r=.173)
    openwork(k, .476, 2.649)
    weigh(k, .974, -1.017, arm=.349, angle=-.629, h=1.609, stone='sill')
    chest(k, -.907, -1.048, angle=-.291, wood='tar')
