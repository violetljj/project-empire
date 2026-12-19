"""Three kinds of dry ditch: an angular stone spur, a timber sea wall, a wagon laager."""
from math import cos, sin, tau
from bastion_armory import rack, scorpion, shield
from bastion_battery import Front, battery, belt, hinged, parapet, stair, teeth


def _garite(k, x, y, deck):
    """An eight-sided sentry box on a corbelled transition, not a second keep."""
    def p(i, r, h):
        return x+sin((i-.5)*tau/8)*r, y-cos((i-.5)*tau/8)*r, deck+h
    def ring(r, h):
        return [p(i,r,h) for i in range(8)]
    row = ring(.256, -.055)
    for z,r,m in ((.09,.326,'stone'), (.149,.405,'sill'), (.209,.411,'quarry'),
                  (.258,.378,'chalk'), (.521,.366,'stone'), (.561,.391,'quarry')):
        upper = ring(r, z)
        k.join(row, upper, m)
        row = upper
    k.panel(row,'oak')
    k.drum((x,y,deck+.548),.239,.239,.327,8,'shade')
    for i in range(8):
        k.beam(p(i,.356,.536),p(i,.356,.881),.064,.074,'oak')
        k.beam(p(i,.356,.683),p(i,.435,.856),.041,.041,'cut')
    row = ring(.459,.833)
    k.panel(row[::-1],'tar')
    for z,r,m in ((.882,.472,'cut'), (1.027,.302,'slate'),
                  (1.357,.086,'slate'), (1.412,.053,'gold')):
        upper = ring(r,z)
        k.join(row, upper, m)
        for a,b in zip(row,upper):
            if m == 'slate':
                k.beam(a,b,.022,.024,'sill')
        row = upper
    k.drum((x,y,deck+1.399),.067,.007,.129,7,'gold')


def shield_spur(k):
    """Salient across the front, flanks drawn in, high rear gallery over the postern."""
    plan = [(-.406,-1.482),(.406,-1.482),(1.48,-.801),(1.13,-.126),
            (1.39,.416),(1.32,1.36),(-1.32,1.36),(-1.39,.416),(-1.13,-.126),(-1.48,-.801)]
    deck, r = 1.081, .906
    faces = battery(k, plan, [
        (.026,1.,None), (.169,.989,'sill'), (.477,.891,'stone'), (.511,.907,'quarry'),
        (.564,.893,'chalk'), (.91,.893,':stone'), (.989,.893,'sill'),
        (1.046,.919,'quarry'), (deck,r,'stone')
    ], [0,2,1,1,1,0,1,1,1,2], arch=True)
    # Stone corbels either side of each opening, set against the cut-water line.
    for i in (1, 2, 4, 6, 8, 9):
        f = faces[i]
        for s in (-1,1):
            a = (f.length*.5-.105)*s
            k.beam(f(a,-.011,.751),f(a,.042,.985),.091,.107,'quarry')
            f.bar(k,a,.018,.983,.128,.149,.059,'chalk')
    parapet(k,plan,deck,r,'stone',rise=.178,cap='quarry')
    for i,n in enumerate((2,3,2,2,2,5,2,2,2,3)):
        if i not in (6,7):
            teeth(k,faces[i],deck+.178,n,'stone','chalk',rise=.205)
    # The front colour is hung from the projecting stringcourse. The skewed
    # wing is ringed in dark wood below the open shutter of the guard booth.
    faces[0].hang(k,'west_europe',deck+.119,.491,.721)
    faces[7].hang(k,'west_europe',deck+.089,.415,.592)
    hinged(k,faces[5],-.164,.049,.458,.78,out=.037,frame='quarry')
    _garite(k,-.852,.734,deck)
    beam = Front((-1.,.334),(1.,.334))
    for x in (-.566,.133,.856):
        k.box((x,.687,deck+.121),(.12,.662,.267),'oak')
    for i in range(6):
        k.box((.18,.427+i*.113,deck+.282),(1.61,.109,.077),'oak' if i%3 else 'cut')
    stair(k,beam,deck,.66,.456,-.058,.414,.315,4,'oak')
    rack(k,-.022,.887,deck+.321)
    scorpion(k,-.144,-.304,deck,-.239,.864)


