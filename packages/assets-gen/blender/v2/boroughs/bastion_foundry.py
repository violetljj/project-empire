"""The gun platform of the Red Iron guild: flared firebrick, pinned steel and hot shot."""
from bastion_battery import battery, belt, hinged
from ironforge_guild_works import flue, pan
from math import sin, cos, tau


def _forge(k, deck):
    """Banked coals sit behind the bars of the hot-shot furnace."""
    k.box((.431,.674,deck+.377),(.974,.725,.763),'brick')
    k.box((.436,.67,deck+.767),(1.139,.883,.116),'iron')
    for s in (-1,1):
        k.box((.436+.481*s,.674,deck+.379),(.078,.821,.739),'iron')
        k.box((.431+.429*s,.219,deck+.43),(.109,.134,.651),'sill')
        k.box((.431+.429*s,.209,deck+.681),(.133,.149,.119),'iron')
    k.box((.431,.263,deck+.342),(.766,.131,.471),'shade')
    k.box((.431,.139,deck+.131),(.847,.214,.153),'iron')
    k.box((.431,.167,deck+.28),(.631,.084,.129),'clay')
    for i in range(6):
        u = .431+(i-2.5)*.086
        k.drum((u,.112,deck+.239),.069,.012,.133+.047*sin(i*2.123),5,
               'amber' if i%3 else 'spice')
    for i in range(7):
        k.box((.431+(i-3)*.092,.065,deck+.302),(.031,.041,.314),'iron')
    k.box((.431,.085,deck+.473),(.791,.163,.098),'tar')
    k.box((.431,.109,deck+.528),(.825,.184,.041),'gold')
    # The off-axis flues are a pair, not a decorative chimney on each corner.
    flue(k,.281,.584,deck+.779,deck+1.761,.341,hooded=True)
    flue(k,.743,.772,deck+.785,deck+1.412,.26,hooded=False)
    for s in (-1,1):
        k.box((.281+s*.154,.584,deck+1.708),(.036,.034,.101),'iron')
    for i in range(3):
        k.box((.461,.278+.059*i,deck+.83),(.884,.024,.03),'iron')


def _swing(k, deck):
    """The operator raises a shallow iron cradle, not a stone masons' gin."""
    x,y = -.641,.571
    k.drum((x,y,deck-.009),.202,.178,.164,8,'sill')
    k.drum((x,y,deck+.124),.211,.211,.071,10,'iron')
    k.box((x,y,deck+.676),(.138,.172,1.046),'oak')
    for s in (-1,1):
        u = x+s*.098
        k.beam((u,y+.282,deck+1.058),(u,y-1.251,deck+1.498),.081,.085,'tar',True)
        k.beam((u,y,deck+.377),(u,y-.99,deck+1.404),.077,.086,'cut')
        k.beam((u,y-.502,deck+.89),(u,y-.516,deck+1.273),.066,.052,'iron')
        k.beam((x+s*.224,y+.298,deck),(x,y,deck+.54),.117,.109,'iron')
    for d in (-1.147,-.044,.202):
        h = 1.14-d*.285
        k.beam((x-.171,y+d,deck+h),(x+.171,y+d,deck+h),.118,.125,'iron',True)
    k.box((x,y+.223,deck+.829),(.24,.242,.44),'iron')
    k.box((x,y+.225,deck+.687),(.26,.253,.075),'gold')
    # Worm drum and turned spokes. The cable passes over both pulleys.
    def rim(radius, out):
        return [(x+out,y+radius*cos(i*tau/12),deck+.623+radius*sin(i*tau/12)) for i in range(12)]
    for a,b,m in ((rim(.269,-.249),rim(.269,-.151),'iron'),
                  (rim(.219,-.249),rim(.269,-.249),'cut'),
                  (rim(.219,-.151),rim(.219,-.249),'tar'),
                  (rim(.269,-.151),rim(.219,-.151),'cut')):
        k.join(a,b,m)
    for i in range(4):
        t = tau*i/8
        k.beam((x-.19,y+.24*cos(t),deck+.623+.24*sin(t)),
               (x-.19,y-.24*cos(t),deck+.623-.24*sin(t)),.043,.05,'oak')
    k.beam((x-.303,y,deck+.623),(x+.151,y,deck+.623),.097,.119,'gold',True)
    k.beam((x,y-.095,deck+.632),(x,y-.131,deck+1.244),.021,.021,'iron')
    k.beam((x,y-.125,deck+1.237),(x,y-1.169,deck+1.53),.023,.021,'iron')
    pan(k,x,y-1.147,deck+1.491,.881,.222)
    k.drum((x,y-1.147,deck+.631),.122,.101,.027,7,'iron')
    for i in range(3):
        k.dome((x+.089*cos(i*tau/3),y-1.147+.089*sin(i*tau/3),deck+.644),
               .077,.114,7,'iron',2)


