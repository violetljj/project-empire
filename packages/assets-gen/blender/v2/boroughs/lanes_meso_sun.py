"""Two solar families: the bent canes of the mat weavers and the nursery steps."""
from math import cos, sin, pi

from meso_sun_gardens import cascade, tuft
from meso_sun_homes import _landing, _porch
from meso_sun_lane import casa, hanging
from meso_sun_masons import cornice
from meso_sun_reeds import blind, canopy
from meso_sun_stone import agave, banner, basket, coping, pier, taper


def _bent_reed(k, x, y, z, w, d, rise, across=False):
    """A pair of bent hoops under a continuous mat. Leave a ventilated
    crescent above the lime gable, behind the outermost hanging fringe."""
    def point(i, v, lift=0.):
        a = (i/12-.5)*pi
        u = (.5*w+lift)*sin(a)
        h = z+(rise+lift)*cos(a)-.038*(1-v*v)
        b = v*d*.5
        return (x-b, y+u, h) if across else (x+u, y+b, h)

    for end in (-1, 1):
        rim = [point(i, end*.824, -.057) for i in range(13)]
        gable = [point(i, end*.824, -.136) for i in range(13)]
        k.panel(rim if end==1 else rim[::-1], 'shade')
        # Recess behind pale infill. Narrow openings follow the hoop.
        lip = [point(i, end*.839, -.154) for i in range(13)]
        k.panel(lip if end==1 else lip[::-1], 'plaster')
        for i in range(1, 12, 2):
            k.beam(gable[i], rim[i], .047, .059, 'cut')
        for i in range(12):
            k.beam(point(i, end, -.031), point(i+1, end, -.031), .054, .07, 'oak')
    for i in range(12):
        for a, b in ((-.98, 0.), (0., .98)):
            k.panel([point(i,a), point(i+1,a), point(i+1,b), point(i,b)], 'reed')
        for j in range(2):
            u = i+j*.5
            m = ('reed', 'straw', 'reed', 'cut', 'reed')[(i*13+j)%5]
            for t in (-1, 1):
                a = point(u, .976*t)
                b = point(u+.5, .976*t)
                c = point(u+.258, (1.012+.029*sin(i*9+j))*t, .034)
                p = point(u+.248, 0., .032)
                k.panel([a,b,c] if t<0 else [c,b,a], 'cut')
                for f in ([a,c,p,point(u,0.)], [c,b,point(u+.5,0.),p]):
                    k.panel(f if t<0 else f[::-1], m)
    for v in (-.86, -.296, .318, .86):
        band = .028/d
        for i in range(12):
            k.sheet([point(i,v-band,.046), point(i+1,v-band,.046),
                     point(i+1,v+band,.046), point(i,v+band,.046)], 'oak')
    for i in (0, 12):
        k.beam(point(i,-1.), point(i,1.), .084, .085, 'cut', bevel=True)
        for j in range(15):
            a = point(i, j*.132-.99)
            b = point(i, j*.132-.86)
            c = point(i, j*.132-.916, .021)
            k.sheet([a, b, (c[0], c[1], c[2]-.099-.025*sin(j*8))], 'reed' if j%3 else 'cut')


def _rolls(k, x, y, z, n):
    """Upright rolls of patterned reed matting tied by two hemp bands."""
    for j in range(n):
        u = x+j*.139
        h = .439+.074*cos(7*j+3)
        k.drum((u,y,z), .067, .061, h, 8, 'reed' if j%2 else 'cut')
        k.drum((u,y,z+h), .044, .044, .008, 8, 'tar')
        for t, m in ((.23,'oxblood'), (.77,'jade')):
            k.drum((u,y,z+h*t), .072, .072, .036, 8, m)


