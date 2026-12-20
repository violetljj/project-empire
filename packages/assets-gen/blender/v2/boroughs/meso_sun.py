"""Solar wards. The arcades below the pierced sun are a market, never a temple."""
from math import cos, sin, tau

from meso_sun_court import court
from meso_sun_homes import house
from meso_sun_masons import staircase as stairs
from meso_sun_lane import hanging, palm
from meso_sun_reeds import canopy
from meso_sun_stone import agave, banner, basket, pier, taper


def _solar_eye(k, x, y, z):
    """A stone voussoir ring with thin hammered collars and two lengths of copper ray."""
    def point(r, a, t):
        return (x+.81*r*cos(a), y+t, z+.81*r*sin(a))

    step = tau/16
    for i in range(16):
        a = step*i
        b, c = a-step*.489, a+step*.489
        m = ('sand', 'lime', 'sand', 'chalk', 'lime')[i % 5]
        depth = .078+.005*cos(3*i)
        k.extrude([point(.296, b, depth), point(.448, b, depth),
                   point(.448, c, depth), point(.296, c, depth)], (0, -2*depth, 0), m)
        # The continuous hammered rings need no internal joint faces.
        for r, s, metal in [(.275, .303, 'gold'), (.429, .46, 'copper')]:
            t, u = a-step*.5, a+step*.5
            rim = [point(r, t, -.086), point(s, t, -.086), point(s, u, -.086), point(r, u, -.086)]
            rear = [(x, v+.172, h) for x, v, h in rim]
            k.panel(rim, metal)
            k.panel(rear[::-1], metal)
            j = 1 if r > .4 else 3
            k.panel((rim[j], rear[j], rear[(j+1) % 4], rim[(j+1) % 4]), metal)
        # A folded fluted spear head on the quarter hours; blunt shorter rays elsewhere.
        peak = .669 if i % 4 == 0 else (.604 if i % 2 == 0 else .532)
        root = [point(.448, a-.085, 0), point(.46, a, -.055),
                point(.448, a+.085, 0), point(.46, a, .055)]
        tip = point(peak, a, 0)
        for j in range(4):
            k.panel([root[j], root[j-1], tip], 'gold' if j % 2 else 'spice')


def _herbalist(k):
    # The herbalist stands at (-.147, -.462, 1.49). His feet and working
    # reach are fixed by the client, in front of the shade, not under a post.
    taper(k, -.044, .193, 1.284, 2.644, 2.007, .091, 'sill', -.029, .287)
    taper(k, -.044, .193, 1.375, 2.728, 2.048, .115, 'plaster', .012, .297)
    k.beam((1.228,-.117,1.523),(1.228,.991,1.523),.111,.084,'quarry')
    for x in (-1.153,-.273):
        for y in (.092,.947):
            k.beam((x,y,1.49),(x,y,2.168),.096,.092,'oak')
            k.box((x,y,1.585),(.147,.149,.189),'lime')
            k.beam((x,y,1.903),(x-.423*(x+.714),y,2.177),.057,.058,'cut')
        k.beam((x,-.064,2.172),(x,1.121,2.172),.076,.094,'oak')
    k.box((-.714,.085,2.176),(1.107,.129,.101),'cut')
    palm(k,-.715,.512,2.198,1.409,1.487,.487,.724,rows=2)
    # Woven drying trays in the shade. A handful of herbs sit in the sun.
    k.box((-.721,.814,1.52),(.892,.318,.061),'reed')
    for u in (-1.013,-.719,-.427):
        k.shrub(u,.783,1.561,.122,'straw')
    # The merchant bends over the drying bed, with a clear approach on the right.
    k.box((-.592,-.728,1.549),(.82,.156,.121),'lime')
    for x in (-.866,-.663,-.461):
        k.shrub(x,-.734,1.616,.132,'straw')
    agave(k,-.973,-.332,1.491,.206)
    k.pot(-.681,-.435,1.49,.125,.197,'clay')
    k.shrub(-.688,-.434,1.681,.167,'blossom')
    k.shrub(-1.174,-.415,1.526,.197,'straw')
    banner(k,-1.119,.028,2.174,.268,.391)
    # A two-legged sign throws a circular shaft of light through the shop.
    # One side is rigged to a cotton sail over the pots of medicinal dyes.
    for u in (.242,1.008):
        taper(k,u,.651,1.49,.223,.296,.476,'plaster',.032)
        k.beam((u,.649,1.941),(u,.649,2.455),.109,.133,'jade')
        k.box((u,.646,2.438),(.156,.172,.086),'gold')
        k.beam((u,.735,1.984),(u,1.049,1.501),.055,.056,'cut')
    _solar_eye(k,.625,.644,2.435)
    k.beam((.074,.649,1.989),(1.182,.649,1.989),.116,.083,'cut')
    for x in (.312,1.157):
        k.beam((x,-.292,1.487),(x,-.313,1.804),.058,.058,'oak')
        k.beam((x,-.313,1.787),(x-.045,.183,1.796),.041,.042,'cut')
        k.beam((x-.045,.183,1.796),(x-.088,.643,1.952),.041,.042,'cut')
    k.beam((.143,-.302,1.786),(1.221,-.302,1.786),.035,.035,'cut')
    canopy(k,.691,.173,2.001,1.116,.972,.148,'turquoise','linen',widths=2)
    for i,m in enumerate(('clay','jade','sand')):
        k.pot(.423+.253*i,-.184,1.49,.123-.021*(i%2),.217+.024*(i%2),m)
    k.shrub(1.019,-.59,1.521,.195,'straw')


