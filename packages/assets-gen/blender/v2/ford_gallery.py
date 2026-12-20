"""One continuous entablature, whether the next bay is a shop or an open gate."""
from math import sin
from random import Random
from ford_elm import band
from ford_masonry import pier, arch
from ford_elm_grove import bouquet,elm,spray
from ford_spur_wood import banner, roof
from ford_granary_goods import sack, barley, lathe
from ford_trails import build as tendrils

DECK=2.36
SPRING=1.302


def lantern(k,z):
    """A through-vent set across, not interrupting, the copper ridge."""
    def tile(u,v):
        return (.568*v,.423+.461*u,z+1.811-.66*abs(v)+.129*v*v+.107*u*u)
    k.box((0,.418,z+1.088),(.835,.707,.372),'oak')
    for s in [-1,1]:
        y=.423+s*.379
        k.panel([(-.437,y,z+1.209),(.437,y,z+1.209),(0,y,z+1.81)][::-s],'shade')
        for j in range(5):
            k.box((0,y+s*.018,z+1.214+.085*j),(.738-.136*j,.066,.044),'cut')
        for t in [-1,1]:
            k.beam((.438*t,y,z+.837),(.438*t,y,z+1.257),.065,.083,'cut')
            k.beam((.434*t,y,z+1.224),(0,y,z+1.781),.086,.092,'gold')
        k.box((0,y,z+1.136),(1.036,.106,.101),'tar')
    roof(k,tile,[-1.,-.437,.26,1.],[-1.,-.61,0.,.61,1.],.074,trim='gold',material='slate')
    lathe(k,0,.128,z+1.829,[(0,.051,None),(.099,.081,'gold'),(.272,.012,'gold')])


def cloth(k):
    """Rolled bolts, a striped sunshade and a scalloped free hem."""
    from ford_shopfront import awning
    for i,dye in enumerate(['madder','linen','jade','honey','bluecloth']):
        x=-.448+.224*i
        k.box((x,-.575,.559),(.208,.689,.053),dye)
        h=.234-.074*sin(1.91*i)
        for t in (-1,1):
            u=x+.106*t
            a,b=(x,-.961,h),(u,-.924,h+.026)
            c,d=(u,-.918,.585),(x,-.922,.585)
            hem=[(q,r,z+.046) for q,r,z in (a,b)]
            k.panel(([a,b]+hem[::-1])[::t],'linen' if i!=1 else 'gold')
            k.panel((hem+[c,d])[::t],dye)
    for i,dye in enumerate(['bluecloth','madder','linen']):
        lathe(k,-.38+i*.175,-.346,.582,[(0,.079,None),(.39+i*.086,.084,dye),
              (.418+i*.086,.046,'linen'),(.458+i*.086,.024,'oak')])
    sack(k,.294,-.483,.582,.174,.453,'reed')
    awning(k,['madder','linen','madder','linen','madder'])


def bins(k):
    """Tall sheaves displayed over sloping barley bins with oak lips."""
    for i in [-1,0,1]:
        x=i*.361
        barley(k,x,-.321,.539,.183,.883-.175*i)
        k.box((x,-.719,.621),(.352,.392,.152),'oak')
        lathe(k,x,-.711,.683,[(0,.151,None),(.069,.127,'straw'),(.102,.046,'honey')])
        k.box((x,-.927,.711),(.356,.065,.063),'cut')
        k.beam((x-.165,-.92,.719),(x-.165,-.517,.887),.041,.054,'cut')
    k.box((0,-.519,.759),(1.075,.077,.25),'cut')
    # Keep the sheaf mark below the hanging street banner instead of
    # sandwiching it between the keystone and the wind-driven cloth.
    k.box((0,-.893,.321),(.826,.104,.252),'oxblood')
    for s in [-1,1]:
        k.box((0,-.927,.321+s*.122),(.856,.067,.036),'gold')
        k.beam((0,-.961,.238),(.237*s,-.961,.404),.047,.041,'straw')
        k.box((s*.306,-.949,.321),(.062,.047,.075),'honey')
    k.box((0,-.966,.334),(.046,.043,.166),'linen')


