"""The house of rain. Water and suspended jade share a single vertical axis."""
from math import cos, sin, tau

from fortress_relief import standard
from meso_sun_gardens import cascade, tuft
from meso_sun_masons import cornice, medallion, staircase, talud
from meso_sun_stone import agave, taper


def _cistern(k, x):
    """A projecting stone basin with chamfered sides and a deep scalloped lip."""
    def ring(w,h):
        return [(x+w*a,-.799+w*b,h) for a,b in (
            (-1.,1.), (-1.,-1.19), (-.72,-1.62), (-.26,-1.814),
            (.36,-1.81), (.747,-1.586), (1.,-1.175), (1.,1.))]

    loop = ring(.305,.022)
    for radius,z,mat in [(.273,.183,'sill'), (.277,.278,'stone'), (.312,.371,'stone'),
                         (.317,.439,'quarry'), (.261,.456,'chalk'), (.239,.289,'sill')]:
        nxt = ring(radius,z)
        k.join(loop,nxt,mat)
        loop = nxt
    k.panel(ring(.249,.37),'copper')
    # The stream strikes a patch of white water. The far end reflects sky.
    k.drum((x,-.995,.368),.109,.061,.037,9,'porcelain')
    k.drum((x-.092,-1.127,.371),.052,.052,.006,6,'sage')
    k.drum((x+.063,-1.14,.372),.077,.068,.009,7,'leaf')
    for i in range(6):
        a = tau*i/6
        k.sheet([(x+.063,-1.14,.381),
                 (x+.063+.031*cos(a+.76),-1.14+.031*sin(a+.76),.413),
                 (x+.063+.054*cos(a),-1.14+.054*sin(a),.459),
                 (x+.063+.031*cos(a-.76),-1.14+.031*sin(a-.76),.413)],'blossom')


def _spring(k, x):
    _cistern(k, x)
    taper(k,x,-.535,.308,.45,.439,.903,'stone',.067,.056)
    cornice(k,x,-.53,1.178,.496,.519,.164,'quarry','stone','brick')
    # Broad snout, two short teeth and the shadow under the jaw.
    taper(k,x,-.744,1.075,.291,.247,.101,'stone',-.041,.036)
    taper(k,x,-.719,.938,.289,.198,.141,'shade',-.012,.024)
    for s in (-1,1):
        k.beam((x+s*.117,-.824,1.097),(x+.091*s,-.842,.997),
               .061,.057,'chalk',bevel=True)
        k.box((x+s*.098,-.769,1.237),(.081,.071,.059),'gold')
    # The water initially clears the lip, gathering into a narrow stream
    # as it falls. Twisted silver edges catch the light on the way down.
    stream = [(-.771,1.021,.062),(-.877,.997,.072),(-.939,.924,.056),
              (-.977,.768,.042),(-.993,.417,.038),(-1.01,.384,.076)]

    def drop(step,a):
        y,z,r = stream[step]
        return x+r*a+.009*sin(step), y-.017*cos(6*a+step*.36), z

    for i in range(len(stream)-1):
        for a,b,mat in [(-1.,-.49,'turquoise'), (-.49,.34,'copper'),
                        (.34,.57,'porcelain'), (.57,1.,'turquoise')]:
            k.sheet([drop(i+1,a),drop(i+1,b),drop(i,b),drop(i,a)],mat)


def _vault(k):
    """The roof is carried on deep corbels so the shadows frame the altar."""
    for s in (-1,1):
        for y in (-.165,.868):
            x = s*.791
            taper(k,x,y,1.147,.422,.451,.206,'stone',.059,.049)
            taper(k,x,y,1.345,.306,.328,.649,'lime',.044,.037)
            taper(k,x,y,1.975,.258,.309,.193,'quarry',-.091,.033)
            k.beam((x,y,1.838),(.513*s,y,2.139),.192,.174,'stone',bevel=True)
        k.beam((s*.812,-.372,2.161),(s*.812,1.105,2.161),
               .311,.159,'oak',bevel=True)
        # Small votive niches either side of the rear door.
        taper(k,s*.534,.974,1.162,.4,.293,1.047,'stone',.032,.037)
        k.box((s*.512,1.092,1.672),(.201,.112,.447),'tar')
        k.box((s*.512,1.14,1.697),(.074,.059,.28),'jade')
        # A band of weathered plaster between two incised tongues of colour.
        k.beam((x+.124*s,-.165,1.342),(x+.102*s,-.165,2.017),.121,.105,'sill')
        k.beam((x+.171*s,-.165,1.613),(x+.155*s,-.165,2.03),.075,.034,'copper')
    taper(k,0,.369,1.136,.937,.573,.283,'sill',.089)
    cornice(k,0,.351,1.417,1.077,.607,.137,'chalk','stone','oak')
    for s in (-1,1):
        k.pot(s*.378,.317,1.551,.098,.206,'copper')
    k.drum((0,.342,1.554),.151,.217,.135,8,'gold')
    k.drum((0,.342,1.684),.205,.183,.011,8,'shade')
    # Heavy cornice: shadow at the throat, then a narrow sunlit upper bevel.
    taper(k,0,.361,2.14,2.096,1.294,.127,'stone',-.089,.053)
    cornice(k,0,.368,2.239,2.452,1.617,.195,'chalk','stone','brick')
    for s in (-1,1):
        standard(k,'meso_sun',(s*.784,-.457,2.305),.407,.655)
        standard(k,'meso_sun',(s*1.241,.419,2.305),.426,.699,(0.,s))


