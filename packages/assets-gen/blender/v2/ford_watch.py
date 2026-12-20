"""The Shield Guild. A long armoury, a drill yard and a rope-lift lookout.
The entire yard belongs to one 3x3 military lot. Front is Blender -Y.
"""
from math import cos, sin, tau
from ford_dwellings import tiles
from ford_granary_goods import lathe
from ford_river_kit import rope
from ford_spur_wood import banner


def shield(k, x, y, h, width, colour):
    # Kite shields, pointed and creased down the spine. The toe projects
    # towards the street so the colours can be read from above.
    outline = [(0.,.45),(-.502,.374),(-.409,-.226),(0.,-.794),
               (.409,-.226),(.502,.374)]
    def point(uv, scale, offset):
        u,v = uv
        return (x+width*u*scale, y+width*(.26*v*scale+.22*abs(u)*scale+offset),
                h+width*v*scale)
    centre = point((0.,0.),1.,-.042)
    for i,b in enumerate(outline):
        a = outline[i-1]
        k.panel([point(a,1.,0.),point(b,1.,0.),point(b,.836,0.),point(a,.836,0.)],'gold')
        k.panel([centre,point(a,.836,0.),point(b,.836,0.)],colour)
        k.panel([point(a,1.,.111),point(b,1.,.111),point(b,1.,0.),point(a,1.,0.)],'tar')
    k.panel([point(a,1.,.111) for a in outline[::-1]],'oak')
    k.beam(point((0.,-.59),1.,-.031),point((0.,.352),1.,-.031),.025,.024,'gold')
    k.box(centre,(.267*width,.065,.267*width),'honey')


def hall(k):
    # Deep raised roof and heavy transverse tie beams, not living quarters.
    def slope(t,f):
        a = abs(f)
        return (1.416*t,.633+.752*f,
                2.011-.996*a+.271*a*a+.13*t*t*(1.-.31*a))
    for a,b in [(-1.,-.72),(-.72,-.25),(-.25,.25),(.25,.72),(.72,1.)]:
        for side in (-1,1):
            for u,v in [(0.,.382),(.382,.772),(.772,1.)]:
                tiles(k,[slope(a,side*u),slope(b,side*u),slope(b,side*v),slope(a,side*v)],
                      'slate',.063)
            k.beam(slope(a,side),slope(b,side),.093,.114,'tar')
        k.beam(slope(a,0.),slope(b,0.),.109,.088,'cut')
    # Under the tower the hall stops at the outer tie, leaving a covered
    # pitch between the door and the shields.
    k.box((0,.811,.182),(2.639,1.049,.323),'quarry')
    k.box((0,.827,.806),(2.498,.893,1.018),'oak')
    for x in (-1.224,-.458,.458,1.224):
        k.box((x,.108,.684),(.133,.169,1.309),'tar')
        k.box((x,.116,.202),(.23,.244,.329),'sill')
        k.box((x,.116,.391),(.257,.271,.063),'fossil')
        k.box((x,.632,1.224),(.131,1.453,.134),'cut')
        k.beam((x,.101,.783),(x,.491,1.292),.099,.082,'oak')
        k.box((x,1.272,.812),(.157,.126,.992),'tar')
    for x in (-.84,0.,.84):
        for j in range(5):
            k.box((x+(j-2)*.139,1.289,.785),(.132,.055,.864),'oak' if j%2 else 'tar')
        k.beam((x-.305,1.331,.398),(x+.305,1.331,1.172),.063,.063,'cut')
        for s in (-1,1):
            k.box((x+s*.118,1.36,.976),(.073,.052,.303),'shade')
    for s in (-1,1):
        for h in (.341,1.236):
            k.box((s*1.257,.763,h),(.104,1.146,.09),'cut')
        for j in range(6):
            k.box((s*1.27,.327+j*.155,.794),(.082,.149,.848),'tar' if j%2 else 'oak')
        k.beam((s*1.313,.348,.397),(s*1.313,1.174,1.212),.071,.073,'cut')
        k.beam((s*1.316,.348,1.212),(s*1.316,1.174,.397),.066,.072,'cut')
        for t in (-1,1):
            # A high vent between two swept bargeboards.
            hull = [slope(s,t*u) for u in (0.,.382,.772,1.)]
            sole = (s*1.416,.633,1.272)
            k.panel((hull+[sole])[::-s*t],'oxblood')
            for a,b in zip(hull,hull[1:]):
                k.beam(a,b,.072,.074,'cut')
            k.beam(sole,hull[1],.079,.081,'tar')
        k.box((s*1.423,.633,1.613),(.044,.215,.319),'shade')
        k.box((s*1.452,.633,1.562),(.025,.227,.047),'cut')
        k.beam((s*1.25,.633,1.983),(s*1.451,.633,2.308),.067,.067,'gold')
        for j in range(5):
            x=s*(.049+.083*j)
            k.box((x,.342,.705),(.079,.069,.758),'tar' if j%2 else 'oak')
        for h in (.491,.944):
            k.box((s*.218,.297,h),(.367,.05,.043),'shade')
        k.box((s*.085,.281,.733),(.048,.069,.074),'gold')
    k.box((0,.164,.226),(.929,.348,.164),'sill')
    k.box((0,-.107,.125),(1.013,.22,.106),'quarry')
    k.box((0,-.035,1.163),(2.659,.171,.254),'tar')
    # The eastern bay is deliberately bare, behind the lookout's braces.
    for i,dye in enumerate(('linen','oxblood','linen','team','oxblood')):
        x=(i-3)*.381
        k.box((x,-.155,1.248),(.106,.132,.057),'cut')
        shield(k,x,-.217,1.184,.397 if i==3 else .332,dye)


