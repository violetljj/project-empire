"""The jaws of dawn. The stair divides two flanking batteries, not a pyramid."""
from math import cos, sin, tau

from bastion_standards import standard
from keep_stone import courses, loopholes, oblong
from meso_sun_stone import agave, pier, stairs, taper


def disk(k, x, y, z, r):
    """Turned bronze ring, a raised centre and four rays cast as separate stones."""
    def face(d, radius, tone):
        k.extrude([(x+radius*cos(i*tau/16), y-d, z+radius*sin(i*tau/16))
                   for i in range(16)], (0,-.061,0), tone)
    face(0.,r,'oxblood')
    face(.049,r*.85,'gold')
    face(.092,r*.51,'honey')
    for i in range(4):
        c, s = cos(i*tau/4), sin(i*tau/4)
        k.box((x+c*r*1.19,y-.061,z+s*r*1.19),(r*.472,.092,r*.472),'gold')
        k.box((x+c*r*1.44,y-.026,z+s*r*1.44),(r*.379,.126,r*.379),'turquoise')


def frets(k, y, h, span, n):
    """Return stepped fret; no raised gold across an entire façade."""
    pitch=span/n
    for i in range(n):
        x=(i+.5-n/2)*pitch
        # A compact Greek-key scroll with a deliberate dark square inside.
        ring=[(-.487,-.184),(-.171,-.184),(-.171,.027),(.106,.027),
              (.106,-.121),(.001,-.121),(.001,-.217),(.229,-.217),(.229,.138),
              (-.278,.138),(-.278,-.066),(-.487,-.066)]
        k.extrude([(x+a*pitch,y,h+b*pitch) for a,b in ring],(0,-.038,0),'gold')


def _snout(k, x, y, z):
    """A pair of lantern niches cut as watchful, square-jawed felines."""
    taper(k,x,y,.023,.502,.49,z-.128,'stone',.042)
    k.box((x,y,z+.041),(.423,.414,.263),'stone')
    k.box((x,y-.128,z+.248),(.467,.341,.186),'lime')
    k.box((x,y-.304,z+.263),(.153,.092,.105),'sill')
    for s in (-1,1):
        k.box((x+s*.114,y-.233,z+.118),(.069,.119,.147),'fossil')
        k.box((x+s*.137,y-.191,z+.416),(.117,.085,.103),'shade')
        k.box((x+s*.138,y-.229,z+.42),(.063,.047,.064),'gold')
        k.box((x+s*.166,y+.026,z+.582),(.144,.133,.16),'lime')
    k.box((x,y,z+.425),(.443,.353,.227),'lime')
    k.box((x,y-.164,z+.52),(.473,.162,.061),'turquoise')
    k.box((x,y-.086,z-.057),(.439,.406,.117),'fossil')


def _battery(k, s):
    """Four courses of decreasing setback; the crenels face over the approach."""
    x,y=s*1.596,-1.325
    ring=oblong(x,y,.548,.619,.085)
    courses(k,ring,[(.029,.309,None),(.222,.309,'sill'),(.276,.287,'quarry'),
                    (.69,.136,'stone'),(.761,.188,'fossil'),(.829,.188,'clay'),
                    (.881,.165,'turquoise'),(1.284,.037,'stone'),(1.311,.097,'lime'),
                    (1.461,.097,'fossil'),(1.513,.0,'oxblood')])
    loopholes(k,ring,.0,1.513,2.172,(0,0,2,0,2,0,2,0),.181,.293,'lime','chalk')
    courses(k,ring,[(2.172,.0,None),(2.245,.097,'quarry'), (2.322,.097,'turquoise'),
                    (2.441,.113,'fossil')],top=True)
    # The corner teeth are tied together by a continuous curb.
    for d in (-1,1):
        k.box((x+d*.513,y,2.518),(.136,1.212,.167),'lime')
        k.box((x,y+d*.528,2.518),(.984,.148,.18),'quarry')
        for f in (-1,1):
            taper(k,x+d*.516,y+f*.542,2.584,.253,.26,.338,'lime',.027)
            k.box((x+d*.516,y+f*.542,2.94),(.253,.258,.076),'fossil')
        k.box((x+d*.517,y,2.687),(.179,.228,.235),'sand')
    k.box((x,y-.56,2.633),(.234,.164,.306),'lime')
    k.box((x,y-.568,2.798),(.284,.185,.086),'turquoise')
    standard(k,'meso_sun',(x,-2.151,2.326),.647,1.162)
    disk(k,x,-1.913,2.674,.102)


