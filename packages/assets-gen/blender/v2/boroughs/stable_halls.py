"""Palace stud, fjord longhouse and the guild's raised hayloft."""
from math import cos, pi, sin, tau

from bastion_standards import standard
from stable_courts import crib, farrier, litter, rail, shed, truss
from stable_horses import horse


def eastern(k):
    # A two-bay high saddle room rides over the right-hand wing.
    style = 'east_asia'
    shed(k,1.148,'oxblood','plaster','cut')
    k.roof((0,.704,1.291),2.886,1.455,.411,'moss_tile','oxblood',hip=.33,sweep=.114)
    k.box((.529,.743,1.754),(1.071,.847,.542),'plaster')
    k.box((.529,.742,2.036),(1.159,.942,.121),'oxblood')
    k.box((.529,.741,2.139),(.856,.768,.176),'tar')
    for j in (-1,0,1):
        for y in (.323,1.162):
            k.box((.529+.504*j,y,1.769),(.09,.094,.553),'oxblood')
    for x in (.274,.784):
        k.window(x,.316,1.635,.302,.291,'oxblood')
    for s in (-1,1):
        k.box((.529+.537*s,.731,1.891),(.069,.943,.098),'oxblood')
        k.beam((.529+.459*s,.741,2.333),(.529+.617*s,.741,2.453),.051,.058,'cut')
        k.drum((.529+.614*s,.741,2.421),.042,.028,.087,7,'gold')
    k.roof((.529,.741,1.982),1.65,1.24,.356,'jade','cut',hip=.316,sweep=.11)
    for i in range(4):
        x=-1.254+.824*i
        for j in range(3):
            k.box((x,.201-.053*j,1.163+.062*j),(.143+.079*j,.19,.053),'gold' if j==1 else 'oxblood')
    k.box((-.016,.117,1.049),(.604,.096,.384),'tar')
    farrier(k,-.016,.044,1.019,.178)
    for x in (-.836,.812):
        standard(k,style,(x,.094,1.131),.381,.486)
    # The broad cloth at the end is visible when the eave hides the stall signs.
    k.box((-1.258,.736,1.069),(.098,1.172,.151),'oxblood')
    standard(k,style,(-1.363,.746,1.114),.488,.632,(0.,-1.))
    litter(k,.014,-.681,1.344,.697)
    horse(k,(-.04,-.636),-.53,.901,'grey_mare',cloth='madder')
    rail(k,[(-1.283,.079),(-1.284,-.642),(-1.184,-1.304),(-.416,-1.332)],
         high=.473,trim='oxblood')
    rail(k,[(.549,-1.334),(1.232,-1.317),(1.253,-.738),(1.253,.116)],high=.46)
    crib(k,.945,-.806,length=.669,stone=True,rotation=pi/2)
    truss(k,-.984,-.127)
    truss(k,-.938,-.571)


def nordic(k):
    # Solid plank ends on the long axis and deeply cut verge boards.
    shed(k,1.101,'tar','oak','cut')
    k.roof((0,.707,1.189),2.863,1.46,.876,'reed','tar')
    for s in (-1,1):
        x=1.277*s
        k.sheet([(x,.07,1.168),(x,1.347,1.168),(x,.71,2.048)],'oak')
        for i in range(-3,4):
            h=.892-.214*abs(i)
            k.box((x,.706+.149*i,1.148+.5*h),(.096,.117,h),'cut' if i%2 else 'tar')
        for d in (-1,1):
            k.beam((s*1.364,.707+.696*d,1.168),(s*1.364,.707-.166*d,2.255),
                   .084,.114 if d>0 else .094,'tar')
            k.beam((s*1.364,.707-.15*d,2.223),(s*1.371,.707-.233*d,2.325),.083,.077,'cut')
            k.beam((s*1.371,.707-.233*d,2.325),(s*1.371,.707-.269*d,2.26),.047,.068,'oak')
        k.box((s*1.312,.699,1.036),(.113,1.185,.247),'cut')
        k.box((s*1.423,.707,2.052),(.103,.086,.097),'cut')
        k.box((s*1.31,.702,1.458),(.097,.43,.379),'tar')
        farrier_end(k,s*1.379,.702,1.434,.181,-s*pi*.5)
    for j in (-1,0,1):
        k.beam((j*.746,.031,1.251),(j*.746,.712,2.093),.05,.07,'oak')
        k.beam((j*.746,1.38,1.251),(j*.746,.712,2.093),.05,.067,'oak')
    standard(k,'nordic_viking',(-1.402,.685,1.118),.519,.654,(0.,-1.))
    k.box((-.841,.184,.951),(.605,.104,.415),'tar')
    for j,(r,tone) in enumerate(((.256,'tar'),(.219,'team'),(.067,'gold'))):
        k.extrude([(-.841+r*cos(a*tau/12),.14-j*.024,.899+r*sin(a*tau/12))
                   for a in range(12)],(0.,-.032,0.),tone)
    litter(k,-.038,-.644,1.371,.805)
    horse(k,(-.193,-.618),-.293,.877,'dun',relaxed=True,cloth='indigo')
    rail(k,[(-1.263,.128),(-1.365,-.698),(-1.168,-1.241),(-.451,-1.274)],high=.441)
    rail(k,[(.416,-1.23),(1.241,-1.237),(1.318,-.526),(1.251,.078)],high=.449)
    crib(k,.657,-.721,length=.678,rotation=1.262)
    truss(k,.969,-.192)
    truss(k,.989,-.702)
    k.crate(-1.003,-.134,.04,.328,.352,.362)


