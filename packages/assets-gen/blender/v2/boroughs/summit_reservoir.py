"""The Court of the Four Lamps. A water stair and four graduated lamp houses."""
from math import cos, pi, sin, tau

from fortress_relief import standard
from keep_stone import courses, oblong, rake, roundel
from summit_mirrors import arcade, doors, light, shell


def _beacon(k,x,y,h,front):
    """The same tower steps up towards the back of the processional court."""
    block=oblong(x,y,.468,.468,.067)
    courses(k,block,[(.457,.084,None),(.761,.084,'stone'),(.849,.043,'fossil'),
                     (1.689,.0,'sand'),(1.836,.012,'lime'),
                     (1.927,.025,'turquoise'),(1.996,-.031,'plaster')],top=True)
    ring=roundel(x,y,8)
    waist=h-1.646
    courses(k,ring,[(1.963,.452,None),(2.114,.412,'lime'),(waist-.359,.312,'sand'),
                    (waist-.267,.321,'fossil'),(waist-.219,.354,'turquoise'),
                    (waist,.483,'plaster'),(waist+.074,.493,'lime')],top=True)
    # Slit reveals follow the batter. Their crowns sit flush on the shaft.
    slope=.10*cos(pi/8)/(waist-2.473)
    base=.412*cos(pi/8)-slope*.248
    courses(k,ring,[(waist-.881,.358,'lime'),(waist-.784,.358,'plaster'),
                    (waist-.734,.347,'turquoise')],bottom=True,top=True)
    for s in (-1,1):
        for t in (-1,1):
            k.box((x+s*.219,y+t*.219,waist+.396),(.107,.111,.692),'plaster')
        for a,b in [(s,0.),(0.,s)]:
            height=waist-3.326
            light(k,x+a*base,y+b*base,2.362,.188,height,(a,b),'lime',
                  pointed=True,inset=slope*height)
    k.drum((x,y,waist+.712),.392,.414,.081,8,'honey')
    k.drum((x,y,waist+.787),.414,.399,.089,8,'turquoise')
    k.dome((x,y,waist+.862),.398,.466,10,'plaster',rings=3)
    k.drum((x,y,h-.341),.074,.019,.341,6,'gold')
    # A visible core of amber inside the four open posts.
    k.drum((x,y,waist+.216),.159,.123,.347,6,'amber')
    k.drum((x,y,waist+.193),.131,.174,.068,6,'gold')
    k.drum((x,y,waist+.531),.047,.024,.213,5,'tar')
    if front:
        standard(k,'desert_oasis',(x,y-.563,1.925),.613,1.114)
    else:
        s=1 if x>0 else -1
        standard(k,'desert_oasis',(x+s*.559,y,1.925),.576,.991,(0.,s))


def _lantern(k):
    """One faceted belt of tall, rhythmically spaced lights under the ivory vault."""
    y=.632
    ring=roundel(0.,y,16)
    courses(k,ring,[(3.423,2.134,None),(3.68,2.166,'plaster'),
                    (3.813,2.141,'turquoise'),(4.021,1.925,'lime'),
                    (4.877,1.925,'sand'),(4.994,2.042,'plaster'),
                    (5.092,2.043,'turquoise'),(5.169,2.066,'honey')],top=True)
    for j in range(16):
        a=j*tau/16
        b=a+pi/16
        light(k,1.889*sin(a),y-1.889*cos(a),4.086,.41,.732,
              (sin(a),-cos(a)),pointed=True)
        k.panel([(1.924*sin(a)+t*cos(a),y-1.924*cos(a)+t*sin(a),z)
                 for t,z in [(0.,4.225),(.083,4.461),(0.,4.621),(-.083,4.461)]],
                'turquoise' if j%2 else 'honey')
        k.box((1.914*sin(b),y-1.914*cos(b),4.477),(.118,.117,.964),'plaster')
    # Slightly bulging haunches draw together before the long copper spine.
    shell(k,0.,y,[(5.149,1.943),(5.391,2.069),(5.778,2.126),(6.152,2.021),
                  (6.516,1.739),(6.869,1.207),(7.197,.632),(7.541,.159)],
          24,'plaster','honey',ribs=12,lip=.037)
    k.drum((0.,y,7.512),.246,.158,.112,12,'turquoise')
    k.drum((0.,y,7.617),.172,.075,.231,8,'gold')
    k.drum((0.,y,7.827),.103,.026,.374,8,'gold')


