"""A brass voice under blue eaves and a wind-cut stair of hanging jade."""
from math import cos, sin

from abbey_cloisters import bell, herb
from east_asia_roofs import lamp, post, screen, tiles
from fortress_relief import standard
from keep_stone import courses, oblong
from meso_sun_stone import agave, pier, stairs, taper


def _lantern(k,x,y):
    k.drum((x,y,.033),.167,.133,.099,8,'quarry')
    k.drum((x,y,.128),.076,.061,.281,8,'sill')
    k.box((x,y,.421),(.242,.239,.067),'stone')
    k.box((x,y,.548),(.142,.143,.198),'amber')
    for s in (-1,1):
        for t in (-1,1):
            k.box((x+s*.075,y+t*.075,.563),(.035,.035,.218),'tar')
    k.box((x,y,.657),(.231,.228,.052),'sill')
    k.drum((x,y,.679),.224,.046,.131,8,'slate')
    k.drum((x,y,.803),.057,.032,.073,7,'quarry')


def _plum(k,x,y):
    """A twisted branch over the gravel, staying below the open gallery."""
    def limb(a,b,w):
        k.beam((x+a[0],y+a[1],a[2]),(x+b[0],y+b[1],b[2]),w,w*.82,'tar')
    limb((0,0,.033),(-.059,-.038,.321),.09)
    limb((-.059,-.038,.321),(.049,-.018,.587),.063)
    for i,(a,b,z) in enumerate([(-.153,.083,.509),(.066,.128,.697),(-.069,-.138,.77)]):
        limb((-.043,-.031,.348) if not i else (.026,-.019,.553),(a,b,z),.044)
        for j in range(4):
            u=x+a+.087*cos(2.4*j)
            v=y+b+.084*sin(2.4*j)
            m=('sage','rose','blossom','rose')[j]
            k.drum((u,v,z-.032+.015*j),.112,.081,.091+.021*sin(j*2.52),6,m)