def _sea_gate(k, deck):
    from nordic_viking_keel import keel
    # Open at the fore, a return of slender tarred planks at the lee side.
    for x in (-.398,.942):
        for y in (.323,.947):
            k.box((x,y,deck+.302),(.101,.111,.644),'tar')
            k.box((x,y,deck+.109),(.162,.176,.218),'stone')
            k.beam((x,y,deck+.266), (x+(.241 if x<0 else -.241),y,deck+.577),
                   .067,.077,'cut')
        k.box((x,.63,deck+.598),(.103,.961,.091),'oak')
    for i in range(8):
        k.box((-.286+.16*i,.968,deck+.279),(.15,.048,.556),'oak' if i%3 else 'tar')
    for y in (.316,.959):
        k.box((.264,y,deck+.568),(1.784,.082,.109),'cut')
    keel(k,(.268,.633,deck+.61),1.821,1.021,.463,.128,beast=.492,
         tail=False,courses=2,boards=6,grass=3,plain=True)
    for y in (.558,.708):
        k.beam((-.637,y,deck+.922),(-.513,y,deck+.922),.033,.032,'oak')
    k.crate(.737,.602,deck,.236,.299,.258)
    rack(k,-.098,.794,deck)


def longbow(k):
    """The sea-facing curve is a massive breakwater; the crown is replaceable timber."""
    plan = [(-.407,-1.418),(.407,-1.418),(1.132,-1.024),(1.426,-.353),
            (1.393,1.368),(-1.393,1.368),(-1.426,-.353),(-1.132,-1.024)]
    deck = .957
    faces = battery(k,plan,[
        (.026,1.,None),(.182,.992,'stone'),(.405,.916,'sill'),(.451,.899,'quarry'),
        (.828,.899,':stone'),(.852,.935,'tar'),(deck,.935,'oak')
    ],[1,1,1,2,1,2,1,1],reveal='sill')
    for h in (.045,.309):
        belt(k,plan,deck+h,.952,.082,.091,'tar')
    for i,f in enumerate(faces):
        if i == 4:
            hinged(k,f,.73,.061,.422,.672,out=.032,frame='tar')
        # Splayed oak piles hold down the stone toe of every frame.
        for u in [f.length*.5-.051]:
            k.beam(f(u,.057,.104),f(u,-.007,deck+.138),.113,.109,'tar')
            f.bar(k,u,.011,.803,.121,.159,.068,'iron')
        n = round(f.length/.17)
        for m in range(n):
            u = f.length*((m+.5)/n-.5)
            rise = .411+(.09 if m%3 else .136)+.026*sin(m*2.731+i)
            seat = .018 if i%2 else .027
            f.bar(k,u,-.069,deck+(rise-seat)*.5,f.length/n-.009,.097,rise+seat,
                  'cut' if m%3==1 else 'oak')
        if i in (1,2,6,7):
            shield(k,f,0.,.018,deck+.194,.182,'madder' if i%2 else 'slate')
    faces[0].hang(k,'nordic_viking',deck+.371,.479,.715)
    faces[5].hang(k,'nordic_viking',deck+.371,.521,.72)
    # The coil and rack face a clear strip of deck at the foot of the roof.
    for i in range(8):
        k.box((0.,-.759+i*.206,deck+.012),(1.883 if i else 1.452,.201,.036),
              'oak' if i%3 else 'cut')
    _sea_gate(k,deck+.03)
    scorpion(k,-.23,-.514,deck+.03,-.551,.811)