def shot_tower(k):
    plan = [(-.582,-1.451),(.582,-1.451),(1.402,-.872),(1.427,.538),
            (1.023,1.364),(-1.023,1.364),(-1.427,.538),(-1.402,-.872)]
    deck,r = 1.109,.915
    slots = [2,0,2,1,0,1,2,0]
    faces = battery(k,plan,[
        (.017,1.,None),(.157,.997,'sill'),(.221,.986,'iron'),(.514,.891,'brick'),
        (.576,.893,'iron'),(.947,.893,':brick'),(1.038,.942,'tar'),
        (1.069,.937,'iron'),(deck,r,'stone')
    ],slots,reveal='iron')
    belt(k,plan,deck-.012,.923,.12,.141,'iron')
    for i,f in enumerate(faces):
        if i == 4:
            hinged(k,f,0.,.066,.492,.771,out=.044,frame='iron')
        # Angles stiffen the sloping plates. Their cast shoes land behind the
        # limits of the fired brick foot, not on the neighbouring tile.
        u = .436*f.length
        k.beam(f(u,.072,.114),f(u,-.008,.558),.114,.121,'iron',True)
        f.bar(k,u,-.014,.803,.104,.117,.538,'iron')
        f.bar(k,u,.009,.527,.157,.155,.088,'sill')
        f.bar(k,u,.058,.794,.045,.036,.052,'gold')
        n = max(2,round(f.length/.404))
        for j in range(n):
            mid = ((j+.5)/n-.5)*f.length
            width = f.length/n-.047
            crown = .014*(i%2)
            f.bar(k,mid,-.073,deck+.237+crown,width,.147,.24,'brick')
            f.bar(k,mid,-.071,deck+.329+crown,width+.026,.184,.086,'iron')
            f.bar(k,mid,-.012,deck+.215,width*.29,.061,.128,'iron')
            f.bar(k,mid,.018,deck+.222,.04,.018,.041,'gold')
        if i in (1,7):
            f.hang(k,'ironforge_guild',deck+.228,.472,.784)
        # Angled blast hoods over wide, recessed ports.
        for j in range(slots[i]):
            a = (j+.5)*f.length/slots[i]-f.length*.5
            w = min(.247,.36*f.length/slots[i])
            k.beam(f(a-w,.036,.955),f(a+w,.036,.955),.157,.052,'iron',True)
            for dx in (-.71*w,.71*w):
                k.beam(f(a+dx,-.012,.871),f(a+dx,.083,.958),.033,.036,'cut')
    _forge(k,deck)
    _swing(k,deck)
    k.box((.396,-.729,deck+.103),(.762,.413,.212),'tar')
    for s in (-1,1):
        k.box((.396+s*.304,-.729,deck+.122),(.069,.432,.246),'iron')
    for i in range(6):
        k.dome((.396+(i%3-1)*.19,-.812+(i//3)*.181,deck+.188),.094,.115,7,'iron',3)