def bronze(k):
    """A visible hollow bell, hanging striker and bracketed open pavilion."""
    y=.183
    base=oblong(0.,y,1.122,.908,.103)
    courses(k,base,[(.013,.071,None),(.131,.071,'stone'),(.176,.004,'quarry'),
                    (.367,.0,'sill'),(.454,.061,'chalk')],top=True)
    stairs(k,0.,-1.438,.044,1.098,.679,.406,6,.098)
    for s in (-1,1):
        for t in (-1,1):
            x,v=.858*s,y+t*.639
            post(k,x,v,.451,2.076,.158,ornate=True)
            k.box((x,v,.722),(.207,.205,.088),'oxblood')
            k.box((x,v,1.742),(.207,.206,.086),'cut')
        # Railings stop on either side of the entry, not across it.
        for j in range(5):
            k.box((.859*s,y+(j-2)*.245,.654),(.056,.058,.398),'oxblood')
        for z in (.537,.856):
            k.box((.861*s,y,z),(.081,1.211,.071),'cut')
        k.box((s*.858,y,1.997),(.162,1.633,.149),'tar')
        k.box((0.,y+s*.635,1.981),(2.091,.19,.173),'oxblood')
        k.beam((.857*s,y-.629,1.593),(.544*s,y-.638,1.977),.079,.064,'cut')
        k.beam((.689*s,y-.636,1.967),(.566*s,y-.744,1.762),.03,.028,'tar')
        lamp(k,.565*s,y-.744,1.763,.31)
        _lantern(k,.731*s,-1.17)
    # An amber lattice behind the empty side bays catches the depth of the hall.
    screen(k,0.,y+.696,.464,1.421,1.36,paper='felt',wood='tar')
    k.box((0.,y+.739,1.041),(1.46,.079,1.263),'tar')
    for j in range(-4,5):
        k.box((j*.15,y+.78,1.132),(.053,.069,1.155),'cut')
    k.box((0.,y+.79,1.691),(1.521,.088,.102),'oxblood')
    k.box((0.,y-.384,1.889),(1.812,.179,.142),'tar')
    for s in (-1,1):
        k.box((s*.719,y-.021,1.944),(.091,1.239,.106),'oak')
        k.beam((s*.125,y-.385,1.867),(s*.039,y-.381,1.653),.053,.048,'iron')
    bell(k,0.,y-.379,1.682,.432,'copper','gold',16)
    k.drum((0.,y-.379,1.113),.376,.349,.051,16,'gold')
    for v in (y-.522,y+.234):
        k.beam((-.541,v,1.993),(-.543,v,.925),.021,.019,'tar')
    k.beam((-.543,y-.649,.924),(-.543,y+.374,.924),.106,.102,'oak',True)
    k.box((0.,y,2.042),(1.972,1.526,.139),'cut')
    tiles(k,(0.,y,2.109),2.811,2.329,.468,.192,'slate',hip=.379,detail=1,gilt=True)
    # A smaller enclosed register above the bell carries the green crown.
    k.box((0.,y,2.639),(1.309,1.155,.681),'plaster')
    for s in (-1,1):
        for t in (-1,1):
            k.box((.657*s,y+.571*t,2.732),(.143,.149,.641),'oxblood')
        screen(k,0.,y+.581*s,2.531,1.073,.381,paper='shade',wood='cut')
        screen(k,.667*s,y,2.523,.862,.411,side=s,paper='shade',wood='cut')
        k.box((0.,y+.611*s,2.947),(1.673,.132,.185),'oxblood')
        k.box((.667*s,y,2.968),(.15,1.488,.176),'cut')
    tiles(k,(0.,y,3.052),2.388,1.923,.592,.227,'jade',hip=.387,detail=1,gilt=True)
    for s in (-1,1):
        standard(k,'east_asia',(.853*s,y-.816,1.728),.331,.714)
    standard(k,'east_asia',(-.985,y,1.967),.414,.744,(0.,-1.))
    standard(k,'east_asia',(0.,y+.872,1.674),.396,.701,(-1.,0.))
    _plum(k,-1.135,-1.014)
    herb(k,1.136,-.977,.025,.216)


def _jade_chimes(k):
    """Two broken steps in silhouette, three separately hung mineral pendants."""
    for s in (-1,1):
        for i in range(4):
            x=s*(.911-i*.149)
            h=3.009+i*.211
            taper(k,x,.359,2.478,.187,.484,h-2.478,'lime',.012)
            k.box((x,.359,h+.023),(.192,.544,.101),'fossil')
            k.box((x,.087,h-.104),(.143,.058,.137),'turquoise')
            k.box((x,.632,h-.104),(.143,.057,.137),'clay')
        k.box((s*.467,.362,3.764),(.226,.576,.134),'turquoise')
        k.box((s*.467,.362,3.847),(.152,.46,.068),'gold')
        for v,h in ((.613,3.08),(.464,3.299)):
            k.box((v*s,.103,h-.123),(.091,.09,.213),'clay')
            k.box((v*s,.051,h-.081),(.066,.047,.079),'gold')
    k.box((0.,.23,3.549),(.907,.266,.108),'tar')
    k.box((0.,.089,3.539),(.73,.044,.057),'gold')
    for i in (-1,0,1):
        x=i*.207
        top=3.104+abs(i)*.17
        k.beam((x,.125,3.541),(x,.112,top),.029,.028,'gold')
        k.drum((x,.112,top-.034),.095,.068,.087,7,'gold')
        k.drum((x,.112,top-.227),.069,.079,.207,7,'turquoise')
        k.drum((x,.112,top-.302),.018,.069,.101,7,'jade')


