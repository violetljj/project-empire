"""The lime market: three open bays, a twelve-sided cornice and an elm court."""
from math import cos, sin, tau
from random import Random
from ford_belfry import arch
from ford_elm import band
from ford_elm_grove import elm, spray
from ford_fair import fair
from ford_spur_wood import banner


def circular_walk(k):
    # The arcade is narrow enough to leave a broad, lit opening for the crown.
    n=12
    for i in range(n):
        def p(t,d,z):
            a=(i+t)*tau/n
            return (1.33-d)*cos(a),.016+(1.33-d)*sin(a),z
        band(k,p,[(-.096,1.504,None),(-.096,1.588,'chalk'),(.559,1.588,'stone'),
                  (.559,1.544,'cut')])
        band(k,p,[(-.107,2.058,None),(-.107,2.121,'cut'),(.101,2.17,'clay'),
                  (.236,2.239,'clay'),(.268,2.263,'oxblood'),(.30,2.239,'oxblood'),
                  (.64,2.121,'umber_tile'),(.64,2.058,'cut'),(-.107,2.058,'oak')])
        # Radial stone ribs pick up the slope changes above each pier.
        for a,b in [((-.107,2.124),(.258,2.264)),((.258,2.264),(.64,2.126))]:
            k.beam(p(0,*a),p(0,*b),.056,.057,'cut')
        # Lower blind half-rail, kept inside the drip line. The openings
        # stay bright and clear around the tree instead of a solid drum.
        k.beam(p(0,.019,1.779),p(1,.019,1.779),.043,.061,'oak')
        for a,b in [(.04,.5),(.5,.96)]:
            k.panel([p(a,.023,1.612),p(b,.023,1.612),p(b,.023,1.756),
                     p(a,.023,1.756)],'madder' if i%3==0 else 'linen')
        k.beam(p(.5,.004,1.597),p(.5,.004,1.79),.041,.045,'cut')
        for d in [0,.513]:
            k.box(p(0,d,1.823),(.082,.082,.482),'chalk')
        k.box(p(0,0,1.637),(.133,.133,.118),'stone')
        k.box(p(0,0,2.007),(.13,.13,.103),'oak')
        # Return the head of each pier into the curve of the cornice.
        k.beam(p(-.141,0,2.053),p(.141,0,2.053),.149,.053,'cut')
        for a,b in [(0,.19),(.81,1)]:
            k.panel([p(a,0,1.91 if not a else 2.059),p(b,0,2.059 if not a else 1.91),
                     p(a if not a else b,0,2.059)],'chalk')
    rng=Random(57)
    elm(k,rng,(0,0,1.556),2.19,True)
    for i in range(12):
        a=i*tau/12
        spray(k,rng,(.58*cos(a),.58*sin(a),1.65),.204,.167,'leaf','herb' if i%3 else 'sage')


def exchange(k):
    k.box((0,0,.046),(2.965,2.957,.092),'stone')
    start=len(k.verts)
    k.box((0,.59,.757),(2.683,1.565,1.388),'honey')
    k.box((0,-.202,.725),(2.626,.036,1.229),'shade')
    for x in (-.88,0,.88):
        arch(k,x,-.537,.88,False,True)
    for x in (-1.32,-.44,.44,1.32):
        k.box((x,-.544,.443),(.162,.304,.886),'chalk')
        k.box((x,-.544,.169),(.265,.399,.338),'stone')
        k.box((x,-.544,.78),(.244,.355,.09),'lime')
        k.box((x,1.373,.735),(.109,.083,1.44),'oak')
    # Brace the two projecting segments of the terrace above the awnings.
    for x in (-.44,.44):
        k.beam((x,-.629,1.431),(x,-1.337,1.475),.098,.104,'cut')
        k.beam((x,-.632,1.127),(x,-1.262,1.448),.092,.097,'oak')
    i=len(k.verts)
    fair(k)
    k.verts[i:]=[(.866*x,.77*y-.978,.09+.863*z) for x,y,z in k.verts[i:]]
    for s in (-1,1):
        x=s*1.361
        for y in (-.157,.58,1.331):
            k.box((x,y,.732),(.129,.127,1.42),'oak')
        for y in (.221,.946):
            k.box((x,y,.8),(.084,.443,.513),'tar')
            k.box((x,y,.539),(.157,.516,.071),'cut')
        banner(k,x*1.036,.596,1.438,.318,.829,s*tau/4)
    for x in (-.875,0,.875):
        k.box((x,1.379,.773),(.517,.054,.582),'tar')
        k.box((x,1.417,.5),(.562,.126,.064),'cut')
        k.box((x,1.411,.773),(.051,.04,.582),'gold')
    # Ground-floor arcade set back under the circular cornice; the side
    # vendor stands on the existing stone base, never out in the next tile.
    k.verts[start:]=[(x*.826-.242,y,z) for x,y,z in k.verts[start:]]
    k.box((0,.342,1.436),(2.901,2.202,.112),'oak')
    k.box((0,.342,1.52),(2.956,2.281,.079),'chalk')
    # A continuous weatherboard and paired knee braces tie the circular
    # lantern to the square cornice, rather than letting it float over it.
    k.box((0,.342,1.477),(2.965,2.281,.044),'oxblood')
    for s in (-1,1):
        k.beam((s*.83,-.687,1.383),(s*.62,-1.124,1.53),.079,.081,'oak')
    circular_walk(k)