def signal(k):
    x,y=.963,-.586
    for s in (-1,1):
        for t in (-1,1):
            u,v=x+s*.297,y+t*.296
            k.box((u,v,.269),(.239,.219,.458),'quarry')
            k.box((u,v,.508),(.264,.241,.08),'fossil')
            k.beam((u,v,.5),(x+s*.264,y+t*.264,1.932),.112,.114,'tar')
            k.beam((u,v,.58),(x-.255*s,v,1.226),.066,.069,'cut')
            k.beam((u,v,1.649),(x+s*.056,v,1.935),.073,.075,'cut')
        k.box((x,y+s*.321,1.461),(.738,.071,.224),'oxblood')
        k.box((x+s*.32,y,1.461),(.081,.665,.219),'oak')
        for h in (1.572,1.909):
            k.box((x,y+s*.314,h),(.767,.108,.08),'cut')
            k.box((x+s*.314,y,h),(.097,.755,.081),'cut')
    k.box((x,y,1.296),(.866,.878,.153),'tar')
    # Four concave cheeks meet at one point. A small brass shoe and
    # finial, not a bell or a second great tower on the skyline.
    def hood(i,r):
        a=tau*(i+.5)/4
        return x+.669*r*cos(a),y+.669*r*sin(a),2.842-1.446*r+.571*r*r
    for i in range(4):
        for a,b in [(.054,.461),(.461,.767),(.767,1.)]:
            tiles(k,[hood(i,a),hood(i,b),hood(i+1,b),hood(i+1,a)],'moss_tile')
            k.beam(hood(i,a),hood(i,b),.042,.053,'cut')
        k.beam(hood(i,1.),hood(i+1,1.),.065,.082,'tar')
        u,v,z=hood(i,.572)
        k.beam((u,v,1.904),(u,v,z-.046),.103,.105,'tar')
    lathe(k,x,y,2.689,[(0,.084,None),(.146,.045,'gold'),(.286,.009,'honey')],7)
    banner(k,x+.104,y-.421,1.952,.343,.641)
    # A guarded side winch. The stone weight hangs in a timber sling
    # outside the rope drum, inside the footprint and clear of the door.
    k.beam((x-.273,y+.157,1.158),(x-.273,y-.699,1.189),.092,.087,'oak')
    k.beam((x-.277,y-.289,.891),(x-.277,y-.622,1.172),.07,.076,'cut')
    a,b=x-.273,y-.642
    k.beam((a-.116,b,1.176),(a+.116,b,1.176),.137,.14,'tar',True)
    rope(k,(a,b-.075,1.175),(a,b-.075,.662),0.,'reed',1,.039)
    rope(k,(a,b+.069,1.17),(a,y-.229,.703),.055,'reed',3,.033)
    k.box((a,b-.064,.538),(.223,.195,.257),'sill')
    for s in (-1,1):
        k.box((a+s*.082,b-.065,.524),(.043,.217,.311),'tar')
        k.beam((a,b-.074,.76),(a+s*.082,b-.066,.663),.027,.028,'reed')
    k.box((a,b-.064,.395),(.238,.218,.042),'cut')


