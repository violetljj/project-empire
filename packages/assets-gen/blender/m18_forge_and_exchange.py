"""Imperial armourers' hall and cloth exchange. Front of both shops faces -Y."""

from math import cos, pi, sin, tau
from building_craft import Joinery, barrel, doorway
from common_utils import make_pbr_material
from gen_m15_core_buildings import HOUSE_PAINT, house_roof
from gen_royal import bell
from m9c_fort_helpers import relief
from royal_masonry import clipped, crest_banner, lancet, place, spun


PAINT = HOUSE_PAINT | {
    'exchangeSlate': ('354656', 'shingle'), 'clockEnamel': ('26393f', 'cast_iron'),
    'clockGold': ('e2b35c', 'gilt_bronze'), 'forgeBrick': ('754b3b', 'masonry'),
    'forgeSoot': ('51423b', 'masonry'), 'forgeRose': ('95634e', 'masonry'),
    'forgeIron': ('454547', 'cast_iron'), 'forgeSteel': ('a7adb0', 'steel'),
    'forgeRed': ('cb5026', 'masonry'), 'forgeFire': ('ee812e', 'amber'),
    'hearthRim': ('92351c', 'masonry'), 'clockIvory': ('ffdf97', 'plaster'),
    'canopyWine': ('a24646', 'silk'), 'canopyHoney': ('e9bd71', 'silk'),
    'canopySea': ('407a79', 'cloth'), 'canopyFlax': ('e7d4a9', 'cloth'),
    'waresCopper': ('c07b44', 'gilt_bronze'), 'waresGreen': ('63915a', 'cloth'),
}


def plaza(g):
    clipped(g, 0, 0, 0, 2.82, 2.78, .064, 'mortar', .098)
    # Pavement stones stand proud of their mortar only on the exposed walkways.
    for row in range(12):
        y = -1.25 + row * .225
        cuts = [0] + [(i+.5*(row % 2))/13 for i in range(14)
                      if 0 < i+.5*(row % 2) < 13] + [1]
        for col, (a,b) in enumerate(zip(cuts,cuts[1:])):
            x = ((a+b)/2-.5)*2.72
            if abs(x) < 1.16 and -.57 < y < .96:
                continue
            clipped(g,x,y,.060,(b-a)*2.72-.008,.216,.026,
                    ('ashlar','stone','shell','stone','mossstone')[(col*3+row*5)%5],.011)


def hall_roof(g, x, y, eave, length, span, rise, rows, cols, transverse=False):
    part = Joinery()
    house_roof(part,0,0,eave,span,length,rise,True,rows,cols)
    for side in (-1,1):
        end = Joinery()
        end.front([(-span*.47,eave-.05),(span*.47,eave-.05),(0,eave+rise-.022)],
                  -.026,.052,'ashlar')
        for s in (-1,1):
            end.stick((s*span*.48,-.045,eave),(0,-.045,eave+rise),.043,'wood')
        place(part,end,side*(length/2-.037),0,yaw=side*pi/2)
    place(g,part,x,y,yaw=pi/2 if transverse else 0)


def masonry(g,x,y,z,w,d,h,rows):
    g.box(x,y,z,w,d,h,'mortar')
    for s in (-1,1):
        relief(g,x,y+s*d/2,z,w,h,rows,max(2,round(w/.17)),0 if s<0 else pi,seed=4,bonded=True)
        relief(g,x+s*w/2,y,z,d,h,rows,max(2,round(d/.17)),s*pi/2,seed=3,bonded=True)


def street_arch(g,x,y,z,width,depth,spring,r,rise,top,tints):
    wall,cap,shadow=tints
    pier=width*.5-r
    band=min(.05,pier*.74)
    for s in (-1,1):
        px=x+s*(r+pier*.5)
        g.box(px,y+depth*.5,z,pier,depth,top-z,wall)
        clipped(g,px,y+depth*.5,z,pier+.018,depth+.03,.043,shadow,.006)
        clipped(g,px,y+depth*.5,spring-.035,pier+.023,depth+.035,.039,cap,.005)
    for i in range(10):
        a,b=pi*i/10,pi*(i+1)/10
        u,v=x+r*cos(a),x+r*cos(b)
        za,zb=spring+rise*sin(a),spring+rise*sin(b)
        g.front([(u,za),(v,zb),(v,top),(u,top)],y,depth,wall)
        wedge=[(x+(r+dr)*cos(t),spring+(rise+dr)*sin(t))
               for t,dr in ((a+.004,0),(b-.004,0),(b-.004,band),(a+.004,band))]
        g.front(wedge,y-.014,depth+.028,cap if i%3 else shadow)


