"""Twin guarded staircases in the straits; strapped brick and iron at the mint."""
from math import cos, sin, pi
import byzantine_med as sea
from bastion_standards import standard
from keep_stone import courses, loopholes, oblong, roundel, rake
from vault_balance import chest, weigh, seal, disc


def turret(k,x,y):
    ring=roundel(x,y,10)
    courses(k,ring,[(.019,.464,None),(.184,.447,'snow'),(.236,.412,'brick'),
                    (.369,.394,'chalk'),(1.056,.378,'snow'),
                    (1.129,.383,'brick'),(1.422,.374,'snow'),(1.49,.384,'brick')])
    # The two inner quarters are embedded in the roof of the counting room.
    openings=[1,1,1,1,0,0,0,0,1,1] if x>0 else [1,1,1,0,0,0,0,1,1,1]
    loopholes(k,ring,.384,1.49,2.121,openings,.112,.318,'snow','lime')
    courses(k,ring,[(2.121,.384,None),(2.179,.419,'brick'),
                    (2.261,.448,'lime'),(2.344,.364,'brick')],top=True)
    sea._cupola(k,x,y,2.342,.409,.326,'terra',flutes=7,trim='clay')
    standard(k,'byzantine_med',(x,y-.46,1.437),.389,.784)


def registry(k):
    x,y=.0,.602
    body=oblong(x,y,1.129,.608,.071)
    courses(k,body,[(.023,.134,None),(.167,.111,'snow'),(.261,.016,'brick'),
                    (.506,.0,'snow')])
    loopholes(k,body,0.,.506,1.542,[0,0,3,0,5,0,3,0],.168,.469,'snow','brick')
    courses(k,body,[(1.542,.0,None),(1.636,.043,'brick'),(1.687,.049,'lime'),
                    (1.867,.025,'snow'),(1.939,.061,'brick'),
                    (2.023,.088,'lime')],top=True)
    # Let the gallery continue behind the two sentry domes.
    sea._hip(k,.0,.575,2.011,2.618,1.763,.619)
    for s in (-1,1):
        for j in range(3):
            t=.218+j*.372
            k.box((s*1.139,t,.818),(.179,.118,1.523),'lime')
            k.box((s*1.133,t,1.432),(.222,.179,.106),'brick')
            k.box((s*1.131,t,.337),(.226,.18,.146),'brick')
        for i in range(3):
            k.box((s*1.194,.246+i*.366,1.844),(.134,.148,.122),'chalk')
        turret(k,s*.917,-.084)
    # A triple window lights the clerk's loft, recessed under a separate return.
    sea._block(k,0.,-.132,.064,1.247,.537,1.473)
    sea._walk(k,[-.579,-.193,.193,.579],-.383,1.465,1.821,2.117,.061,.147,small=True)
    k.box((.0,-.189,1.829),(1.187,.217,.706),'shade')
    sea._hip(k,.0,-.168,2.164,1.488,.948,.321,axis='y')
    for s in (-1,1):
        k.box((s*.493,-.413,.807),(.108,.117,1.036),'chalk')
        k.box((s*.495,-.421,1.107),(.153,.152,.106),'brick')
    k.arch((0.,-.459,1.091),.461,.102,.156,'brick',n=10,rise=.276)
    k.arch((0.,-.521,1.091),.444,.048,.062,'lime',n=10,rise=.245)
    seal(k,0.,-.423,.207,.793,.941,wood='tar',plate='iron')
    rake(k,0.,-1.101,.77,.547,.198,4,'lime','chalk')
    standard(k,'byzantine_med',(0.,1.319,1.783),.502,.894,(-1.,0.))
    weigh(k,.897,-1.045,h=1.384,arm=.389,angle=-.672,stone='lime')
    chest(k,-.861,-1.066,angle=-.312,wood='oxblood')


def rivet(k,x,y,z,w=.057):
    k.box((x,y,z),(w,w*.779,w),'cut')