def garden(k,w,z,store,variant=0):
    if store and variant>=2:
        from ford_quays import linen,herbal,weigh
        return (linen,herbal,weigh)[variant-2](k,w,z)
    # Native and bridging bays share a single profile and the same horizontal datum.
    rng=Random(129+variant*77 if store else 35+w)
    k.box((0,0,z-.061),(w,1.876,.135),'chalk')
    k.box((0,0,z+.028),(w,1.971,.057),'cut')
    for s in [-1,1]:
        k.box((0,.921*s,z-.169),(w,.092,.076),'oak')
    def edge(t,y,h):
        return ((t-.5)*w,y,z+h)
    band(k,edge,[(.041,.841,None),(.041,.923,'cut'),(.283,1.014,'copper'),
        (.479,1.156,'copper'),(.523,1.177,'gold'),(.567,1.156,'gold'),
        (.763,1.014,'copper'),(.986,.923,'copper'),(.986,.841,'cut'),(.041,.841,'tar')])
    for s in [-1,1]:
        x=s*(w*.5-.063)
        k.beam((x,.041,z+.916),(x,.519,z+1.176),.042,.039,'gold')
        k.beam((x,.519,z+1.176),(x,.982,z+.919),.042,.039,'gold')
        for y in [.15,.853]:
            k.box((x,y,z+.445),(.091,.108,.861),'chalk')
            k.box((x,y,z+.742),(.119,.137,.132),'gold')
        if store:
            k.panel([(x,.05,z+.848),(x,.513,z+1.164),(x,.983,z+.848)][::-s],'cut')
    for y in [.15,.853]:
        for i in range(w):
            a=i-w*.5
            k.box((a+.5,y,z+.806),(.987,.119,.137),'lime')
            if i:k.box((a,y,z+.445),(.088,.107,.851),'chalk')
            for s in [-1,1]:
                k.beam((a+.5+.452*s,y,z+.515),(a+.5+.227*s,y,z+.771),.091,.104,'chalk')
    k.box((0,-.622,z+.126),(w,.633,.167),'stone')
    k.box((0,-.919,z+.228),(w,.119,.07),'chalk')
    start=len(k.verts)
    for i in range(w*5):
        x=(i+.5)/5-w*.5
        for y in [-.756,-.469]:
            bouquet(k,rng,(x,y,z+.241),rng.uniform(.124,.201),rng.choice(['herb','herb','turf','gold']))
        if i%4==1:
            spray(k,rng,(x,-.886,z+.177),.117,.211,'leaf','turf')
    if store and variant==0:
        for j in range(7):
            spray(k,rng,(-.68+.21*j,-.58,z+.492+.111*sin(j)),.244,.281,'leaf','blossom')
    elif store or w==3:
        elm(k,rng,((0.,.072,-.32)[variant],-.397,z+.212),(0.,2.126,1.482)[variant] if store else 1.557)
    # Keep projecting foliage within its own tile without moving the mesh pivot.
    k.verts[start:]=[(x*(w-.44)/w,y*.921,z) for x,y,z in k.verts[start:]]
    if store and variant==0:
        lantern(k,z)


def store(k,variant=0):
    # Solid in back; a full-height recessed counter on the sunny face.
    k.box((0,.345,1.131),(1.485,.701,2.254),'lime')
    k.box((0,-.033,1.079),(1.49,.123,2.097),'shade')
    k.box((0,0,.064),(1.987,1.931,.128),'stone')
    for s in [-1,1]:
        # Hollow the wall back between the arches. Both faces carry the
        # load on a pair of battered piers, breaking the square silhouette.
        k.box((s*.698,0,1.148),(.162,1.456,2.296),'stone')
        for t in [-1,1]:
            pier(k,s,t,variant)
        niche=len(k.verts)
        k.box((s*.814,0,.199),(.151,1.264,.388),'lime')
        k.box((s*.827,0,.405),(.204,1.251,.081),'chalk')
        k.box((s*.796,0,1.064),(.07,.704,.981),'shade')
        for y in [-.264,0,.264]:
            k.box((s*.856,y,1.067),(.073,.064,.979),'cut')
        # A bread counter can slot in between the piers above this sill.
        # Recess the shutter; keep a stone ledge supporting the counter.
        k.verts[niche:]=[(x-.109*s if z>.46 else x,y,z) for x,y,z in k.verts[niche:]]
        for y in [-.479,.479]:
            k.beam((s*.906,y,1.302),(s*.906,y*.168,1.815),.088,.091,'oak')
        k.box((s*.872,0,1.856),(.206,1.481,.109),'oak')
        k.box((s*.86,0,2.021),(.154,1.363,.247),'honey')
        for y in [-.46,-.192,.194,.453]:
            k.box((s*.932,y,2.001),(.09,.079,.317),'cut')
    arch(k,.662,.716,1.243,2.32,9,-.033,False,variant)
    k.box((0,-.481,.312),(1.257,.73,.363),'oak')
    k.box((0,-.528,.502),(1.308,.778,.073),'cut')
    if variant==1:
        bins(k)
    elif variant==2:
        cloth(k)
    elif variant==3:
        from ford_quays import herbseller
        herbseller(k)
    elif variant==4:
        from ford_shopfront import balance
        balance(k)
    else:
        from ford_shopfront import meal
        meal(k)
    banner(k,-.777 if variant==2 else .777,-.904,2.162,.292,(.997,.661,.782,.72,.916)[variant])
    # Rear loading bay: a recessed plank wicket and its weather hood.
    k.box((0,.71,.811),(1.21,.055,1.622),'tar')
    for i in range(7):
        x=(i-3)*.147
        k.box((x,.742,.722),(.14,.053,1.189),'oak' if i%3==0 else 'cut')
    for h in [.369,1.084]:
        k.box((0,.784,h),(1.066,.075,.069),'tar')
    k.beam((-.481,.782,.389),(.481,.782,1.071),.081,.063,'oak')
    k.box((0,.819,1.537),(1.324,.233,.093),'oak')
    for x in [-.413,0,.413]:
        k.box((x,.73,1.858),(.343,.053,.423),'shade')
        k.box((x,.783,1.867),(.046,.069,.413),'cut')
    for x in [-.593,.593]:
        k.beam((x,.736,1.302),(x,.943,1.523),.084,.078,'cut')
    k.panel([(-.691,.682,1.719),(.691,.682,1.719),(.691,.98,1.548),(-.691,.98,1.548)],'moss_tile')
    k.box((0,.962,1.517),(1.396,.066,.068),'cut')
    k.box((0,.792,.113),(1.221,.396,.177),'chalk')
    garden(k,2,DECK,True,variant)
    tendrils(k,2,DECK,('granary','sheaf','linen','herbal','tally')[variant])


def span(k,gap,crown=None):
    r=gap*.5+.027
    n=gap*4+7
    top=DECK-SPRING
    arch(k,r,.57+.073*gap,0,top-.068,n,.751,True,gap)
    if crown is None:
        garden(k,gap,top,False)
    else:
        crown(k,gap,top)
    tendrils(k,gap,top,'arch' if crown is None else 'arbor')