def spicery(g,x,y,z,r,color):
    spun(g,x,y,[(z,.74*r),(z+.045,r),(z+.061,r),(z+.067,.87*r),(z+.061+r*.70,.24*r)],
         8,['oak','sap',color,color])


def window(g,x,y,z,w,h,yaw=0):
    pane = Joinery()
    lancet(pane,0,0,z,w,h,glow=False)
    for n in (-1,1):
        pane.box(n*w*.22,-.024,z+h*.12,.011,.012,h*.54,'wrought')
    for t in (.31,.53):
        pane.box(0,-.027,z+t*h,w*.69,.014,.014,'wrought')
    place(g,pane,x,y,yaw=yaw)


def dormer(g,x,y,z,r):
    g.box(x,y,z,r*1.65,r*1.28,r*1.12,'wood')
    window(g,x,y-r*.66,z+r*.12,r*1.04,r*.86)
    hall_roof(g,x,y,z+r*1.10,r*1.65,r*2.04,r*.89,2,4,True)


def stack(g,x,y,start,height,r):
    """Separate brick headers wind around a tapered flue with pinned hoop irons."""
    rows = 14
    def radius(t):
        return r*(1-.21*t)
    g.pillar(x,y,start,r*.98,r*.77,height,'forgeSoot',20)
    for row in range(rows):
        a,b = row/rows,(row+1)/rows
        for c in range(12):
            angles = [(c+.5*(row%2)+cfrac)*tau/12 for cfrac in (.012,.50,.988)]
            strip = [(x+radius(t)*cos(v),y+radius(t)*sin(v),start+t*height) for t in
                     (a+.003,b-.003) for v in angles]
            g.solid(strip,[(0,1,4,3),(1,2,5,4)],
                    ('forgeBrick','forgeSoot','forgeBrick','forgeRose','forgeSoot')[(row+3*c)%5])
    for level in (.12,.38,.72,.97):
        z = start+height*level
        spun(g,x,y,[(z-.013,radius(level)),(z,radius(level)+.015),
                    (z+.025,radius(level)+.015),(z+.035,radius(level))],16,['forgeIron']*3)
        for i in range(8):
            a = i*tau/8
            g.stick((x+radius(level)*cos(a),y+radius(level)*sin(a),z+.013),
                    (x+(radius(level)+.02)*cos(a),y+(radius(level)+.02)*sin(a),z+.013),
                    .017,'forgeSteel',n=6)
    top=start+height
    g.pillar(x,y,top-.004,r*.90,r*.85,.051,'forgeSoot',16)
    g.pillar(x,y,top+.047,r*.66,r*.66,.005,'dark',16)


def cuirass(g,x,y,z):
    g.stick((x,y,z-.09),(x,y,z+.21),.028,'oak')
    g.box(x,y,z+.16,.19,.037,.027,'wood')
    loops = []
    for stage,rad,depth in [(0,.063,.030),(.040,.072,.046),(.110,.089,.058),(.159,.071,.043)]:
        loops.append([(x+rad*cos(i*tau/12),y+depth*sin(i*tau/12),z+stage) for i in range(12)])
    g.rings(loops,'forgeSteel')
    for s in (-1,1):
        g.stick((x+s*.057,y,z+.151),(x+s*.098,y,z+.107),.076,'forgeIron',.079,8,.63)
    g.stick((x,y-.045,z+.016),(x,y-.061,z+.118),.010,'metal',.007)


def anvil(g,x,y):
    base=.083
    spun(g,x,y,[(base,.085),(base+.022,.10),(base+.158,.077),(base+.18,.078)],10,['wood','oak','sap'])
    clipped(g,x,y,base+.18,.184,.107,.027,'forgeIron',.018)
    g.box(x,y,base+.204,.089,.060,.048,'forgeIron')
    g.bevel_box(x,y,base+.246,.185,.082,.060,'forgeSteel',.011)
    g.stick((x+.081,y,base+.274),(x+.165,y,base+.289),.068,'forgeSteel',.010,8,.69)


