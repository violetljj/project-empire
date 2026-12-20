"""Stonecutters and keepers of the noon line.

The sloping blade is readable against open sky at the start. Its silhouette
stays free in the slot between two shadow markers as the council hall grows.
"""
from math import cos, sin, tau

from meso_sun_masons import cornice, medallion
from meso_sun_stone import banner, taper


def _tiles(k, y, z, radius):
    """A segmented sun clock, with radial brass inlay and a worn stone lip."""
    def at(a,r,h):
        return radius*r*cos(a), y+radius*r*sin(a), z+h

    rim = [at(i*tau/24,.929,-.007) for i in range(24)]
    for r,h,m in [(1.,.062,'stone'), (1.,.122,'sill'), (.969,.137,'gold'),
                  (.709,.13,'sill'), (.699,.173,'gold'), (.636,.172,'copper'),
                  (.603,.177,'jade'), (.284,.177,'jade'), (.268,.212,'gold')]:
        nxt = [at(i*tau/24,r,h) for i in range(24)]
        k.join(rim,nxt,m)
        rim=nxt
    k.panel(rim,'sill')
    for i in range(24):
        angle = i*tau/24
        a,b = angle+.007, angle+tau/24-.007
        high = .196 + .008*cos(i*13) + (.026 if not i%3 else 0.)
        m = 'sand' if not i%3 else ('quarry' if i%2 else 'chalk')
        foot = [at(a,.717,.125),at(a,.982,.125),at(b,.982,.125),at(b,.717,.125)]
        top = [at(a+.006,.742,high),at(a+.008,.958,high),at(b-.008,.954,high),
               at(b-.006,.743,high)]
        k.join(foot,top,m)
        k.panel(top,m)
        # Short hammered graduations on the outer blocks.
        mid = .5*(a+b)
        r = .028 if i%3 else .067
        k.panel([at(mid-r,.854,high+.003),at(mid,.947,high+.003),
                 at(mid+r,.854,high+.003),at(mid,.769,high+.003)],'sill')
    for i in range(8):
        a = tau*i/8
        peak = .656 if not i%2 else .492
        k.panel([at(a-.329,.255,.19),at(a,peak,.19),at(a+.329,.255,.19)],
                'gold' if i%2 == 0 else 'lime')


def _needle(k, y, z, height):
    """A continuous shadow edge. Deep opposing flutes meet a solid stone web,
    so light never leaks through the blade onto the calendar.
    """
    k.drum((0,y,z+.193),.242,.216,.094,12,'stone')
    taper(k,0,y-.032,z+.236,.423,.661,.103,'sill',.033,.07)
    # Horizontal sections taper in both axes. A narrow hammered spine catches
    # the sun; two steep facets turn from the gold into the stone of the sides.
    rim = [(-.177,-.02),(.177,-.02),(.534,.028),(1.,.154),(1.,.874),
           (.571,1.),(-.571,1.),(-1.,.874),(-1.,.154),(-.534,.028)]
    colours = ['gold','sand','quarry','stone','sill',
               'stone','sill','stone','quarry','sand']

    def point(u,v,t,recess=0.):
        front = -.275+.547*t
        back = .231+.075*t
        return (u*(.162-.128*t-recess), y+front+(back-front)*v,
                z+.316+height*t)

    def ring(t):
        return [point(u,v,t) for u,v in rim]

    k.panel(ring(0.)[::-1],'sill')
    for a,b,mat in [(0.,.073,'stone'),(.073,.101,'gold'),(.101,.836,''),
                    (.836,.868,'sill'),(.868,.912,'gold')]:
        low,high = ring(a),ring(b)
        for i,m in enumerate(colours):
            if not mat and i in (3,7):
                continue
            j = (i+1)%len(rim)
            k.panel([low[i],low[j],high[j],high[i]],mat or m)

    for side in (-1,1):
        def loop(v0,v1,t0,t1,depth):
            row = [point(side,v,t,depth) for v,t in
                   [(v0,t0),(v1,t0),(v1,t1),(v0,t1)]]
            return row if side>0 else row[::-1]

        cheek = loop(.154,.874,.101,.836,0.)
        lip = loop(.281,.792,.193,.753,0.)
        cut = loop(.302,.756,.215,.714,.039)
        inlay = loop(.354,.668,.236,.657,.033)
        k.join(cheek,lip,'stone')
        k.join(lip,cut,'sill')
        k.join(cut,inlay,'tar')
        k.panel(inlay,'copper')
    tip = (0,y+.305,z+.316+height)
    top = ring(.912)
    for i,p in enumerate(top):
        k.panel([p,top[(i+1)%len(top)],tip],'gold' if i in (0,1,3,7,9) else 'sand')