def yard(k):
    # Stone wings return at the road, with a broad clear mouth between.
    for s in (-1,1):
        k.box((s*1.372,-.492,.179),(.174,1.806,.257),'sill')
        for i in range(5):
            y=.288-.388*i
            k.box((s*1.372,y,.312),(.19,.375,.106),'quarry')
            if i%2==0:
                k.box((s*1.372,y,.434),(.181,.199,.156),'fossil')
        for i in range(3):
            x=s*(.596+i*.326)
            if s==1 and i<2:
                continue
            k.box((x,-1.36,.157),(.324,.183,.248),'sill')
            k.box((x,-1.36,.302),(.324,.198,.064),'quarry')
    # Blunted practice lances rake in the same direction as the rear rack.
    for z in (.26,.673):
        k.box((-1.057,-.368,z),(.615,.092,.073),'oak')
    for x in (-1.314,-.808):
        k.box((x,-.362,.389),(.071,.086,.697),'cut')
    for i in range(4):
        x=-1.26+i*.132
        u=x+.074*(i-1)
        z=1.339+.109*sin(i*2.338)
        k.beam((x,-.562,.058),(u,-.328,z),.041,.041,'cut')
        lathe(k,u,-.328,z-.035,[(0,.033,None),(.056,.051,'gold'),(.214,.005,'slate')],5)
    # The quintain: a padded straw body and red striking roundel on a
    # rotating crossbar. The low crossed feet pin it to the training yard.
    x,y=-.834,-.958
    for s in (-1,1):
        k.beam((x-.206,y-.157*s,.083),(x+.206,y+.157*s,.083),.084,.096,'tar')
    k.box((x,y,.496),(.101,.096,.864),'cut')
    lathe(k,x,y,.396,[(0,.09,None),(.077,.147,'reed'),(.128,.148,'tar'),
                      (.303,.168,'straw'),(.364,.154,'oak'),(.388,.11,'reed')],8)
    lathe(k,x,y,.828,[(0,.073,None),(.092,.127,'reed'),(.16,.106,'straw'),(.187,.051,'reed')],7)
    k.beam((x-.384,y,.695),(x+.377,y,.695),.086,.084,'oak')
    for r,v,mat in [(.139,-.049,'oxblood'),(.099,-.082,'linen'),(.047,-.09,'madder')]:
        k.extrude([(x+.255+r*cos(tau*i/10),y+v,.694+r*sin(tau*i/10)) for i in range(10)],
                  (0.,-.018,0.),mat)


def build(k):
    outline=[(-1.48,-1.261),(-1.288,-1.48),(1.286,-1.48),(1.48,-1.284),
             (1.48,1.315),(1.259,1.48),(-1.304,1.48),(-1.48,1.283)]
    k.extrude([(x,y,0.) for x,y in outline],(0,0,.066),'sill')
    hall(k)
    signal(k)
    yard(k)
