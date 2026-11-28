"""Striped awning, mile marker and working cargo yard for the caravan post."""
from math import cos, pi, sin, tau
from building_craft import Joinery
from civ6_details import face
from gen_courts import grid_face, tube
from gen_guilds import circular_section
from landmark6_carving import hoop
from royal_masonry import clipped, place, spun


def canopy(g):
    left,right=-.830,-.059
    strips=12
    def fabric(u,v):
        pleat=.010*cos(6*tau*u)
        return (left+(right-left)*u,-.313-.396*v,.656-.162*v-.031*sin(pi*v)+pleat*(.25+.75*v))
    for i in range(strips):
        color=('burgundy','burgundy','indigo','indigo')[i%4]
        nodes=[fabric((i+u/3)/strips,v/7) for v in range(8) for u in range(4)]
        faces=[(j*4+k,j*4+k+1,(j+1)*4+k+1,(j+1)*4+k) for j in range(7) for k in range(3)]
        grid_face(g,nodes,faces,color,(0,-.4,1))
        for t in (.06,.91):
            line=[fabric((i+t)/strips,v/7) for v in range(8)]
            for (x,y,z),(xx,yy,zz) in zip(line,line[1:]):
                face(g,[(x-.0015,y,z+.0025),(x+.0015,y,z+.0025),
                        (xx+.0015,yy,zz+.0025),(xx-.0015,yy,zz+.0025)],'weft',(0,-.4,1))
        flap=[]
        for u in range(7):
            x,y,z=fabric((i+u/6)/strips,1)
            flap.append((x,y-.003,z-.037-.026*sin(pi*u/6)))
        top=[fabric(i/strips,1),fabric((i+1)/strips,1)]
        face(g,[*top,*reversed(flap)],color,(0,-1,0))
        tube(g,flap,.003,'weft',5)
        for t in (.18,.5,.82):
            x,y,z=flap[round(t*6)]
            g.stick((x,y,z),(x+.001,y-.003,z-.014),.004,'weft',.002,5)
    for x in (left+.018,right-.018):
        g.stick((x,-.691,.059),(x,-.704,.511),.028,'woodgrain',.024,10)
        for z in (.085,.466):
            spun(g,x,-.697,[(z,.021),(z+.009,.022),(z+.015,.017)],10,['brassware']*2)
    g.stick((left-.012,-.313,.657),(right+.012,-.313,.657),.030,'carving',n=12)


def pennons(g):
    posts=(-.485,.040,.584)
    for x in posts:
        g.stick((x,-.225,.769),(x,-.225,.938),.012,'woodgrain',.009,8)
        g.pillar(x,-.225,.938,.010,.003,.015,'brassware',8)
    for a,b in zip(posts,posts[1:]):
        def coord(t):
            return (a+(b-a)*t,-.225+.009*sin(pi*t),.925-.05*sin(pi*t))
        tube(g,[coord(t/14) for t in range(15)],.0038,'hemp',5)
        for i,mid in enumerate((.22,.51,.80)):
            x,y,z=coord(mid)
            tone=('burgundy','indigo','team')[i]
            g.front([(x-.029,z),(x+.03,z-.002),(x+.014,z-.057),(x-.008,z-.075)],
                    y-.002,.005,tone)
            g.front([(x-.008,z-.024),(x,z-.014),(x+.008,z-.024),(x,z-.034)],
                    y-.004,.002,'weft')


def jar(g,x,y,z,r,h,ink):
    shape=[(0,.51),(.045,.63),(.21,.91),(.48,1),(.70,.93),(.84,.63),
           (.90,.53),(.935,.62),(.987,.64),(1,.55),(.963,.46),(.88,.43)]
    colors=[ink]*(len(shape)-1)
    colors[3]='turquoise' if ink=='ivoryware' else 'rosebrick'
    colors[8]='ochre_glaze' if ink=='ivoryware' else 'redware'
    spun(g,x,y,[(z+t*h,k*r) for t,k in shape],16,colors)
    g.pillar(x,y,z+.88*h,.429*r,.429*r,.001,'well_dark',16)