def _marker(k, s, y, z, level):
    x = s*(.76+.048*level)
    h = (1.27, 1.705)[level-1]
    taper(k,x,y,z,.654,.722,.236*h,'stone',.054,.062)
    # The inclined ribs carry the lintel. Between them is a real sighting slit.
    for j in (-1,1):
        dx = j*.153
        taper(k,x+dx,y,z+.223*h,.205,.541,.506*h,'lime',.028,.042)
        taper(k,x+dx,y,z+.24*h,.231,.561,.059*h,'quarry',.016,.026)
    # A buttress and a projecting stone return catch light outside the slit.
    a = x+s*.276
    k.beam((a,y,z+.086*h),(a-s*.126,y,z+.755*h),.613,.152,'stone',bevel=True)
    taper(k,x,y,z+.705*h,.507,.586,.119*h,'stone',-.082,.041)
    taper(k,x-s*.093,y,z+.817*h,.826,.673,.097*h,'quarry',-.034,.054)
    k.beam((x-.116*s,y,z+.682*h),(x-.432*s,y,z+.906*h),
           .427,.205,'stone',bevel=True)
    if level == 2:
        # The exposed, stepped cheek faces the outer stair. Three stones rake
        # toward the sky slot; never fill it, even on the highest hall.
        for j in range(3):
            v = x+s*(.312-.137*j)
            rise = .437+.245*j
            taper(k,v,y-.031,z,.237,.343,rise,'quarry' if j != 1 else 'stone',.03,.057)
            taper(k,v,y-.026,z+rise,.235,.356,.087,'chalk',.022,.033)
        banner(k,x,y-.363,z+.746*h,.32,.689,'madder')
    else:
        k.box((x,y-.334,z+.793*h),(.146,.068,.127),'clay')
        k.box((x,y-.369,z+.814*h),(.089,.045,.091),'gold')


def _sky_gate(k, level, z):
    y = 1.224
    if level == 0:
        # Early observation stelae, aligned with the later door jambs.
        for s in (-1,1):
            x = s*.764
            taper(k,x,y,z,.372,.412,.179,'stone',.042,.033)
            taper(k,x,y,z+.172,.283,.329,.486,'lime',.044,.036)
            taper(k,x,y,z+.642,.194,.232,.073,'stone',.023,.031)
            k.box((x,y-.141,z+.461),(.103,.06,.172),'sill')
            k.box((x,y-.168,z+.481),(.043,.038,.083),'gold')
        return
    for s in (-1,1):
        _marker(k,s,y,z,level)
    top = z+(.905*1.27 if level==1 else .905*1.705)
    # A central stone retaining the ceremonial sun. Recess the undersides
    # of the overhangs, letting shadow separate roof, frieze and sun.
    cornice(k,0,y,top,2.46,.779,.174,'quarry','stone','oak')
    taper(k,0,y,top+.165,1.904,.547,.107,'stone',.024,.043)
    for s in (-1,1):
        # Sloping shoulder stones shed rain away from the solar niche.
        profile = [(.127,.261),(.991,.261),(.944,.329),
                   (.698,.357),(.522,.437),(.263,.443)]
        shoulder = [(x*s,y+.231,top+h) for x,h in profile]
        k.extrude(shoulder if s>0 else shoulder[::-1],(0,-.463,0),'quarry')
    if level == 2:
        taper(k,0,y,top+.26,1.031,.576,.261,'stone',.089,.061)
        taper(k,0,y,top+.516,.617,.425,.104,'lime',.038,.042)
    r = .259 if level == 2 else .192
    t = top+.304 if level == 2 else top+.189
    taper(k,0,y-.292,t-r,2.26*r,.227,2.07*r,'sill',.039,.046)
    medallion(k,0,y-.413,t,r)


def observatory(k, level, z):
    _tiles(k,-.061,z,.911 if level else .879)
    _needle(k,-.061,z,(1.177,1.148,1.438)[level])
    _sky_gate(k,level,z)