def farrier_end(k,x,y,z,r,angle):
    from siege_fittings import turn
    start=len(k.verts)
    farrier(k,0.,0.,z,r)
    turn(k,start,x,y,angle)


def guild(k):
    # Heavy draft team waiting under the working end of a loft hoist.
    k.box((0,1.218,.623),(2.67,.19,1.218),'brick')
    k.box((0,.916,1.291),(2.746,.941,.214),'oak')
    k.roof((0,.911,1.39),2.874,.985,.324,'coal','tar',hip=.17)
    for i in (-1,0,1):
        for y in (.534,1.164):
            k.box((i*1.266,y,.669),(.132,.137,1.345),'tar')
            k.box((i*1.266,y,.24),(.215,.21,.455),'brick')
            k.box((i*1.266,y,.466),(.226,.219,.08),'iron')
        for s in (-1,1):
            if i*s<=0:
                k.beam((i*1.266,.534,.855),(i*1.266+.365*s,.534,1.216),.079,.086,'cut')
    k.box((0,.836,1.773),(.97,.811,.853),'brick')
    for x in (-.427,.427):
        k.box((x,.427,1.793),(.091,.113,.812),'iron')
        k.box((x,.867,2.146),(.114,1.021,.092),'cut')
    k.box((0,.425,1.798),(.654,.055,.644),'shade')
    k.box((0,.393,1.567),(.78,.06,.173),'oak')
    farrier(k,.047,.383,1.879,.213)
    k.roof((0,.864,2.158),1.396,1.096,.489,'coal','cut',axis='y')
    for y in (.387,1.285):
        k.sheet([(-.639,y,2.11),(.639,y,2.11),(0,y,2.634)],'oxblood')
        k.box((0,y,2.311),(.064,.094,.616),'tar')
    k.box((0,1.398,2.61),(.105,.127,.096),'cut')
    k.beam((0,.856,2.31),(0,-.329,2.31),.101,.107,'oak')
    k.beam((0,.416,1.991),(0,-.167,2.284),.084,.074,'iron')
    k.drum((0,-.287,1.691),.018,.018,.625,5,'tar')
    k.crate(0,-.288,1.443,.389,.331,.286)
    for x in (-.792,.814):
        standard(k,'ironforge_guild',(x,.36,1.331),.462,.583)
    for s in (1,-1):
        lattice=[(1.273*s,.442),(1.312*s,-.36),(1.333*s,-1.289),(.73*s,-1.32)]
        rail(k,lattice,high=.529,trim='iron')
        litter(k,.711*s,-.481,.585,.868)
    horse(k,(-.706,-.33),-1.754,.877,'chestnut',cloth='smoke')
    horse(k,(.694,-.28),-1.283,.826,'grey_mare',relaxed=True)
    rail(k,[(0,.325),(0,-.581),(0,-1.315)],high=.511,trim='iron')
    crib(k,.451,-1.162,length=.596,stone=True)
    truss(k,-1.057,.109)