def _mat_house(k):
    _landing(k, .157, entry=-.258)
    casa(k, -.308, .16, .157, 1.076, 1.312, .764, -.258, .328)
    _bent_reed(k, -.309, .135, .917, 1.222, 1.532, .551)
    banner(k, -.677, -.548, .877, .224, .338)
    k.beam((-.677, -.587, .877), (-.677, -.323, .877), .049, .046, 'oak')
    for i in range(3):
        x = -.246+.089*i
        k.extrude([(x, -.504, 1.018), (x+.041,-.504,1.076),
                   (x, -.504,1.134), (x-.041,-.504,1.076)],
                  (0, -.027, 0), 'clay' if i!=1 else 'jade')
    # Reed sheaves lean against a pegged frame. A half-finished rush mat
    # spills past the lower bar onto the shaded side of the landing.
    for x in (.364, .823):
        k.beam((x, -.413, .157), (x, .447, .914), .057, .048, 'oak')
        k.beam((x, .539, .157), (x, .367, .858), .054, .053, 'oak')
    for y, z in ((-.334, .224), (.381,.856)):
        k.box((.594, y, z), (.627, .058, .062), 'cut')
    for i in range(10):
        y = -.341+i*.076
        k.box((.594, y, .262+.067*i), (.424, .073, .079),
              ('reed','madder','reed','cut','reed','reed','jade')[i%7])
    for i in range(6):
        x = .396+.079*i
        k.beam((x, -.371, .288), (x, .403, .953), .017, .021, 'straw')
    _rolls(k, .424, -.539, .157, 3)
    basket(k, .163, -.538, .157, .126)
    k.pot(-.689, -.773, .042, .111, .194, 'clay')
    tuft(k, .763, .661, .157, .208, 'straw')
    agave(k, .722, -.789, .043, .158)


def _hammock(k, x, y, z, w, sag):
    def point(i, j):
        u = i/8
        return (x+w*(u-.5), y+j*.184*sin(pi*u), z-(sag-.091*j*j)*sin(pi*u))
    for i in range(1, 7):
        for j in range(6):
            a,b = j/3-1., (j+1)/3-1.
            k.sheet([point(i,a), point(i+1,a), point(i+1,b), point(i,b)],
                    ('honey','madder','linen','linen','madder','honey')[j])
    for i, edge in ((0,1),(8,7)):
        for j in range(7):
            k.beam(point(i,0.), point(edge,j/3-1.), .015, .014, 'linen')


def _hammock_house(k):
    _landing(k, .204, entry=.116)
    casa(k, -.02, .416, .204, 1.612, .833, .911, .116, .341, 'turquoise')
    blind(k, -.417, .028, .468, .328, .238)
    cornice(k, -.021, .391, 1.107, 1.702, .936, .099, waist='oak')
    _bent_reed(k, -.004, .346, 1.203, 1.136, 1.776, .616, across=True)
    # The open sleeping porch hangs off the sunny wall, at right angles
    # to the long roof. The door sits in the break between the two posts.
    for x in (-.784, -.133, .789):
        for y in (-.517, -.045):
            k.box((x, y, .663), (.068, .071, .92), 'oak')
            k.box((x, y, .305), (.116, .124, .215), 'stone')
        k.beam((x, -.633, 1.143), (x, .037, 1.143), .068, .082, 'cut')
    k.box((-.013,-.524,1.122), (1.732,.079,.088), 'oak')
    for i in range(6):
        k.box((-.018, -.583+i*.084, 1.206), (1.699, .081, .063), 'cut' if i%2 else 'oak')
    _hammock(k, -.013, -.49, 1.552, 1.506, .277)
    for x in (-.766,.74):
        k.beam((x,-.49,1.209), (x,-.49,1.634), .063, .065, 'oak')
        k.beam((x,-.49,1.512), (x,-.034,1.212), .038, .043, 'cut')
    banner(k, .725, -.589, 1.149, .227, .374)
    _rolls(k, -.657, -.422, .204, 3)
    hanging(k, -.413, -.563, 1.191, .371, .403, 'turquoise', 'linen')
    cascade(k, -.692, -.625, 1.239, .132)
    k.pot(.532, -.367, .204, .124, .259, 'jade')
    agave(k, -.767, -.815, .043, .154)
    tuft(k, .716, -.779, .043, .177, 'rose')