def smith(g):
    plaza(g)
    make_pbr_material('MAT_AMBER_WINDOW',(.80,.18,.023,1),roughness=.81,
                      emission_color=(1,.17,.012,1),emission_strength=.72)
    masonry(g,0,.22,.081,2.46,1.85,.98,7)
    hall_roof(g,0,.22,1.05,2.60,2,.57,9,20)
    # The high cross gable houses the master armourer's office and its tracery.
    masonry(g,-.87,-.60,.082,.69,.78,1.13,8)
    hall_roof(g,-.87,-.60,1.20,.89,.84,.42,5,8,True)
    doorway(g,-.87,-1.016,.085,.34,.59)
    window(g,-.87,-1.032,.82,.34,.51)
    for s in (-1,1):
        clipped(g,-.87+s*.29,-.99,.08,.13,.18,.22,'ashlar',.018)
        g.box(-.87+s*.29,-.99,.295,.096,.151,.53,'lightstone')
    # A recessed furnace at the right of the lean-to, open to the paved yard.
    x=.89
    street_arch(g,x,-1.006,.081,.71,.32,.44,.251,.239,.93,('mortar','shell','stone'))
    for s in (-1,1):
        masonry(g,x+s*.317,-.712,.082,.074,.60,.78,5)
    g.box(x,-.724,.083,.53,.038,.617,'forgeSoot')
    g.box(x,-.820,.14,.49,.27,.071,'forgeRed')
    # Refractory brick around an incandescent lower bed, with isolated darker coals.
    for row in range(4):
        for j in range(7):
            u=j-3
            if row==3 and abs(u)>1:
                continue
            hot=abs(u)+row*.92
            color='forgeFire' if hot<2.1 else 'forgeRed' if hot<4.1 else 'hearthRim'
            g.bevel_box(x+u*.061,-.863,.195+row*.053,.059,.042,.052,color,.005)
    for i in range(12):
        u=(i%6-2.5)*.065
        g.pillar(x+u,-.942+(i//6)*.062,.184,.044,.023,.049+.022*sin(i*2.1),
                 'forgeSoot' if i%3==0 else 'forgeRed',7)
    for xx in (-.25,.25):
        g.box(x+xx,-1.011,.089,.041,.055,.156,'forgeIron')
    g.box(x,-1.008,.083,.51,.066,.067,'forgeIron')
    hall_roof(g,x,-.63,.923,.82,.93,.28,4,7)
    stack(g,1.010,-.09,1.15,1.12,.167)
    stack(g,-.30,.22,1.38,.74,.14)
    # Dark slatted back wall and a shallow open display canopy.
    for i in range(13):
        g.box(-.46+i*.076,-.716,.085,.073,.033,.764,'wood' if i%3 else 'oak')
    for x in (-.46,.016,.49):
        clipped(g,x,-1.1,.08,.132,.14,.08,'ashlar',.012)
        g.box(x,-1.10,.16,.071,.073,.60,'oak')
        for side in (-1,1):
            g.stick((x,-1.08,.55),(x+side*.126,-1.08,.76),.04,'wood')
    g.box(.01,-1.1,.751,1.13,.071,.079,'wood')
    g.front([(-.58,.782),(.58,.782),(.58,.824),(-.58,.824)],-1.15,.042,'wood')
    for i in range(13):
        px=-.552+i*.092
        g.stick((px,-1.144,.81),(px,-.666,1.056),.098,'exchangeSlate',n=4,squash=.26)
    for i in range(5):
        cuirass(g,-.370+i*.188,-.756,.413)
    for x in (-.31,.051,.392):
        anvil(g,x,-1.070)
    for x in (-.21,.21):
        dormer(g,x,-.35,1.258,.117)
    crest_banner(g,-.495,-.819,1.52,.182,.34)
    for x in (-1.248,1.248):
        for y in (-.38,.10,.64):
            window(g,x,y,.325,.205,.361,pi/2 if x>0 else -pi/2)
    for x in (-.79,0,.76):
        window(g,x,1.168,.285,.25,.425,pi)
    barrel(g,1.211,-1.084,.083,.073,.154)


def clock_face(g):
    from landmark6_carving import hoop
    r=.190
    # All layers sit forward of the stonework, with a matte bone inlay on brass hands.
    g.stick((0,-.251,.222),(0,-.215,.222),2*r,'clockEnamel',n=32)
    hoop(g,(0,-.256,.222),(1,0,0),(0,0,1),r,.009,'clockIvory',28)
    for j in range(12):
        a=j*tau/12
        inner=.70 if j%3==0 else .79
        g.stick((r*inner*cos(a),-.263,.222+r*inner*sin(a)),
                (r*.92*cos(a),-.263,.222+r*.92*sin(a)),
                .014 if j%3==0 else .009,'clockIvory',n=4)
    for a,length,wide in ((pi*.82,r*.69,.013),(pi*.29,r*.81,.010)):
        ca,sa=cos(a),sin(a)
        outline=[(u*ca-v*sa,.222+u*sa+v*ca) for u,v in
                 ((-.022,0),(.026,-wide),(length*.66,-wide*.85),(length,0),
                  (length*.66,wide*.85),(.026,wide))]
        g.front(outline,-.28,.018,'clockIvory')
    g.stick((0,-.283,.222),(0,-.272,.222),.032,'clockGold',n=12)


def market_clock(g,x,y,z):
    g.box(x,y,z,.437,.437,.43,'ashlar')
    for s in (-1,1):
        for t in (-1,1):
            g.box(x+.213*s,y+.213*t,z,.031,.031,.44,'clockGold')
    for yaw in (0,pi/2,pi,3*pi/2):
        dial=Joinery()
        clock_face(dial)
        place(g,dial,x,y,z,yaw=yaw)
    for zz in (z-.033,z+.422):
        clipped(g,x,y,zz,.487,.487,.045,'clockGold',.015)
    spring=z+.467
    bell(g,x,y,spring+.055,.128)
    for s in (-1,1):
        for t in (-1,1):
            xx,yy=x+.171*s,y+.171*t
            spun(g,xx,yy,[(spring,.032),(spring+.028,.033),(spring+.048,.024),
                          (spring+.251,.024),(spring+.266,.036),(spring+.283,.035)],
                 8,['clockGold']*5)
    zcap=spring+.28
    spun(g,x,y,[(zcap,.283),(zcap+.037,.286),(zcap+.066,.232),
                (zcap+.144,.191),(zcap+.212,.104),(zcap+.277,.030)],
         8,['clockGold','clockGold','exchangeSlate','exchangeSlate','exchangeSlate'],pi/8)
    for i in range(8):
        a=pi/8+i*tau/8
        pts=[(x+r*cos(a),y+r*sin(a),zcap+dz) for dz,r in
             ((.047,.252),(.141,.195),(.211,.106),(.277,.029))]
        for p,q in zip(pts,pts[1:]):
            g.stick(p,q,.015,'clockGold',n=5)
    g.pillar(x,y,zcap+.272,.031,.014,.151,'clockGold',10)
    g.front([(x,zcap+.385),(x+.11,zcap+.408),(x,zcap+.432)],y,.008,'clockGold')


def awning(g,x,y,colors):
    """Heavy scalloped cloth follows a bowed timber rail, with a hanging valance."""
    w,d=.58,.585
    for s in (-1,1):
        g.stick((x+s*w*.48,y-d,.088),(x+s*w*.48,y-d,.579),.027,'oak',n=5)
        g.stick((x+s*w*.48,y-d,.559),(x+s*w*.48,y,.80),.028,'wood')
    for j in range(7):
        a=x+(j/7-.5)*w
        b=x+((j+1)/7-.5)*w
        color=colors[j%2]
        points=[]
        for i in range(6):
            t=i/5
            z=.826-.246*t-.064*sin(pi*t)
            points.extend(((a,y-d*t,z),(b,y-d*t,z+.002)))
        for i in range(5):
            k=i*2
            g.solid(points[k:k+4],[(0,2,3,1)],color)
        g.front([(a,.584),(b,.584),(b,.536),((a+b)*.5,.506),(a,.535)],y-d-.004,.009,color)
        g.stick((a,y-d-.014,.536),((a+b)*.5,y-d-.014,.510),.009,'clockGold',n=4)
        g.stick(((a+b)*.5,y-d-.014,.510),(b,y-d-.014,.536),.009,'clockGold',n=4)
    g.box(x,y-.30,.085,w*.89,.39,.192,'wood')
    clipped(g,x,y-.30,.271,w*.95,.42,.027,'oak',.014)
    for j in range(4):
        for i in range(2):
            spicery(g,x+(j-1.5)*.118,y-.216-i*.173,.296,.062,
                    ('waresGreen','canopyWine','canopyHoney','waresCopper')[(i+j)%4])


def stepped_end(g,x,y,eave,span,rise,yaw):
    pediment=Joinery()
    for i in range(-4,5):
        h=rise*(1-abs(i)/5)+.059
        px=i*span/9
        pediment.box(px,0,eave-.05,span/9,.066,h,'ashlar')
        clipped(pediment,px,0,eave+h-.060,span/9+.018,.105,.036,'shell',.005)
    window(pediment,0,-.045,eave+.022,.180,.27)
    place(g,pediment,x,y,yaw=yaw)


def market(g):
    plaza(g)
    yfront=-.572
    for yy in (yfront,.894):
        for i in range(5):
            x=(i-2)*.476
            street_arch(g,x,yy,.082,.476,.138,.412,.197,.214,.742,
                        ('ashlar','creamstone','shell'))
            if yy==yfront:
                # A suspended brass lantern sits behind each vault's keystone.
                g.stick((x,yy+.157,.72),(x,yy+.157,.582),.012,'forgeIron')
                spun(g,x,yy+.157,[(.474,.020),(.496,.043),(.559,.038),(.58,.014)],6,
                     ['clockGold','glass','clockGold'])
    for side in (-1,1):
        masonry(g,side*1.155,.227,.082,.094,1.50,.65,4)
    # Rear counter and stock. The central nave between street and counter remains open.
    for xx in (-.87,-.37,.22,.78):
        g.box(xx,.535,.085,.42,.225,.175,'wood')
        g.box(xx,.535,.252,.447,.258,.037,'oak')
        for t in range(3):
            spicery(g,xx+(t-1)*.113,.526,.29,.049,'waresCopper' if t==1 else 'canopyHoney')
    masonry(g,0,.225,.736,2.43,1.61,.506,5)
    for zz,dep in ((.715,.043),(.755,.039),(1.233,.049)):
        clipped(g,0,.225,zz,2.51,1.685,dep,'shell',.019)
    for yy,yaw in ((-.599,0),(1.047,pi)):
        for i in range(5):
            x=(i-2)*.47
            window(g,x,yy,.805,.328,.370,yaw)
            xx=x-.224
            g.box(xx,yy,.775,.045,.070,.413,'creamstone')
            clipped(g,xx,yy,1.142,.061,.095,.058,'shell',.009)
    for s in (-1,1):
        for off in (-.4,.10,.61):
            window(g,s*1.235,.227+off,.846,.25,.31,s*pi/2)
    hall_roof(g,0,.226,1.259,2.53,1.76,.684,10,21)
    for s in (-1,1):
        stepped_end(g,s*1.246,.226,1.255,1.73,.689,s*pi/2)
    for x in (-.86,-.42,.42,.86):
        dormer(g,x,-.310,1.455,.125 if abs(x)>.70 else .115)
    # A stone turret rises from both roof pitches, so its foot cannot float.
    g.box(0,.224,1.66,.430,.43,.352,'ashlar')
    market_clock(g,0,.224,2.004)
    awning(g,-.942,-.603,('canopyWine','canopyHoney'))
    awning(g,.942,-.603,('canopySea','canopyFlax'))
    for x,y in ((-1.26,-1.02),(1.24,-1.08),(1.25,-.88),(-1.22,.99)):
        barrel(g,x,y,.081,.069,.160)
    banner=Joinery()
    crest_banner(banner,0,-.235,1.216,.17,.32)
    banner.stick((0,0,1.252),(0,-.267,1.252),.020,'forgeIron')
    place(g,banner,1.199,.166,yaw=pi/2)