def _reservoir(k):
    """The stairs rise to a shallow basin. Cross channels catch the side light."""
    ring=oblong(0.,.143,3.237,2.943,.229)
    courses(k,ring,[(.014,.157,None),(.143,.157,'sill'),(.217,.109,'quarry'),
                    (.452,.0,'stone'),(.534,.045,'fossil')],top=True)
    rake(k,0.,-3.441,1.619,.684,.491,6,'lime','chalk')
    y=-2.168
    pool=roundel(0.,y,12)
    courses(k,pool,[(.528,.553,None),(.69,.571,'lime'),(.748,.592,'plaster'),
                    (.749,.491,'fossil'),(.613,.477,'turquoise')])
    k.panel(pool(.491,.688),'turquoise')
    k.drum((0.,y,.656),.136,.089,.381,8,'fossil')
    k.drum((0.,y,1.032),.113,.292,.139,10,'lime')
    k.drum((0.,y,1.163),.292,.279,.071,10,'turquoise')
    k.drum((0.,y,1.229),.082,.026,.281,6,'gold')
    for j in range(6):
        a=(j+.5)*tau/6
        def stream(i,s):
            t=i/4
            r=.274+.123*t
            return r*cos(a)-s*sin(a),y+r*sin(a)+s*cos(a),1.231-.547*t*t
        for i in range(4):
            k.sheet([stream(i,-.018),stream(i,.018),stream(i+1,.018),stream(i+1,-.018)],'porcelain')
    for s in (-1,1):
        k.box((s*1.327,y,.548),(1.578,.347,.051),'turquoise')
        for side in (-1,1):
            k.box((s*1.334,y+side*.188,.594),(1.617,.061,.131),'plaster')


def _wings(k,s):
    """Lower side basins form steps in the skyline, not more towers."""
    x,y=s*2.278,.421
    k.box((x,y,1.288),(1.573,2.814,1.546),'sand')
    k.box((x,y,.702),(1.672,2.931,.289),'lime')
    k.box((x,y,2.071),(1.679,2.925,.145),'turquoise')
    k.box((x,y,2.197),(1.787,2.969,.129),'plaster')
    for i in (-1,0,1):
        u=y+i*.828
        light(k,s*3.067,u,1.011,.637,.884,(s,0.),pointed=True)
    a,b=s*2.453,.074
    courses(k,roundel(a,b,10),[(2.233,.672,None),(2.321,.625,'lime'),
                               (2.598,.625,'sand'),(2.667,.681,'turquoise'),
                               (2.745,.691,'fossil')],top=True)
    k.dome((a,b,2.719),.663,.609,12,'plaster')
    k.drum((a,b,3.299),.079,.03,.203,6,'gold')
    light(k,s*2.494,-.986,.936,.688,.956,pointed=True)
    # Side piers jointly support the smaller arcade and the high central bay.
    x=1.913*s
    k.box((x,-1.224,1.399),(.241,.616,1.762),'plaster')
    k.box((x,-1.248,1.433),(.308,.621,.109),'fossil')
    arcade(k,1.511*s,-1.302,1.453,.338,.622,.089,.424,2.261,pointed=True,n=6)
    light(k,s*1.511,-1.001,.582,.546,1.342,pointed=True)
    k.box((1.498*s,-1.204,2.296),(1.006,.751,.123),'lime')
    k.box((1.517*s,-1.221,2.391),(1.067,.763,.082),'turquoise')