def _guild_house(k):
    _landing(k, .24, entry=-.328)
    casa(k, -.327, .25, .24, 1.035, 1.153, .834, -.328, .354, 'jade')
    cornice(k, -.327, .201, 1.056, 1.139, 1.331, .106)
    casa(k, -.334, .244, 1.162, .969, 1.101, .588, -.345, .427, 'jade', window=True)
    _bent_reed(k, -.332, .177, 1.748, 1.133, 1.432, .431)
    # Low second arch over a separate street stall. The entrance to the
    # upper house stays visible under the deep lip of the left roof.
    for y in (-.454,.678):
        for x in (.275,.806):
            pier(k, x, y, .24, .899, .106)
        k.box((.534,y,1.153), (.711, .116, .083), 'oak')
    for x in (.251,.834):
        k.beam((x,-.583,1.193), (x,.79,1.193), .086, .089, 'cut')
    _bent_reed(k, .545, .099, 1.221, .706, 1.514, .397)
    hanging(k, .498, -.504, 1.154, .335, .409, 'turquoise','straw')
    _rolls(k, .331, -.248, .24, 4)
    k.box((.543,.302,.412), (.507,.448,.344), 'oak')
    for j in range(5):
        k.box((.543,.31,.613+.056*j), (.446,.381,.055),
              ('reed','madder','reed','linen','reed')[j])
    banner(k, -.692, -.492, 1.152, .213, .376)
    k.pot(.019,-.489,.24,.112,.224,'sand')
    agave(k,.641,-.771,.042,.185)
    tuft(k,-.755,-.759,.042,.172,'straw')


def _bed(k, x, y, z, width, bloom):
    taper(k, x, y, z, width, .298, .134, 'terra', -.017)
    k.box((x,y,z+.136), (width+.062,.364,.053), 'potsherd')
    k.box((x,y,z+.166), (width-.016,.278,.023), 'loam')
    n = max(2, round(width/.237))
    for i in range(n):
        u = x+width*((i+.5)/n-.5)
        v = y+.039*sin(i*7)
        if i%2:
            k.shrub(u, v, z+.172, .146, bloom)
        else:
            tuft(k, u, v, z+.172, .141+.017*cos(i*5), bloom)


def _arbour(k, x, y, z, width, depth, height, pitch):
    # Open rafters run across the short direction; the rope lashings
    # and a pair of braces carry the vines without an opaque roof panel.
    for s in (-1,1):
        a = x+s*width*.5
        for t in (-1,1):
            b = y+t*depth*.5
            h = height+pitch*t*.5
            k.box((a,b,z+h*.5), (.063,.064,h), 'oak')
            k.box((a,b,z+.08), (.124,.121,.161), 'stone')
            k.box((a,b,z+h-.064), (.076,.073,.061), 'reed')
            k.beam((a,b,z+h-.22), (a-.148*s,b,z+h), .042,.038,'cut')
        k.beam((a,y-depth*.5,z+height-.5*pitch), (a,y+depth*.5,z+height+.5*pitch),
               .075,.063,'oak')
    for i in range(7):
        b = y+depth*(i/6-.5)
        k.box((x,b,z+height+pitch*(i/6-.5)+.041), (width+.183,.058,.057),'cut')
    for i in range(8):
        t = i/7-.5
        a = x+(.34*width if i<5 else -.41*width)+.084*sin(11*i)
        k.shrub(a,y+t*depth,z+height+pitch*t+.051,.17+.031*cos(7*i),
                'rose' if i%3 else 'straw')
    cascade(k,x+.347*width,y-depth*.5-.04,z+height-pitch*.5+.116,.183)


