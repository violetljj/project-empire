"""Aegis • the bond store under the armourer's turret.
Ironforge • a proof house with a plated vault and louvred monitor.
"""
from math import cos, sin, pi
from arsenal_works import arms, gate, mark, powder
from bastion_battery import Front
from bastion_standards import standard
from keep_stone import courses, loopholes, oblong, rake, roundel


def timber_gable(k,x,front,back,z,w,rise):
    """Short return gable over the loading doors; protect the seal from rain."""
    h=z+rise
    k.extrude([(x-w*.48,back,z),(x+w*.48,back,z),(x,back,h-.026)],(0.,front-back,0.),'plaster')
    k.roof((x,(front+back)*.5,z),w+.114,back-front+.199,rise+.041,'slate','tar',axis='y')
    for side in (-1,1):
        k.beam((x+side*w*.48,front-.071,z-.015),(x,front-.071,h),.074,.089,'oak')
        k.beam((x+side*w*.321,front-.025,z+.035),(x,front-.025,h-.221),.053,.05,'tar')
    k.box((x,front-.027,z+.104),(.097,.078,rise*.51),'oak')
    k.box((x,front-.012,z),(w,.154,.099),'tar')


def warder(k,x,y):
    shell=roundel(x,y,8)
    courses(k,shell,[(.021,.429,None),(.318,.404,'stone'),(.419,.34,'quarry'),
                     (1.431,.331,'stone'),(1.587,.368,'quarry'),(1.683,.349,'sill')])
    loopholes(k,shell,.349,1.683,2.239,1,.109,.261,'stone')
    courses(k,shell,[(2.239,.349,None),(2.357,.409,'quarry'),(2.411,.426,'stone'),
                     (2.464,.454,'tar'),(2.529,.46,'cut'),
                     (2.638,.317,'coal'),(3.128,.042,'slate')],top=True)
    for a,b in zip(shell(.327,2.619),shell(.043,3.129)):
        k.beam(a,b,.028,.034,'copper')
    for p in shell(.365,2.303):
        k.box(p,(.078,.09,.133),'sill')
    k.drum((x,y,3.114),.063,.017,.176,7,'gold')
    standard(k,'west_europe',(x-.429,y,2.187),.422,.648,(0.,-1.))


def ordnance(k):
    x,y=.026,.493
    shell=oblong(x,y,1.124,.681,.125)
    courses(k,shell,[(.016,.125,None),(.214,.115,'stone'),(.291,.069,'quarry'),
                     (.336,0.,'sill')])
    loopholes(k,shell,0.,.336,1.219,[5,0,3,0,5,0,3,0],.134,.336,'stone')
    courses(k,shell,[(1.219,0.,None),(1.317,.045,'stone'),(1.372,.062,'quarry'),
                     (1.433,.071,'tar'),(1.749,.068,'plaster'),
                     (1.816,.074,'oak')],top=True)
    for i in range(4):
        a,b=(shell(.071,0.)[j] for j in (2*i,2*i+1))
        f=Front(a,b)
        bays=3 if i%2 else 5
        for j in range(bays):
            u=f.length*((j+.5)/bays-.5)
            f.bar(k,u-f.length/bays*.5,0.,1.587,.059,.068,.397,'tar')
            k.beam(f(u-.129,0.,1.443),f(u+.129,0.,1.741),.045,.039,'oak')
            f.bar(k,u,-.006,1.277,.12,.168,.182,'quarry')
    for side in (-1,1):
        for t in (-.299,.302):
            u=x+1.173*side
            k.beam((u+side*.031,y+t,.169),(u,y+t,1.266),.144,.162,'stone')
            k.box((u,y+t,1.209),(.213,.179,.085),'quarry')
    for j in range(-2,3):
        xj=x+.415*j
        k.box((xj,y+.692,1.004),(.26,.126,.056),'quarry')
    # Two narrow high vents across the long ridge, kept clear of the turret.
    k.roof((x,y,1.799),2.621,1.781,.767,'slate','tar',hip=.19)
    for u in (.246,.796):
        k.box((u,y,2.58),(.311,.305,.304),'tar')
        for j in range(3):
            k.box((u,y,2.525+.068*j),(.338,.337,.025),'cut')
        k.roof((u,y,2.702),.469,.412,.166,'coal','oak',hip=.154)
    # The lower corners of each cross gable bear on the console below.
    for s in (-1,1):
        for j in range(3):
            k.box((s*.675,-.425-.068*j,1.283+.074*j),(.139,.129,.096),'oak')
    for side in (-1,1):
        k.box((side*.619,-.238,.753),(.231,.398,1.353),'stone')
        k.box((side*.619,-.221,.239),(.321,.553,.223),'quarry')
        k.box((side*.619,-.239,1.256),(.286,.468,.093),'sill')
        k.beam((side*.61,-.331,1.042),(side*.61,-.589,1.389),.121,.126,'oak')
    k.box((0.,-.285,1.421),(1.618,.477,.227),'stone')
    k.arch((0.,-.424,1.014),.49,.116,.154,'quarry',10,.27)
    k.box((0.,-.218,.812),(1.01,.189,1.272),'shade')
    gate(k,0.,-.307,.164,.917,1.009)
    rake(k,0.,-.887,.941,.439,.137,3)
    timber_gable(k,0.,-.592,.331,1.504,1.558,.791)
    mark(k,0.,-.651,1.798,1.001)
    warder(k,-.983,.704)
    standard(k,'west_europe',(-.898,-.326,1.416),.401,.779)
    standard(k,'west_europe',(.927,-.326,1.416),.411,.777)
    standard(k,'west_europe',(.263,1.327,1.414),.476,.746,(-1.,0.))
    arms(k,Front((-1.332,-.796),(-.623,-1.042)),pitch=.162)
    powder(k,Front((.582,-.888),(1.299,-.768)))
    k.crate(1.202,-.392,.038,.307,.296,.381)
    k.crate(1.224,-.399,.409,.263,.255,.238)