def _iwan(k):
    """High open central recess, two low shadows at either side of it."""
    for s in (-1,1):
        k.box((s*.963,-1.215,2.052),(.293,.714,3.068),'sand')
        k.box((s*.963,-1.215,.721),(.354,.807,.346),'quarry')
        k.box((s*.966,-1.547,1.634),(.127,.118,1.537),'lime')
        k.box((s*.965,-1.32,2.337),(.302,.66,.155),'plaster')
        k.box((s*.963,-1.274,3.881),(.333,.771,.157),'turquoise')
        k.drum((s*.964,-1.285,3.954),.145,.032,.21,8,'gold')
    arcade(k,0.,-1.246,2.329,.811,1.186,.145,.702,3.816,pointed=True,n=12)
    k.box((0.,-1.246,3.842),(2.277,.869,.148),'plaster')
    k.box((0.,-1.629,3.925),(2.163,.149,.074),'honey')
    k.box((0.,-1.63,3.737),(2.099,.137,.092),'turquoise')
    doors(k,0.,-1.002,.534,1.363,2.408,pointed=True)
    for s in (-1,1):
        standard(k,'desert_oasis',(s*.988,-1.707,3.654),.368,.906)
    # A turquoise mosaic follows the arris around the outer arch.
    for i in range(12):
        def inset(j,t):
            a=j*pi/12
            return ((.811+t)*cos(a),-1.611,
                    2.329+(1.186+t)*sin(a)*(1.-.399*abs(cos(a))))
        k.panel([inset(i,.041),inset(i,.096),inset(i+1,.096),inset(i+1,.041)],
                'turquoise')


def _cloister(k):
    """A covered walk on the shady side carries the projecting drum."""
    y=2.239
    for i in (-2,-1,0,1,2):
        light(k,i*.639,2.261,1.156,.526,1.749,(0.,1.),pointed=True)
    for s in (-1,1):
        for x in (.563,1.649):
            k.box((s*x,2.864,1.479),(.132,.147,1.917),'plaster')
            k.box((s*x,2.864,.725),(.217,.234,.397),'lime')
            k.box((s*x,2.864,2.397),(.262,.241,.157),'plaster')
        k.beam((s*1.644,2.864,2.172),(s*1.219,2.864,2.514),.099,.105,'cut')
    k.box((0.,2.861,2.543),(3.619,.206,.156),'cut')
    # Counter-sloped sunshades meet the high wall at the base of its cornice.
    for i in range(9):
        x=-1.848+i*.411
        for low,hi,z1,z2 in [(y,y+.304,3.152,2.798),(y+.304,y+.769,2.798,2.625)]:
            k.sheet([(x,low,z1),(x+.411,low,z1),(x+.411,hi,z2),(x,hi,z2)],
                    'turquoise' if i%2==0 else 'copper')
        k.sheet([(x,y+.769,2.625),(x+.411,y+.769,2.625),
                 (x+.206,y+.769,2.421)],'honey' if i%2 else 'turquoise')
    standard(k,'desert_oasis',(0.,3.064,2.576),.838,1.299,(-1.,0.))


def four_lamps(k):
    _reservoir(k)
    hall=oblong(0.,.632,2.114,1.629,.467)
    courses(k,hall,[(.507,.119,None),(.873,.099,'lime'),(.941,.0,'fossil'),
                    (3.281,.0,'sand'),(3.388,.08,'turquoise'),
                    (3.529,.126,'plaster')],top=True)
    _cloister(k)
    for s in (-1,1):
        _wings(k,s)
        _beacon(k,s*2.664,-2.209,5.778,True)
        _beacon(k,s*2.628,2.467,7.044,False)
        for u in (-1,0,1):
            light(k,s*2.115,.632+u*.773,2.404,.428,.715,(s,0.),pointed=True)
        light(k,s*1.411,-1.0,2.453,.47,.791,pointed=True)
    _iwan(k)
    _lantern(k)