def _gate(k):
    stairs(k,0.,-2.463,.038,1.082,.839,.461,6,.149)
    k.box((0.,-1.301,.249),(1.518,.683,.502),'stone')
    for s in (-1,1):
        _snout(k,s*.726,-2.054,.378)
        taper(k,s*.706,-1.294,.419,.47,.762,1.392,'stone',.047,.039)
        for j in range(3):
            k.box((s*.545,-1.315,1.572+j*.093),(.167+.144*j,.641+j*.008,.094),'lime')
        k.box((s*.519,-1.668,1.029),(.101,.089,1.098),'fossil')
    k.box((0.,-1.284,1.895),(1.976,.829,.139),'turquoise')
    k.box((0.,-1.306,2.083),(2.03,.843,.251),'clay')
    k.box((0.,-1.304,2.263),(2.074,.877,.109),'fossil')
    frets(k,-1.726,2.097,1.829,4)
    k.box((0.,-1.336,1.207),(1.017,.122,1.353),'shade')
    for j in range(-3,4):
        k.box((j*.133,-1.409,1.151),(.127,.06,1.318),'tar' if j%2 else 'oak')
    for h in (.749,1.412):
        k.box((0.,-1.451,h),(.956,.043,.079),'oxblood')
    for s in (-1,1):
        k.box((s*.583,-1.327,2.497),(.304,.289,.426),'lime')
        k.box((s*.582,-1.327,2.721),(.339,.321,.073),'turquoise')
    disk(k,0.,-1.48,1.183,.169)


def _comb(k):
    """Pierced summit: twin openings, gold disk and stepped mineral crown."""
    y=.807
    taper(k,0.,y,3.594,2.634,.886,.18,'quarry',.02)
    k.box((0.,y,4.23),(1.084,.536,.931),'lime')
    # Sunset side: copper inset in the back of the crest instead of a disk.
    for i in range(3):
        k.box((0.,y+.278+i*.037,4.218),(.797-.218*i,.053,.684-.201*i),
              ('oxblood','turquoise','gold')[i])
    for s in (-1,1):
        taper(k,1.006*s,y,3.767,.239,.467,.572,'stone',.018)
        k.box((s*.858,y,4.377),(.733,.546,.176),'fossil')
        k.box((s*.681,y,4.516),(.568,.452,.146),'turquoise')
        k.box((s*.513,y,4.658),(.511,.51,.144),'lime')
        for dx in (.674,.836):
            k.box((dx*s,y,4.087),(.037,.302,.454),'oxblood')
    taper(k,0.,y,4.661,1.308,.648,.141,'oxblood',.013)
    taper(k,0.,y,4.79,1.02,.689,.118,'fossil',.021)
    taper(k,0.,y,4.89,.55,.577,.153,'gold',.019)
    disk(k,0.,y-.274,4.257,.359)