def _nursery(k):
    _landing(k, .163, entry=.287)
    casa(k,.176,.358,.163,1.309,.943,.912,.287,.326,'jade')
    cornice(k,.184,.341,1.064,1.412,1.039,.113)
    blind(k,-.117,-.088,.51,.225,.225)
    _bed(k,.265,.556,1.177,.971,'straw')
    for j in range(3):
        u = .162+j*.227
        k.drum((u,.137,1.177),.063,.093,.098,7,'terra')
        k.drum((u,.137,1.275),.084,.082,.008,7,'loam')
        agave(k,u,.137,1.282,.074+.024*sin(5*j))
    coping(k,.214,-.115,1.177,1.198,.105,.081,6)
    _arbour(k,-.491,-.239,.163,.551,.676,.979,.285)
    _bed(k,-.509,-.384,.163,.532,'rose')
    banner(k,.672,-.23,1.107,.217,.355)
    k.beam((.672,-.235,1.107),(.672,.016,1.107),.043,.046,'cut')
    k.pot(.746,-.474,.163,.117,.231,'sand')
    agave(k,.746,-.474,.385,.156)
    for j in range(3):
        k.pot(-.632+j*.196,-.807,.041,.089,.137,'clay')
    tuft(k,-.699,.56,.163,.216,'blossom')


def _flower_steps(k):
    _landing(k,.195,entry=-.143)
    casa(k,-.248,.332,.195,1.163,.99,.872,-.143,.343,'oxblood')
    cornice(k,-.243,.336,1.047,1.221,1.093,.124)
    # An open-sided propagation shed above a dark pocket for storing pots.
    # Move from deep shade to full sun in three steps along the east wall.
    _arbour(k,-.283,.359,1.171,.918,.825,.485,.203)
    for i, colour in enumerate(('blossom','straw','rose')):
        y, h = -.419+.447*i, .318+i*.273
        taper(k,.599,y,.195,.526,.464,h,'lime',.03)
        _bed(k,.603,y,.195+h,.454,colour)
    _bed(k,-.317,.364,1.171,.599,'herb')
    canopy(k,-.225,-.412,1.173,1.144,.571,.159,'jade','linen',widths=4)
    _porch(k,-.23,-.591,.195,.973,.784)
    for u in (-.72,.26):
        k.beam((u,-.711,.971),(u,-.136,1.122),.049,.054,'cut')
    banner(k,-.693,-.703,.967,.208,.367)
    k.pot(-.557,-.344,.195,.133,.243,'clay')
    k.pot(-.772,-.787,.042,.098,.196,'jade')
    agave(k,.67,-.783,.042,.184)


def _garden_bridge(k):
    _landing(k,.234,entry=.066)
    casa(k,.013,.391,.234,1.674,.887,.853,.066,.38,'jade')
    for x in (-.724,-.251,.746):
        pier(k,x,-.456,.234,.794,.127)
    taper(k,.002,.143,1.014,1.691,1.329,.083,'quarry',-.027)
    cornice(k,.007,.132,1.097,1.801,1.422,.115,'chalk','jade')
    # A garden bridge rises above a deep, cool arcade. The upper garden
    # is open on three sides, with a small shaded room tucked at the back.
    casa(k,-.404,.418,1.212,.758,.691,.564,-.398,.317,'jade',window=True)
    cornice(k,-.413,.409,1.757,.848,.789,.1)
    _bed(k,-.396,.418,1.857,.617,'rose')
    _arbour(k,.147,-.266,1.212,1.219,.446,.704,.148)
    _bed(k,.445,.442,1.212,.647,'blossom')
    _bed(k,-.163,-.319,1.212,.571,'straw')
    cascade(k,-.427,-.594,1.408,.201)
    banner(k,.737,-.607,1.181,.241,.433)
    k.pot(-.519,-.243,.234,.112,.269,'terra')
    agave(k,-.519,-.243,.486,.139)
    basket(k,.534,-.413,.234,.157,'sage')
    tuft(k,-.677,-.776,.042,.196,'rose')


def build(k, variant):
    builders = {'tier1e': _mat_house, 'v5': _hammock_house, 'tier3e': _guild_house,
                'tier1f': _nursery, 'v6': _flower_steps, 'tier3f': _garden_bridge}
    builders[variant](k)
