"""Plate on wooden lasts and the handgonne carriage in the fitting yard."""
from math import cos, sin, tau

from furnace_yards_iron import barrel_x, felloe


def _barrels(k):
    # The bores stay hollow in profile. The tubes are unstocked, pinned to
    # the carriage for fitting, rather than a sixth siege unit on the map.
    for j in range(5):
        x = .535+.079*(j-2)
        def ring(t,r):
            return [(x+r*cos(i*tau/9),-.298-t+.234*r*sin(i*tau/9),
                     .293+.247*t+.971*r*sin(i*tau/9)) for i in range(9)]
        low = ring(0.,.024)
        k.panel(low[::-1],'iron')
        for t,r,m in ((.047,.039,'iron'),(.081,.039,'sand'),(.085,.032,'iron'),
                      (.504,.032,'iron'),(.515,.038,'sand'),(.554,.038,'iron'),
                      (.554,.022,'sand'),(.492,.021,'shade')):
            high = ring(t,r)
            k.join(low,high,m)
            low = high
        k.panel(low,'shade')
    for t in (.119,.424):
        z = .293+.247*t
        k.beam((.326,-.298-t,z-.044),(.744,-.298-t,z-.044),.081,.066,'cut')
        k.beam((.323,-.298-t,z+.031),(.746,-.298-t,z+.031),.042,.022,'iron')
        for x in (.332,.738):
            k.beam((x,-.298-t,z-.067),(x,-.298-t,z+.052),.035,.036,'iron')


def carriage(k):
    _barrels(k)
    for side in (-1,1):
        x = .535+.246*side
        y,z,r = -.574,.259,.222
        felloe(k,x,y,z,r,.035,.056,'iron','cut',14)
        for i in range(8):
            a = tau*i/8+.119
            k.beam((x,y+.022*cos(a),z+.022*sin(a)),(x,y+.198*cos(a),z+.198*sin(a)),
                   .024,.026,'oak')
        barrel_x(k,x,y,z,.061,.091,'cut',8)
        barrel_x(k,x+side*.046,y,z,.045,.044,'iron',8)
        # Tapered timber trails carry the weight even with the wheels off.
        u = .535+.161*side
        k.beam((u,-.778,.342),(u,-.377,.238),.061,.062,'oak',True)
        k.beam((u,-.46,.264),(.535+.096*side,-.128,.062),.067,.062,'oak',True)
    barrel_x(k,.535,-.574,.259,.034,.659,'tar')


def _plate(k,y,tall):
    """Displayed cuirasses: pronounced keel, rolled collar and tassets."""
    x = .693
    def ring(z,d,w):
        return [(x+d*(cos(a)+.18*max(0.,cos(a))**5),y+w*sin(a),z)
                for i in range(10) for a in [i*tau/10]]
    low = ring(.31,.089,.126)
    k.panel(low[::-1],'iron')
    for h,d,w,m in ((.339,.088,.119,'sand'),(.352,.079,.11,'iron'),
                    (.387,.081,.111,'iron'),(.419,.069,.096,'sand'),
                    (.458,.086,.108,'iron'),(.558,.104,.132,'iron'),
                    (.621,.082,.144,'iron'),(.659,.049,.068,'smoke'),
                    (.69,.054,.072,'iron')):
        top = ring(h,d,w)
        k.join(low,top,m)
        low = top
    k.panel(low,'shade')
    for side in (-1,1):
        v = y+.113*side
        k.drum((x,v,.538),.052,.066,.06,8,'iron')
        k.dome((x,v,.594),.066,.062,8,'smoke',3)
    k.beam((x+.098,y,.478),(x+.126,y,.556),.009,.008,'sand')
    k.beam((x+.126,y,.556),(x+.067,y,.655),.008,.009,'sand')
    if tall:
        # A sallet rests on one of the two wooden neck blocks.
        k.drum((x,y,.688),.043,.043,.063,7,'cut')
        k.drum((x,y,.719),.095,.078,.049,10,'iron')
        k.drum((x,y,.768),.074,.074,.023,10,'shade')
        k.dome((x,y,.789),.086,.091,10,'iron',3)
        k.drum((x+.022,y,.785),.092,.081,.022,10,'smoke')


def fittings(k):
    """Leave gaps between the racks so the aisle stays open to the yard."""
    for y in (.051,.475):
        k.beam((.693,y,.032),(.693,y,.679),.073,.065,'oak',True)
        k.beam((.693,y-.123,.071),(.693,y+.123,.071),.104,.077,'oak')
        _plate(k,y,y>.3)
    # A spare carriage wheel, pegged to the western wall under the eave.
    felloe(k,-.899,.138,.626,.274,.042,.044,'iron','cut',14)
    for i in range(8):
        a = tau*i/8+.19
        k.beam((-.899,.138,.626),(-.899,.138+.244*cos(a),.626+.244*sin(a)),.031,.029,'oak')
    barrel_x(k,-.87,.138,.626,.058,.174,'cut',8)
    barrel_x(k,-.936,.138,.626,.072,.041,'iron',10)
    for j in range(5):
        x = -.625+.123*j
        lean = .08*cos(j*4)
        h = .813+.061*cos(j*6.7)
        k.beam((x,.336,.061),(x+lean,.489,h),.027,.026,'cut')
        k.drum((x+lean,.489,h-.027),.027,.053,.049,5,'iron')
        k.drum((x+lean,.489,h+.022),.052,.002,.136,5,'iron')
    for x in (-.671,.046):
        k.beam((x,.314,.032),(x,.331,.668),.065,.054,'oak')
    for z in (.092,.537):
        k.beam((-.694,.328,z),(.072,.328,z),.084,.075,'oak')