def _highcourt(k):
    shell=oblong(0.,1.132,1.729,.864,.171)
    courses(k,shell,[(.022,.394,None),(.221,.394,'sill'), (.732,.206,'stone'),
                     (.817,.25,'quarry'),(.869,.25,'clay'),(1.387,.073,'stone'),
                     (1.486,.126,'lime'),(1.549,.128,'turquoise'),(1.581,.0,'quarry')])
    loopholes(k,shell,.0,1.581,2.136,(0,0,3,0,7,0,3,0),.142,.277,'lime','sill')
    courses(k,shell,[(2.136,.0,None),(2.213,.075,'quarry'),(2.268,.075,'oxblood'),
                     (2.327,.079,'fossil')],top=True)
    # Raised command porch. Its pillars and shadow stripe frame a dark door.
    for u in (-1.235,-.716,.716,1.235):
        pier(k,u,.519,2.312,.891,.165,inlay='turquoise')
    ring=oblong(0.,1.211,1.38,.437,.038)
    loopholes(k,ring,.0,2.305,3.169,(0,0,2,0,5,0,2,0),.172,.421,'stone','quarry')
    k.box((0.,1.644,2.453),(2.734,.118,.186),'quarry')
    for s in (-1,1):
        k.box((1.333*s,1.622,2.766),(.148,.148,.83),'lime')
        k.box((1.336*s,1.629,2.986),(.178,.179,.103),'turquoise')
    k.box((0.,.764,2.736),(.795,.118,.896),'shade')
    k.box((0.,.69,2.785),(.331,.079,.943),'oak')
    k.box((0.,.683,3.142),(1.035,.199,.172),'cut')
    for s in (-1,1):
        k.box((s*1.011,.757,2.662),(.307,.048,.621),'sill')
    taper(k,0.,1.052,3.145,2.984,1.58,.141,'fossil',-.053)
    k.box((0.,1.052,3.391),(3.006,1.528,.23),'clay')
    frets(k,.297,3.415,2.902,6)
    taper(k,0.,1.052,3.488,3.196,1.616,.134,'fossil',.023)
    k.box((0.,-.449,.249),(1.438,1.003,.493),'stone')
    stairs(k,0.,-.951,.495,1.052,1.362,1.837,16,.146)
    for s in (-1,1):
        # Shoulder-stones carry the court from the staircase over to the side ramparts.
        for j in range(3):
            h=1.224+.32*j
            taper(k,s*1.134,-.829+.393*j,.023,.867,.471,h,'stone',.091,.038)
            k.box((s*1.134,-.829+.393*j,h+.044),(.831,.397,.134),'lime')
            k.box((s*1.134,-.829+.393*j,h+.133),(.8,.334,.058),'turquoise')
    _comb(k)


def solar_axis(k):
    _gate(k)
    _highcourt(k)
    for j in range(-3,4):
        k.box((j*.445,1.948,2.406),(.368,.214,.212),'lime')
        k.box((j*.445,1.948,2.553),(.413,.244,.082),'quarry')
    standard(k,'meso_sun',(0.,2.162,2.536),.652,1.086,(-1.,0.))
    for s in (-1,1):
        _battery(k,s)
        x=s*1.863
        taper(k,x,.359,.018,1.167,2.914,.666,'stone',.221,.134)
        taper(k,x,.359,.683,.858,2.597,.142,'fossil',.014)
        ring=oblong(x,.359,.333,1.266,.07)
        slots=(0,0,4,0,0,0,0,0) if s==1 else (0,0,0,0,0,0,4,0)
        loopholes(k,ring,.0,.822,1.457,slots,.15,.318,'stone','fossil')
        k.box((x,.359,1.494),(.687,2.418,.099),'turquoise')
        k.box((x,.359,1.579),(.834,2.548,.132),'lime')
        for j in range(3):
            y=-.354+j*.408
            k.box((s*2.146,y,1.741),(.162,.238,.297),'fossil')
            k.box((s*2.126,y,1.913),(.21,.259,.078),'quarry')
        # Overlapping wing walls close the free corners under the terraces.
        for y in (-.435,.507):
            taper(k,s*2.184,y,.048,.519,.326,.559,'stone',.082)
            k.box((s*2.236,y,.674),(.358,.337,.164),'lime')
            k.box((s*2.238,y,.792),(.371,.35,.081),'clay')
            k.box((s*2.163,y,1.146),(.184,.183,.624),'quarry')
        k.box((s*1.681,1.149,2.439),(.282,.904,.263),'quarry')
        k.box((s*1.684,1.149,2.593),(.325,.986,.064),'turquoise')
        standard(k,'meso_sun',(s*1.854,1.134,2.545),.478,.771,(0.,s))
        agave(k,s*1.316,-2.344,.018,.137)
        agave(k,s*2.287,-2.206,.023,.188)