def _chime(k, n):
    x = n*.214
    z = 2.663+abs(n)*.121
    da = .038*sin(n+1)

    def loop(height,r):
        return [(x+r*cos(j*tau/7)+da*(.39-height), .212+r*sin(j*tau/7),
                 z+height) for j in range(7)]

    k.beam((x,.237,3.505),(x,.212,z+.419),.026,.024,'oak')
    ring = loop(0.,.011)
    for h,r,m in [(.117,.064,'jade'),(.321,.087,'turquoise'),(.334,.102,'sill'),
                  (.408,.068,'gold'),(.458,.025,'gold')]:
        nxt = loop(h,r)
        k.join(ring,nxt,m)
        ring = nxt


def _comb(k):
    """The tall split gable carries the ringing beam above five pendants."""
    y = .345
    for s in (-1,1):
        x = .704*s
        # Two fins with an actual slit between them, held by a projecting cap.
        taper(k,x,y,2.419,.533,.815,.256,'stone',.079,.067)
        for j in (-1,1):
            taper(k,x*.98+j*.116,y,2.615,.159,.466,.816,
                  'lime' if j*s == -1 else 'quarry',.029,.027)
        taper(k,x*.957,y,3.36,.315,.453,.187,'stone',-.086,.041)
        taper(k,s*.937,y,2.423,.358,.655,.495,'stone',.063,.051)
        k.beam((s*.938,y,2.837),(s*.756,y,3.305),.347,.16,'quarry',bevel=True)
        # Two tongues of faded red help the cords stand out against the stone.
        k.beam((x,.061,2.619),(x*.957,.021,3.426),.092,.062,'brick')
        k.beam((x,.039,3.245),(s*.506,.039,3.528),.092,.116,'sill',bevel=True)
        taper(k,s*.928,y,2.916,.295,.629,.087,'quarry',.029,.043)
        # Lift the central stone above the drip edge. Open notches in the
        # backing let the sky break the straight outline of the lintel.
        k.beam((s*.821,y,3.532),(s*.392,y,3.875),.396,.161,'stone',bevel=True)
        taper(k,s*.442,y,3.661,.186,.351,.215,'stone',.027,.021)
        taper(k,s*.714,y,3.637,.251,.425,.124,'quarry',.023,.038)
    k.beam((-.731,.261,3.507),(.731,.261,3.507),.321,.126,'tar',bevel=True)
    cornice(k,0,y,3.529,1.913,.721,.153,'quarry','stone','oak')
    taper(k,0,y,3.667,.602,.477,.225,'stone',.072,.031)
    cornice(k,0,y,3.867,.929,.465,.109,'quarry','stone','brick')
    # The four-ray sun straddles the lintel, leaving the middle chime free.
    taper(k,0,.039,3.492,.526,.182,.324,'sill',.042,.039)
    medallion(k,0,-.061,3.702,.221,'copper')
    for n in range(-2,3):
        _chime(k,n)


def rain_house(k):
    talud(k,0,.37,.026,2.688,1.893,.691,.165,bands=3,pitch=.457)
    taper(k,0,.37,.706,2.431,1.632,.321,'lime',.085,.078)
    cornice(k,0,.37,.978,2.543,1.794,.184)
    staircase(k,0,-1.437,.04,1.002,.941,1.122,10,.137)
    for s in (-1,1):
        _spring(k,.949*s)
        agave(k,s*1.278,-.703,.035,.188)
    _vault(k)
    _comb(k)
    # The chime court itself is kept bare. New growth is confined to the
    # two dark return channels, the ledge and the spillway feet.
    for s in (-1,1):
        tuft(k,s*1.263,-1.072,.036,.176,'blossom')
        cascade(k,s*1.242,.876,.99,.223,(s,0))
        tuft(k,s*.842,-.174,2.425,.146,'straw')
    cascade(k,.674,-.443,2.43,.151)
    cascade(k,-1.2,.643,2.432,.167,(-1,0))