def _stalls(k):
    # Deep open bays. Leave a third of the frontage clear, with daylight
    # all the way through to the broad ladder at the back of the arcade.
    for x in (-1.178,-.411,.452,1.119):
        pier(k,x,-.457,.276,1.008,.164)
        taper(k,x,.867,.276,.207,.219,.862,'lime',.036)
        k.box((x,.867,1.197),(.234,.222,.151),'sill')
        k.beam((x,-.673,1.231),(x,1.098,1.231),.154,.105,'oak')
    for y in (-.543,.934):
        k.beam((-1.331,y,1.227),(1.238,y,1.227),.147,.106,'cut')
    for x in (-.169,.191):
        k.beam((x,1.447,.047),(x,1.168,1.613),.052,.047,'cut')
    for i in range(9):
        k.box((.011,1.418-i*.029,.208+i*.157),(.452,.062,.053),'oak')
    # Offset the two independent stalls. One shades ripe produce right to
    # the curb, the other lets long woven samples turn in the light.
    for x,reach,fall,mat in ((-.824,.751,.274,'madder'),(.823,.597,.148,'honey')):
        for u in (x-.405,x+.405):
            k.beam((u,-.51,.849),(u,-.539-reach,1.284-fall),.043,.043,'oak')
            k.beam((u,-.533,1.247),(u,-.539-reach,1.266-fall),.042,.041,'cut')
        k.beam((x-.519,-.539-reach,1.284-fall),(x+.496,-.539-reach,1.284-fall),.038,.038,'cut')
        canopy(k,x,-.531-reach*.5,1.348,1.029,reach,fall,mat,'linen',widths=2)
        for u in (x-.252,x+.252):
            k.beam((u,-.949,.276),(u,-.575,.563),.064,.057,'oak')
            k.beam((u,-.575,.276),(u,-.949,.563),.057,.056,'cut')
        k.box((x,-.788,.564),(.696,.417,.051),'cut')
    for x,y,r,mat in ((-1.057,-.839,.124,'turf'),(-.678,-.81,.185,'spice'),
                      (-.699,-1.144,.149,'turf')):
        basket(k,x,y,.276 if y < -1 else .591,r,mat)
    k.pot(-1.104,-1.132,.276,.128,.256,'clay')
    for j,(mat,edge) in enumerate((('indigo','honey'),('turquoise','linen'),('wine','honey'))):
        x = .602+.216*j
        hanging(k,x,-1.012,.614,.211,.283-.043*j,mat,edge,folds=3)
        k.beam((x,-.956,.664),(x,-.641,.664),.134,.132,mat,bevel=True)
    k.pot(-1.034,.431,.276,.189,.402,'jade')
    k.pot(.752,.431,.276,.189,.402,'sand')
    k.pot(.979,.172,.276,.147,.245,'clay')
    agave(k,1.187,-1.162,.275,.179)


def market(k):
    taper(k,0,.11,.032,2.814,2.447,.175,'sill',.029,.25)
    taper(k,0,.107,.207,2.789,2.494,.069,'chalk',.008,.227)
    stairs(k,0,-1.469,.04,.673,.344,.236,4,.099)
    for x in (-.904,.868):
        taper(k,x,-1.095,.039,.924,.451,.24,'lime',.022,.096)
    _stalls(k)
    _herbalist(k)


def build(k, role, variant):
    if role == 'sun_pyramid':
        from meso_sun_pyramid import precinct
        precinct(k, variant)
    elif role == 'market':
        market(k)
    elif role == 'house':
        house(k, variant)
    else:
        court(k, variant)