def cart(g):
    cart=Joinery()
    for i in range(6):
        clipped(cart,0,-.092+i*.036,.135,.29,.034,.018,'woodgrain',.005)
    for y in (-.103,.103):
        for j in range(2):
            clipped(cart,0,y,.148+j*.031,.30,.015,.027,'carving' if j else 'woodgrain',.004)
        for x in (-.118,.118):
            cart.stick((x,y,.117),(x,y,.251),.013,'cedar')
    for y in (-.128,.128):
        r=.098
        circular_section(cart,(0,y,.104),r,r-.015,.013,28,'ironwork','front')
        circular_section(cart,(0,y,.104),r-.009,r-.025,.015,28,'carving','front')
        for j in range(6):
            a=j*pi/6
            cart.stick((r*.84*cos(a),y,.104+r*.84*sin(a)),(-r*.84*cos(a),y,.104-r*.84*sin(a)),
                       .009,'woodgrain',n=6)
        cart.stick((0,y-.017,.104),(0,y+.017,.104),.043,'woodgrain',n=14)
        cart.stick((-.33,y*.61,.037),(.12,y*.61,.141),.019,'cedar',.028,6)
    for j,(x,y,z,ink) in enumerate(((-.08,-.036,.196,'linen_bale'),(.057,-.033,.200,'rubric'),
                                    (.005,.041,.194,'linen_bale'),(-.04,0,.264,'indigo'))):
        cart.bevel_box(x,y,z,.132,.080,.070,ink,.018)
        for k in (-1,1):
            cart.bevel_box(x+k*.033,y,z-.001,.007,.084,.073,'hemp',.002)
    place(g,cart,.584,-.532,.057,yaw=-.18)


def mile_marker(g):
    x,y=.814,-.736
    clipped(g,x,y,.059,.18,.139,.024,'pave',.010)
    clipped(g,x,y,.083,.153,.096,.019,'shell',.006)
    p=[(x-.064,.101),(x+.064,.101)]
    p.extend((x+.064*cos(j*pi/16),.302+.071*sin(j*pi/16)) for j in range(17))
    g.front(p,y-.039,.078,'honey')
    # Stepped road glyph and a cast sun in a recessed cartouche.
    panel=[(x-.046,.116),(x+.046,.116)]
    panel.extend((x+.046*cos(j*pi/12),.297+.048*sin(j*pi/12)) for j in range(13))
    g.front(panel,y-.041,.003,'shadowstone')
    def stroke(points):
        tube(g,[(x+u,y-.044,z) for u,z in points],.0037,'ochre_glaze',5)
    stroke([(-.029,.135),(.008,.15),(-.016,.17),(.031,.193)])
    stroke([(-.031,.218),(-.019,.237),(-.008,.229),(.009,.240),(.018,.232),(.032,.254)])
    hoop(g,(x,y-.045,.294),(1,0,0),(0,0,1),.014,.0028,'brassware',14)
    for j in range(8):
        a=j*tau/8
        stroke([(.018*cos(a),.294+.018*sin(a)),(.026*cos(a),.294+.026*sin(a))])


def forecourt(g):
    x,y=-.48,-.663
    clipped(g,x,y,.059,.421,.143,.029,'umber',.008)
    for side in (-1,1):
        clipped(g,x,y+side*.059,.086,.418,.028,.106,'shell',.008)
        clipped(g,x+side*.197,y,.086,.039,.143,.126,'honey',.007)
    g.box(x,y,.141,.350,.085,.007,'water')
    for i in range(7):
        xx=x+(i-3)*.051
        hoop(g,(xx,y-.074,.142),(1,0,0),(0,0,1),.016,.003,'umber',12)
    cart(g)
    mile_marker(g)
    for j,(xx,yy,r,h) in enumerate(((-.777,-.529,.052,.122),(-.23,-.512,.049,.114),
            (-.138,-.555,.042,.090),(.379,-.430,.038,.106),(.44,-.407,.05,.123))):
        jar(g,xx,yy,.061,r,h,'redware' if j%3 else 'ivoryware')
    for xx,yy,ink in ((.633,.502,'ivoryware'),(.708,.621,'redware'),(.588,.628,'redware')):
        jar(g,xx,yy,.700,.041,.099,ink)
    for x in (-.036,.354):
        g.stick((x,-.305,.51),(x,-.365,.526),.010,'ironwork',n=6)
        spun(g,x,-.363,[(.382,.004),(.394,.019),(.403,.023),(.447,.023),(.453,.027),
                        (.475,.010),(.508,.004)],8,
             ['brassware','ironwork','lamp','brassware','brassware','ironwork'])
        for k in range(4):
            a=k*pi/2+pi/4
            xx,yy=x+.022*cos(a),-.363+.022*sin(a)
            g.stick((xx,yy,.400),(xx,yy,.452),.004,'ironwork',n=4)