def vault(k,x,front,back,base,r,high):
    """Transverse forged hoops and long iron plates, over a radial fanlight."""
    n=12
    def sec(i,y,d=0.):
        return x+(r+d)*cos(i*pi/n), y, base+(high+d)*sin(i*pi/n)
    k.extrude([sec(i,back,-.071) for i in range(n+1)],(0.,front-back,0.),'brick')
    k.panel([sec(i,front-.011,-.098) for i in range(n+1)],'shade')
    for j in range(1,n):
        k.beam((x,front-.041,base),sec(j,front-.041,-.069),.028,.045,'cut')
    for i in range(n):
        a,b=front-.132,back+.068
        k.sheet([sec(i,a),sec(i,b),sec(i+1,b),sec(i+1,a)],'coal' if i%3 else 'slate')
        k.beam(sec(i,a),sec(i,b),.046,.047,'iron')
    for at in (front-.117,front+.371,back-.455,back+.058):
        for i in range(n):
            k.beam(sec(i,at,.022),sec(i+1,at,.022),.073,.063,'iron')
            if at<front and i%2:
                k.box(sec(i,at-.032,.018),(.048,.033,.043),'cut')
    for s in (-1,1):
        k.box((x+s*r,(back+front)*.5,base),(.117,back-front+.295,.104),'iron')
    k.box((x,front-.045,base),(2*r+.067,.196,.107),'iron')
    k.box((x,back+.009,base),(2*r+.039,.113,.103),'iron')
    for i in range(2,n,3 if r>.6 else 6):
        k.beam((x,back+.015,base),sec(i,back+.015),.042,.063,'oak')


def proof_house(k):
    x,y=-.309,.417
    pier=oblong(x,y,.839,.806,.078)
    courses(k,pier,[(.021,.117,None),(.176,.094,'stone'),(.527,0.,'stone'),
                    (.587,.019,'iron'),(.663,0.,'cut')])
    loopholes(k,pier,0.,.663,1.469,[0,0,3,0,4,0,3,0],.181,.424,'brick')
    courses(k,pier,[(1.469,0.,None),(1.573,.088,'brick'),
                    (1.623,.097,'iron')],top=True)
    vault(k,x,-.391,1.25,1.614,.941,.682)
    for i in range(4):
        u=-.268+i*.461
        k.beam((x-.993,u,.108),(x-.869,u,1.597),.163,.171,'stone')
        for h in (.573,1.361):
            k.box((x-.968+.072*h,u,h),(.202,.187,.082),'iron')
    # Slatted monitor over the vaulted roof, not a furnace stack.
    k.box((x,.497,2.311),(.579,1.139,.429),'tar')
    for i in range(4):
        k.box((x,.497,2.313+i*.057),(.609,1.189,.037),'oak')
    for side in (-1,1):
        for t in (-1,1):
            k.box((x+side*.274,.496+t*.571,2.378),(.082,.072,.359),'iron')
        u=x+side*.643
        k.box((u,-.466,.771),(.23,.262,1.506),'brick')
        k.box((u,-.476,.213),(.269,.321,.348),'stone')
        k.box((u,-.593,.916),(.115,.068,1.151),'iron')
        for h in (.406,1.317):
            k.box((u,-.479,h),(.258,.334,.095),'iron')
    k.roof((x,.497,2.553),.752,1.348,.228,'coal','iron',hip=.168,axis='y')
    k.box((x,-.468,1.387),(1.459,.245,.256),'stone')
    k.box((x,-.496,1.509),(1.518,.268,.083),'cut')
    gate(k,x,-.431,.159,1.054,1.142,'tar',trim='oak')
    rake(k,x,-1.036,.963,.461,.128,3,'stone','sill')
    mark(k,x,-.582,1.797,1.124)
    # A lower independent store on the right. Split its lintel from the central one.
    k.box((.915,.526,.724),(.741,1.369,1.368),'brick')
    k.box((.914,.511,.189),(.768,1.439,.309),'stone')
    k.box((.919,.511,1.413),(.838,1.491,.151),'iron')
    for j in range(3):
        k.box((1.268,.059+j*.472,.862),(.136,.154,1.158),'stone')
    vault(k,.927,-.217,1.244,1.469,.46,.323)
    standard(k,'ironforge_guild',(.936,-.304,1.391),.548,.849)
    standard(k,'ironforge_guild',(-1.331,.463,1.478),.546,.858,(0.,-1.))
    standard(k,'ironforge_guild',(.943,1.344,1.393),.488,.802,(-1.,0.))
    arms(k,Front((-1.291,-.719),(-.868,-1.191)),n=3,pitch=.155)
    powder(k,Front((.481,-.882),(1.216,-.783)),n=2,r=.179)
    k.crate(1.17,-.399,.034,.314,.335,.328)
