"""Two freight quays: woven nets on ash poles and a rail-borne chain hoist."""
from math import sin

from bastion_standards import standard
from dock_boats import paddle, slip
from dock_tackle import bale, barrel, slings
from works import spindle, wheel


def seine(k):
    """Raised fish net. Cork floats pull down a knotted edge between shear legs."""
    from nordic_viking_keel import fish

    for v in (-.835,.684):
        for s in (-1,1):
            k.beam((.941+s*.308,v,.867),(.941+s*.007,v,2.285),.071,.063,'cut')
        k.box((.941,v,2.192),(.154,.104,.127),'madder')
        k.drum((.941,v,2.204),.111,.068,.157,6,'reed')
        k.drum((.941,v,2.352),.081,.056,.114,6,'turquoise')

    def p(u,t):
        yr = -.835+u*1.519
        return (.933-.139*t*(1.-t), yr, 2.181-.433*u*(1.-u)-.613*t*(1.+.078*sin(12*u)))

    for j in range(6):
        a,b=j/6,(j+1)/6
        k.beam(p(a,0.),p(b,0.),.033,.031,'tar')
        k.beam(p(a,1.),p(b,1.),.021,.019,'reed')
        k.drum(p(a,0.),.043,.038,.078,6,'gold')
        for t in range(3):
            c,d=t/3,(t+1)/3
            for i,m in enumerate(('linen','reed')):
                k.beam(p(a,c if i else d),p(b,d if i else c),.014,.013,m)
    for i in range(4):
        x,y,z = p((i+1.)/5,.967)
        fish(k,x,y,z,.482+.031*i,west=True)


def reed_market(k):
    """Bolt of red cloth on the steps, open packed corn and cocoa on the landing."""
    from meso_sun_stone import basket, coping, palapa, pier, taper
    x,y=-.631,.868
    taper(k,x,y,.877,1.352,1.072,.179,'lime')
    taper(k,x,y,1.04,1.265,.991,.098,'turquoise',.009)
    for s in (-1,1):
        for t in (-1,1):
            pier(k,x+s*.523,y+t*.387,1.118,.784,.158,'madder')
        k.box((x+s*.523,y,1.858),(.231,1.047,.128),'sand')
    k.box((x,y,1.931),(1.337,1.02,.168),'turquoise')
    k.box((x,y,2.011),(1.381,1.056,.09),'fossil')
    palapa(k,x,y,2.07,1.543,1.157,.594,ridge=.529)
    k.box((x,1.221,1.483),(1.118,.161,.706),'lime')
    k.box((x,1.247,1.562),(1.21,.193,.109),'madder')
    standard(k,'meso_sun',(-1.398,.909,1.923),.591,.673,(0.,-1.))
    coping(k,x,.341,.859,.669,.241,.118,4)
    k.box((-.911,.218,.989),(.342,.361,.166),'fossil')
    bale(k,-.904,.18,1.067,.329,.256,.131,'madder')
    for j in range(3):
        basket(k,x+(j-1)*.288,.733,1.132,.14,'straw')
    basket(k,-.903,-.457,.879,.21,'straw')
    paddle(k,(-1.181,-.874,.914),(-.69,-.817,.893),'madder')
    paddle(k,(-1.115,-.999,.903),(-.718,-1.055,.886),'turquoise')
    bale(k,.846,1.085,w=.648,d=.377,h=.278,skin='turquoise')
    bale(k,.878,1.048,1.163,.473,.279,.204,'felt')
    seine(k)


def girder(k, x, y, upper, lower, mat):
    """Paired rail shoes keyed into the bolted outriggers."""
    k.box((x,y,(upper+lower)/2),(.149,.156,upper-lower),mat)
    k.box((x,y,upper-.065),(.194,.201,.103),'iron')
    k.box((x,y,lower+.082),(.225,.227,.176),'stone')
    k.box((x,y,lower+.192),(.199,.204,.062),'iron')


def bridge(k, eyes):
    """Overhead trolley. Keep the span high enough to lift the ribs off the slip."""
    y=-.216
    for s in (-1,1):
        x=.766*s
        for v in (.254,-.654):
            girder(k,x,v,2.078,.873,'tar')
            k.beam((x,v,1.458),(x,y,2.067),.083,.095,'oak')
        k.box((x,-.224,2.056),(.179,1.162,.151),'iron')
        k.box((x,-.222,2.141),(.141,1.127,.071),'gold')
        for v in (-.371,.042):
            spindle(k,(x,v,2.232),.091,.085,'iron','x','gold',8)
    for v in (-.361,.013):
        for z in (2.278,2.562):
            k.box((0.,v,z),(1.879,.091,.086),'iron')
        for j in range(7):
            u=-.883+.252*j
            k.beam((u,v,2.239+.309*(j%2)),(u+.249,v,2.271+.309*((j+1)%2)),
                   .049,.058,'oak')
    k.box((0.,y,2.403),(.307,.519,.209),'tar')
    spindle(k,(0.,-.419,2.409),.128,.165,'gold','y','iron',9)
    spindle(k,(0.,-.508,2.409),.069,.113,'iron','y','gold',8)
    slings(k, eyes, (0.,-.421,2.401), 1.791)
    # Reduction gear drives both stops on the far side of the trolley.
    wheel(k,(.953,-.773,1.516),.348,.083,12,'iron','gold','y',teeth=True)
    spindle(k,(.953,-.329,1.516),.067,1.087,'tar','y','iron',7)
    for v in (-.634,.112):
        k.box((.958,v,1.226),(.139,.144,.704),'oak')
        k.box((.946,v,1.511),(.251,.197,.159),'iron')


def iron(k, eyes):
    """Riveter's tool room. Blast shutters on the west; a cowled vent behind it."""
    from ironforge_guild_works import bank, flue, hood
    bank(k,-.369,.967,1.932,.822,1.879,foot=1.102,base=.869)
    hood(k,-.365,.961,1.923,2.141,1.005,.483,tile='coal')
    flue(k,-.987,1.046,2.141,2.801,.335)
    for s in (-1,1):
        u=-.365+s*1.094
        k.box((u,.961,1.886),(.067,1.055,.121),'tar')
        k.box((u,.998,2.091),(.071,.579,.058),'cut')
        k.beam((-.381+s*.914,1.39,1.164),(-.381+s*.316,1.39,1.78),.064,.074,'oak')
        k.beam((-.987+s*.207,.845,2.706),(-.987+s*.079,.961,2.797),.032,.033,'iron')
    k.box((-1.338,.955,1.768),(.09,.814,.096),'tar')
    standard(k,'ironforge_guild',(-1.423,.934,1.761),.578,.694,(0.,-1.))
    k.door(-.163,.552,.895,.583,.814)
    k.box((-.389,1.369,1.491),(1.905,.078,.082),'oak')
    k.window(-.915,.552,1.214,.377,.493,'iron')
    for v in (.757,1.208):
        k.box((.994,v,1.068),(.564,.364,.381),'brick')
        k.box((.994,v,1.238),(.602,.383,.134),'iron')
        k.drum((.994,v,1.293),.139,.11,.137,8,'tar')
    barrel(k,-1.137,-.239,.163)
    barrel(k,-1.119,.107,.152)
    bridge(k,eyes)


def quay(k, style):
    eyes=slip(k,style)
    if style=='meso_sun':
        reed_market(k)
    else:
        iron(k,eyes)