def _spill(k,s):
    """A pair of small spillways below the stair, not an extension of the lot."""
    x=.958*s
    taper(k,x,-.827,.028,.567,.907,.271,'stone',.034)
    k.box((x,-.831,.31),(.551,.898,.047),'lime')
    k.box((x,-.813,.345),(.412,.741,.038),'turquoise')
    for t in (-1,1):
        k.box((x+t*.228,-.866,.412),(.081,.786,.183),'fossil')
    k.box((x,-1.227,.412),(.53,.085,.188),'fossil')
    k.box((x,-.496,.827),(.377,.332,1.008),'stone')
    for j in range(3):
        k.box((x,-.609+.013*j,1.348-.113*j),(.478-j*.066,.287,.122),
              ('turquoise','fossil','clay')[j])
    for t in (-1,1):
        k.box((x+t*.137,-.733,1.204),(.097,.072,.091),'gold')
        k.box((x+t*.135,-.727,1.103),(.061,.089,.124),'fossil')
    k.box((x,-.707,1.182),(.177,.204,.164),'shade')
    k.sheet([(x-.061,-.813,1.171),(x+.061,-.813,1.171),
             (x+.053,-.946,.352),(x-.048,-.946,.352)],'turquoise')
    k.box((x,-.986,.373),(.232,.092,.032),'porcelain')
    k.box((x,-1.264,.265),(.211,.058,.201),'clay')
    k.box((x,-1.289,.262),(.122,.054,.116),'turquoise')


def jade(k):
    for z,w,d,h,m in [(.013,2.721,1.902,.17,'sill'),(.177,2.68,1.875,.366,'stone'),
                      (.533,2.574,1.768,.072,'turquoise'),(.599,2.556,1.753,.345,'lime'),
                      (.932,2.446,1.647,.115,'clay'),(1.035,2.54,1.782,.137,'fossil')]:
        taper(k,.0,.387,z,w,d,h,m,min(.092,h*.313),.077)
    stairs(k,0.,-1.431,.05,1.006,1.168,1.124,10,.123)
    for s in (-1,1):
        _spill(k,s)
        for t in (-1,1):
            pier(k,s*.817,.322+t*.517,1.165,1.056,.251,'turquoise')
        k.box((s*.989,.831,1.69),(.135,.355,.986),'quarry')
        k.box((s*.683,1.018,1.715),(.441,.183,1.123),'lime')
        k.box((s*.693,1.097,1.862),(.257,.071,.362),'turquoise')
        k.box((s*.688,1.155,1.862),(.118,.062,.184),'gold')
    # The inner stone altar is in shadow behind the column pair.
    k.box((0.,.443,1.373),(.926,.586,.417),'stone')
    k.box((0.,.429,1.604),(1.063,.664,.117),'fossil')
    k.box((0.,.366,1.732),(.427,.314,.163),'gold')
    for s in (-1,1):
        k.pot(s*.392,.323,1.661,.089,.189,'jade')
        k.box((.792*s,.319,2.085),(.258,1.406,.114),'cut')
        for j in range(4):
            k.box((s*1.143,-.267+.383*j,2.335),(.061,.203,.099),'turquoise')
        for j in range(3):
            k.box((s*1.246,-.143+.511*j,.687),(.092,.132,.402),'quarry')
            k.box((s*1.248,-.143+.511*j,.866),(.105,.164,.098),'fossil')
    taper(k,0.,.368,2.177,2.308,1.441,.096,'fossil',-.041)
    k.box((0.,.356,2.332),(2.316,1.431,.136),'madder')
    for i in range(-4,5):
        k.box((i*.221,-.367,2.328),(.112,.046,.081),'gold')
    taper(k,0.,.368,2.387,2.541,1.619,.144,'fossil',.045)
    _jade_chimes(k)
    for s in (-1,1):
        standard(k,'meso_sun',(s*.813,-.392,2.334),.426,.697)
        standard(k,'meso_sun',(s*1.209,.419,2.296),.463,.699,(0.,s))
        agave(k,s*1.267,-.781,.027,.18)
