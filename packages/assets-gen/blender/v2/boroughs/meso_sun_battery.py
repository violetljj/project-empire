"""The paired ballistae fire past a clear central stair.

A palm shelter over the garrison door gives this shorter battery a distinct
silhouette from both the stone keep and the much lighter timber outpost.
"""
from math import cos, sin

from bastion_armory import rack, scorpion
from bastion_battery import battery
from bastion_standards import standard
from meso_sun_masons import medallion, staircase
from meso_sun_reeds import palapa
from meso_sun_stone import agave, taper


def _merlons(k,f,start,count,z):
    """Chamfered shot shields, chipped on the outward corner."""
    pitch = f.length/count
    for i in range(count):
        u = (i+.5-count*.5)*pitch+start
        r = pitch*(.336+.046*sin(17*i))
        rise = .217-.026*cos(i*5.7)

        def loop(t, width, d):
            height = z+t*rise
            points = [(-.79,.011),(.88,.011),(1.,-.023),(1.,-d+.032),
                      (.84,-d),(-.93,-d),(-1.,-d+.029),(-1.,-.035)]
            return [f(u+x*r*width,v,height-v*.136*t) for x,v in points]

        body = loop(-.058,1.,.221)
        for h,breadth,d,m in [(.743,.782,.177,'stone' if i%2 else 'quarry'),
                              (.916,.801,.178,'quarry'),(1.,.747,.163,'chalk')]:
            high = loop(h,breadth,d)
            k.join(body,high,m)
            body=high
        k.panel(body,'quarry')


def _guardhouse(k,deck):
    """An open-fronted shelter: the door sits well behind the roof beams."""
    taper(k,0,.938,deck,1.723,.491,.789,'stone',.023,.063)
    taper(k,0,.617,deck,1.167,.239,.768,'sill',.026,.041)
    k.box((0,.514,deck+.343),(.806,.067,.709),'shade')
    for s in (-1,1):
        k.box((s*.18,.47,deck+.34),(.347,.058,.664),'tar')
        for i in range(3):
            k.box((s*(.064+.108*i),.439,deck+.338),(.089,.028,.634),'oak')
        for h in (.171,.526):
            k.box((s*.183,.416,deck+h),(.337,.038,.06),'cut')
        for y in (.326,.918):
            x = s*.794
            taper(k,x,y,deck-.011,.333,.319,.193,'stone',.061,.039)
            taper(k,x,y,deck+.176,.219,.215,.54,'lime',.024,.031)
            taper(k,x,y,deck+.696,.177,.184,.141,'quarry',-.043,.022)
            k.beam((x,y,deck+.529),(.533*s,y,deck+.814),.122,.117,'stone')
        k.beam((s*.79,.053,deck+.801),(s*.79,1.202,deck+.801),.166,.131,'oak')
        k.beam((s*.79,.306,deck+.53),(s*.79,.082,deck+.796),.109,.126,'cut')
    k.beam((-1.154,.133,deck+.831),(1.154,.133,deck+.831),.138,.128,'tar',bevel=True)
    # A long ridge pole, parallel to the line of the battery. The eave
    # throws a deep shadow over the portal but clears the two siege engines.
    palapa(k,0,.672,deck+.909,2.32,1.373,.471,1.127)
    for x in (-1.049,-.474,.474,1.049):
        k.beam((x,.021,deck+.839),(x,.631,deck+.914),.071,.089,'cut')
    taper(k,0,.114,deck+.658,.536,.206,.318,'stone',.041,.035)
    medallion(k,0,.003,deck+.82,.185)
    standard(k,'meso_sun',(-.797,.003,deck+.798),.356,.532)


def _foot(k,s,deck):
    x = .943*s
    # Two projecting stone roots break the long straight revetment.
    for j in (-1,1):
        a = x+.254*j
        taper(k,a,-1.301,.024,.194,.327,.449,'sill',.036,.032)
        taper(k,a,-1.274,.444,.145,.251,.284,'stone',.017,.026)
        taper(k,a,-1.271,.717,.163,.229,.125,'quarry',-.016,.026)
    taper(k,s*1.28,-.474,.061,.248,.274,.472,'sill',.057,.031)
    agave(k,s*1.294,-.293,.037,.159)
    # The sight rests between two racks, away from the centre walk.
    rack(k,.73*s,-.184,deck,4)
    k.drum((.871*s,-.736,deck-.006),.248,.214,.116,8,'sill')
    scorpion(k,.871*s,-.736,deck+.11,s*.182,.558)


def ramparts(k):
    plan = [(-1.427,-1.398),(-.527,-1.398),(-.527,-.269),(.527,-.269),
            (.527,-1.398),(1.427,-1.398),(1.427,-.47),(1.257,-.47),
            (1.257,.29),(1.461,.29),(1.461,1.342),(-1.461,1.342),
            (-1.461,.29),(-1.257,.29),(-1.257,-.47),(-1.427,-.47)]
    deck = .94
    faces = battery(k,plan,[
        (.024,1.,None),(.156,.988,'sill'),(.238,.94,'stone'),(.315,.961,'quarry'),
        (.408,.908,'stone'),(.773,.908,':lime'),(.821,.941,'stone'),
        (.873,.936,'sill'),(deck,.923,'chalk')
    ],[1,0,0,0,1,1,0,0,0,1,3,1,0,0,0,1],reveal='stone')
    staircase(k,0,-1.421,.042,.747,1.193,.9,9,.113)
    for i in (0,4,5,7,9,10,11,13,15):
        f = faces[i]
        stop = .098 if i in (5,11) else -.098 if i in (9,15) else 0.
        f.bar(k,stop,-.092,deck+.071,f.length-2*abs(stop),.208,.151,'stone')
        _merlons(k,f,stop*.5,5 if i==10 else 2,deck+.147)
    for i in (7,13):
        faces[i].hang(k,'meso_sun',deck+.104,.406,.634)
    _guardhouse(k,deck)
    for s in (-1,1):
        _foot(k,s,deck)