def mint(k):
    x,y=0.,.457
    base=oblong(x,y,1.083,.699,.237)
    courses(k,base,[(.014,.241,None),(.196,.209,'stone'),(.314,.119,'sill'),
                    (.711,.019,'brick'),(.799,.044,'iron'),(.857,.049,'cut'),
                    (1.179,.0,'stone')])
    loopholes(k,base,0.,1.179,1.661,[0,0,3,0,4,0,3,0],.181,.254,'brick','sill')
    courses(k,base,[(1.661,.0,None),(1.748,.058,'iron'),(1.879,.102,'brick'),
                    (1.947,.103,'cut'),(1.998,.067,'iron'),
                    (2.403,-.213,'coal'),(2.464,-.229,'iron')],top=True)
    # Heavy rolled straps wrap around a chamfered masonry shell and the roof.
    for a,b,c,d in zip(base(.219,.167),base(.0,1.629),base(.112,1.924),base(-.234,2.471)):
        k.beam(a,b,.113,.117,'iron')
        k.beam(b,c,.146,.143,'iron')
        k.beam(c,d,.113,.092,'iron')
        rivet(k,b[0],b[1],b[2],.117)
    for s in (-1,1):
        for j in (-1,0,1):
            t=.574*j
            k.beam((t,y+s*.808,1.973),(t*.734,y+s*.452,2.488),.065,.063,'iron')
        for j in (-1,1):
            u=1.263*s
            k.beam((u,y+.213*j,.231),(u*.856,y+.213*j,1.736),.134,.125,'iron')
            k.box((u,y+.212*j,.231),(.199,.181,.089),'cut')
    # A low grille vents the counting chamber. An iron mask over the vault
    # door carries a separate bronze seal; no boiler or furnace stack.
    k.box((.0,y,2.555),(1.315,.581,.207),'shade')
    for i in range(-4,5):
        k.box((i*.157,y,2.553),(.043,.62,.212),'cut' if i%4==0 else 'iron')
    k.box((.0,y,2.706),(1.463,.754,.117),'iron')
    k.roof((.0,y,2.765),1.548,.871,.179,'coal','iron',hip=.337)
    for s in (-1,1):
        k.box((s*.555,-.379,.797),(.188,.311,1.241),'stone')
        k.box((s*.556,-.525,.796),(.129,.087,1.265),'iron')
        for j in range(3):
            t=.349+j*.359
            k.box((s*.554,-.457,t),(.231,.257,.078),'iron')
            rivet(k,s*.555,-.583,t)
    k.box((0.,-.32,.842),(1.032,.261,1.36),'tar')
    k.arch((.0,-.374,1.286),.516,.168,.275,'stone',rise=.376)
    k.arch((.0,-.478,1.289),.481,.086,.129,'iron',rise=.378)
    for j in range(9):
        a=j*pi/8
        rivet(k,.524*cos(a),-.546,1.291+.417*sin(a))
    k.box((0.,-.428,1.337),(1.033,.174,.102),'iron')
    for j in range(1,8):
        a=j*pi/8
        k.beam((0.,-.479,1.349),(.492*cos(a),-.481,1.303+.384*sin(a)),
               .035,.045,'cut')
    disc(k,0.,-.531,1.384,.099)
    # The delivery lane has four counter windows and three riveted retaining
    # straps, but no competing entrance behind the assay desk.
    for j in range(4):
        u=(j-1.5)*.424
        k.box((u,1.162,1.264),(.218,.115,.044),'sill')
        k.box((u,1.16,1.583),(.227,.104,.052),'cut')
    for j in (-1,0,1):
        u=j*.422
        k.beam((u,1.358,.143),(u,1.151,1.763),.113,.113,'iron')
        for h in (.243,.811,1.413):
            rivet(k,u,1.422-h*.106,h,.082)
    for s in (-1,1):
        for t in (-1,0,1):
            u=.467+.318*t
            k.box((s*1.114,u,1.6),(.091,.189,.063),'sill')
            k.box((s*1.118,u,1.253),(.093,.184,.061),'cut')
        for v in (-1,1):
            for h in (.709,1.424):
                rivet(k,s*(1.281-.116*h),.457+v*.211,h,.088)
    seal(k,.0,-.432,.224,.84,1.032,wood='iron',plate='tar',edge='cut')
    rake(k,.0,-1.163,.775,.537,.194,4,'stone','iron')
    for s in (-1,1):
        standard(k,'ironforge_guild',(s*.807,-.382,1.75),.359,.774)
    standard(k,'ironforge_guild',(-1.229,.471,1.712),.501,.833,(0.,-1.))
    standard(k,'ironforge_guild',(0.,1.283,1.738),.474,.699,(-1.,0.))
    weigh(k,.883,-.99,h=1.423,angle=-.536,wood='iron')
    chest(k,-.89,-1.073,angle=-.267,wood='oxblood')