def _wheel(k, f, x, z, r):
    """Spoked wagon wheels are chained high, behind the rammed earth foot."""
    def ring(r, v):
        return [f(x+r*cos(i*tau/12), v, z+r*sin(i*tau/12)) for i in range(12)]
    k.join(ring(r,.018),ring(r,.077),'tar')
    k.join(ring(r,.077),ring(r*.841,.078),'cut')
    k.join(ring(r*.841,.078),ring(r*.841,.019),'oak')
    for i in range(4):
        a,b = cos(i*tau/8)*r, sin(i*tau/8)*r
        k.beam(f(x-a,.045,z-b), f(x+a,.045,z+b), .031,.033,'oak')
    f.bar(k,x,.065,z,.105,.136,.103,'iron')


def felt_lager(k):
    from steppe_nomad import _fly, _tug

    plan = [(-.426,-1.449),(.426,-1.449),(1.157,-1.052),(1.449,-.372),
            (1.406,.47),(1.019,1.155),(.398,1.408),(-.395,1.408),
            (-1.123,1.064),(-1.439,.391),(-1.428,-.413),(-1.084,-1.094)]
    deck = .925
    faces = battery(k,plan,[
        (.026,1.,None),(.192,.969,'sill'),(.398,.883,'loam'),(.477,.886,'tar'),
        (.793,.886,':loam'),(.847,.924,'oak'),(deck,.924,'tar')
    ],[1,0,1,0,1,0,0,1,0,1,0,1],reveal='cut')
    belt(k,plan,deck-.009,.932,.089,.139,'oak')
    belt(k,plan,deck+.316,.935,.076,.063,'cut')
    for i,f in enumerate(faces):
        if i == 6:
            hinged(k,f,0.,.04,.344,.676,out=.042)
        # One lashed end-post and one inclined brace per wagon bay.
        a = f.length*.473
        k.beam(f(a,.069,.185),f(a,-.026,deck+.392),.084,.099,'tar')
        k.beam(f(-a,-.058,deck-.074),f(a,-.052,deck+.33),.069,.051,'cut')
        f.bar(k,a,-.027,deck+.268,.113,.127,.054,'honey')
        if i in (2,4,7,9,11):
            _wheel(k,f,0.,deck+.09,.235)
        if i in (0,3,6,8,10):
            f.bar(k,0.,-.079,deck+.219,f.length-.086,.048,.176,'oak')
    faces[10].hang(k,'steppe_nomad',deck+.344,.48,.736)
    faces[3].hang(k,'steppe_nomad',deck+.344,.43,.717)
    # Crescent-shaped shelter; no permanent masonry above the gun floor.
    x, y = .167,.318
    hem = [(x+.93*sin((i-.5)*tau/8), y-.761*cos((i-.5)*tau/8),
            deck+.714+.034*sin(i*1.7)) for i in range(8)]
    for i,p in enumerate(hem):
        a,b,c = p
        k.beam((a,b,deck-.004),p,.061,.058,'oak')
        k.beam(p,(a*1.186,b*1.125,deck+.032),.022,.021,'cut')
        if 2 <= i <= 6:
            q = hem[(i+1)%8]
            # The tent wall hangs inside the ties, clear of the loose valance.
            def inset(t):
                return (x+.976*(t[0]-x), y+.976*(t[1]-y), t[2])
            inner, outer = inset(p), inset(q)
            k.sheet([(*inner[:2],deck),(*outer[:2],deck),outer,inner],'felt')
            k.beam((a,b,deck+.104),q,.043,.043,'tar')
            k.beam((*q[:2],deck+.111),p,.041,.041,'oak')
    _fly(k,(x,y,deck+1.312),hem,braid='madder',simple=True)
    k.drum((x,y,deck-.006),.056,.043,1.32,7,'tar')
    _tug(k,x,y,deck+1.338,.72)
    k.beam((x+.147,y-.057,deck+1.584),(x+.147,y+.021,deck+1.69),.043,.072,'gold')
    k.crate(.471,-.071,deck,.381,.314,.29)
    rack(k,-.217,-.042,deck)
    scorpion(k,.136,-.767,deck,-.04,.669)
