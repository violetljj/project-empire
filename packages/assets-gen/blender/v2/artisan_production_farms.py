"""Hand-farmed three-tile plots. Keep fallow strips and headlands as readable
as the crop rows: villagers should appear to have room to work here.
"""
from math import cos, pi, sin, tau
from random import Random

from artisan_production_yards import Yard, block, guild_cloth, spar
from mesh import material, mesh, plain, profile_z, tube


class Plot(Yard):
    def __init__(self, style):
        super().__init__(style, False)
        self.rng = Random(91)
        self.seedlings = {}
        self.water = plain("Shallow rill", (.071, .188, .166), .29)
        self.soil = material("terrain_forest_floor")
        self.path = material("terrain_dry_track")
        self.straw = material("thatch_straw")
        self.leaf = plain("Shady green flag leaves", (.116, .193, .039))
        self.tip = plain("Young shoots", (.293, .356, .086))
        self.shaft = plain("Golden straw", (.51, .297, .069))
        self.awn = plain("Ripening ears", (.83, .549, .159))

    def blade(self, base, fold, tip, width, paint, thickness=.48):
        # Shared topology for waxy leaves, stems and plump grains: folds
        # catch light on both sides and remain solid under backface culling.
        v, f = self.seedlings.setdefault(paint, ([], []))
        i = len(v)
        theta = self.rng.uniform(0, tau) if base[:2] == tip[:2] else None
        if theta is None:
            dx, dy = tip[0]-base[0], tip[1]-base[1]
            m = (dx*dx+dy*dy)**.5
            u, w = dx*width/m, dy*width/m
        else:
            u, w = width*cos(theta), width*sin(theta)
        x,y,z = fold
        v.extend((base, (x-w,y+u,z), (x+w,y-u,z),
                  (x-u*thickness,y-w*thickness,z+width*thickness), tip))
        for j,k in ((1,2), (2,3), (3,1)):
            f.extend(((i,i+j,i+k),(i+4,i+k,i+j)))

    def plant(self):
        for surface, (v,f) in self.seedlings.items():
            mesh("Crop / " + surface.name, v, f, surface)


def headland(a):
    rim = [(-1.5,-.83),(-1.44,-1.27),(-1.29,-1.44),(-.72,-1.5),(.02,-1.446),
           (.63,-1.492),(1.26,-1.407),(1.46,-1.28),(1.5,-.12),(1.465,.52),
           (1.42,1.29),(1.22,1.44),(.71,1.47),(.32,1.5),(-.54,1.441),
           (-1.28,1.464),(-1.46,1.185),(-1.438,.52),(-1.49,.15)]
    n = len(rim)
    vertices = [(x*s,y*s,z) for s,z in ((1.,0),(.958,.055)) for x,y in rim]
    faces = [tuple(reversed(range(n))),tuple(range(n,n*2))]
    faces += [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    mesh("Foot-worn field margins", vertices, faces, a.path)
    # One shoulder-high tally marks the gate. The bar bears on the post,
    # leaving the centre completely open for the harvest.
    block("Field marker",(-1.08,-1.191,.411),(.063,.064,.782),a.oak,.004)
    block("Copper cap",(-1.08,-1.191,.805),(.076,.077,.04),a.brass)
    guild_cloth(a,-1.08,-1.232,.722)


def ridge(a,x,start,end,r=.144,z=.051,rise=.074):
    # A band of turned sod with asymmetric furrow sections and tapered ends.
    v, f = [], []
    for i in range(8):
        t=i/7
        y=start+(end-start)*t
        u=x+.016*sin(5*y+9*x)
        h=z+rise*(.43 if i in (0,7) else 1+.076*sin(7*y+5*x))
        w=r*(.66 if i in (0,7) else 1+.022*cos(2*y+7*x))
        v.extend(((u-w,y,z),(u-.49*w,y,h),(u+.48*w,y,h),(u+w,y,z)))
        if i:
            k=4*i
            f.extend((k-4+j,k-4+(j+1)%4,k+(j+1)%4,k+j) for j in range(4))
    f.extend(((0,1,2,3),(28,29,30,31)))
    mesh("Clods of turned earth",v,f,a.soil)


def cereal(a,x,y,z,h,green=False):
    # Several blades fan out from one crown. Late-season winds align the ears
    # across the row, but the panicles nod on their own stems.
    rand=a.rng.uniform
    phase=rand(-pi,pi)
    dx=.029*sin(y*3.1+x)+.022
    h *= rand(.87,1.16)
    base=(x,y,z)
    for i in range(4):
        th=phase+i*2.4
        u,v=.116*cos(th),.127*sin(th)
        leaf=rand(.54,.84)*h
        paint=(a.leaf if i%2 else a.tip) if green else (a.tip if i==2 and y>.36 else a.shaft)
        a.blade(base,(x+.34*u+dx*.37,y+.39*v,z+leaf*.73),
                (x+u+dx,y+v,z+leaf),.052,paint)
    for i in (-1,1):
        xx=x+dx+i*.054
        yy=y+i*.022+rand(-.044,.044)
        zz=z+h*rand(.73,1.01)
        a.blade(base,(x+(xx-x)*.38,y+(yy-y)*.41,z+h*.52),
                (xx,yy,zz),.021,a.tip if green else a.shaft,.8)
        a.blade((xx,yy,zz-.008),(xx+.024,yy+.017*i,zz+.042),
                (xx+.06,yy+.038*i,zz+(.017 if green else .099)),.023,
                a.shaft if green else a.awn,1.1)


def stook(a,x,y,h,r):
    base=.047
    profile_z("Tied sheaf", [(r,base),(r*.53,h*.55),(r*.78,h*.76),(r*.69,h*.92)],
              a.straw,center=(x,y),sides=9,cap=True)
    for dz in (.53,.595):
        profile_z("Coiled straw band",[(r*.632,h*dz),(r*.623,h*dz+.021)],
                  a.dark,center=(x,y),sides=9)
    for i in range(12):
        u,v=cos(tau*i/12)*r,sin(tau*i/12)*r
        a.blade((x+u*.46,y+v*.46,h*.65),(x+u*.77,y+v*.77,h*.84),
                (x+u,y+v,h*a.rng.uniform(.95,1.12)),r*.26,a.awn if i%3 else a.shaft)


def harvest(a):
    steppe=a.style=="steppe_nomad"
    north=a.style=="nordic_viking"
    # Leave the first few feet mown where sheaves have been stood to dry.
    for row in range(7):
        x=(row-3)*.352
        start=-1.014 if row<5 else -.65
        if steppe and row in (2,3):
            start=-.46
        ridge(a,x,start,1.264)
        count=round((1.26-start)*5)
        for i in range(count):
            y=start+(i+.5+a.rng.uniform(-.14,.14))*(1.26-start)/count
            cereal(a,x+a.rng.uniform(-.028,.028),y,.099,
                   .239 if steppe else .294,north or (steppe and row%3==0))
    for x,y,h,r in ((.782,-.924,.535,.151),(1.128,-.95,.43,.137),(.948,-1.185,.40,.133)):
        stook(a,x,y,h,r)
    if north:
        # Wheatsheaves beneath a forked, pitch-board rick cap.
        for x in (.51,1.278):
            for d in (-1,1):
                spar((x,-.985+d*.282,.042),(x,-.985,.665),a.oak,.059)
        for d in (-1,1):
            for i in range(5):
                x=.54+i*.181
                spar((x,-.985,.724),(x,-.985+d*.354,.482),a.oak,.175,.04)
        spar((.384,-.985,.714),(1.398,-.985,.714),a.dark,.064)
    if steppe:
        for x in (-.415,.137):
            spar((x,-1.016,.045),(x+.033,-.915,.514),a.oak,.052)
        for i in range(6):
            y=-1.02+i*.013
            z=.166+i*.059
            spar((-.458,y,z),(.213,y,z-.02),a.straw,.067,.067)
        stook(a,-.108,-.717,.412,.151)
    else:
        for x in (-1.268,-.91,-.45):
            block("Split field post",(x,-1.181,.196),(.055,.067,.306),a.oak)
        for z in (.145,.272):
            spar((-1.308,-1.218,z),(-.405,-1.218,z+.024),a.oak,.042,.061)


def paddy(a):
    # Four flooded pans divided by narrow, walkable bunds.
    for x in (-.678,.678):
        for y in (-.423,.727):
            block("Still water",(x,y,.066),(1.202,1.017,.036),a.water,.011)
            for i in range(5):
                for j in range(5):
                    xx=x+(i-2)*.229+a.rng.uniform(-.018,.018)
                    yy=y+(j-2)*.202+a.rng.uniform(-.015,.015)
                    cereal(a,xx,yy,.076,.213 if x<0 else .268,True)
    for x in (-1.026,1.026):
        block("Levee clay",(x,-.991,.092),(.607,.10,.112),a.path)
    for y in (-1.03,.146,1.294):
        block("Packed bund",(0,y,.078),(2.645,.117,.088),a.path)
    block("Water guide",(.008,.126,.077),(.124,2.211,.092),a.path)
    # Counterweighted bamboo sluice with herringbone plank.
    for x in (.759,1.14):
        spar((x,-1.135,.04),(x,-1.135,.376),a.oak,.063)
    for i in range(4):
        block("Gate slat",(.953,-1.17,.105+.061*i),(.392,.03,.056),a.plank)
    spar((.662,-1.13,.363),(1.24,-1.13,.363),a.oak,.051)
    spar((.953,-1.18,.221),(.953,-1.18,.424),a.dark,.045)
    spar((.75,-1.177,.506),(1.181,-1.177,.318),a.flax,.044)


def vineyard(a):
    # Four narrow pergolas. Bunches hang under the outermost trained shoots.
    plum=plain("Grapes in shade",(.092,.047,.093),.62)
    mauve=plain("Dusty grape bloom",(.215,.112,.174),.70)
    leaf=plain("Rain-fed vine leaves",(.064,.147,.062))
    for row in range(4):
        x=-.933+.628*row
        ridge(a,x,-1.01,1.217,.203)
        for y in (-.912,.12,1.135):
            block("Vine post",(x,y,.369),(.071,.071,.642),a.oak)
            block("Saddle",(x,y,.68),(.399,.06,.057),a.plank)
            for d in (-1,1):
                spar((x,y,.481),(x+d*.183,y,.68),a.oak,.035)
        for d in (-1,1):
            spar((x+d*.149,-.991,.699),(x+d*.149,1.241,.699),a.dark,.039)
        for j in range(10):
            y=-.89+j*.218
            side=(-1)**j
            if j%2 == 0:
                tube("Gnarled stock",[(x,y,.093),(x-.033,y,.365),(x+.028,y+.059,.554),
                     (x,y+.104,.689)],.032,a.oak,sides=5)
            spar((x-.18,y,.689),(x+.18,y,.689),a.oak,.025)
            height=.72+a.rng.uniform(-.031,.034)
            for i in range(8):
                d=(-1)**i
                u=d*a.rng.uniform(.104,.235)
                v=a.rng.uniform(-.137,.137)
                a.blade((x+.07*d,y,.69),(x+u*.657,y+v*.634,height+.032),
                        (x+u,y+v,height+a.rng.uniform(-.1,.045)),
                        .081,a.rng.choice((a.leaf,a.tip,leaf)))
            u=x+side*.175
            for i in range(3):
                v=(i-1)*.037
                a.blade((u,y,.69),(u+side*.034,y+v,.59),
                        (u+side*.037,y+v*.627,.456+i*.039),.042,plum if i else mauve,1.02)
    # Shallow lidded grape baskets beside the headland.
    for x,r in ((.68,.147),(1.014,.134)):
        profile_z("Gathering basket",[(.83*r,.052),(r,.214),(r*.91,.22),(r*.87,.172)],
                  a.straw,center=(x,-1.152),sides=9,cap=True)
        for i in range(7):
            u,v=cos(i*tau/7)*.067,sin(i*tau/7)*.063
            a.blade((x,-1.152,.168),(x+u,-1.152+v,.194),
                    (x+u,-1.152+v,.258),.057,plum if i%2 else mauve)


def oasis(a):
    # One header feeds three pairs of raised barley beds in the palm's shade.
    for row in range(6):
        x=-1.082+.322*row+.15*(row//2)
        head= .552 if row<2 else 1.223
        ridge(a,x,-.958,head)
        for i in range(7 if row<2 else 10):
            y=-.839+.207*i
            cereal(a,x+a.rng.uniform(-.028,.028),y,.105,.241,row<4)
    for x in (-.52,.273,1.051):
        block("Open irrigation canals",(x,.108,.061),(.145,2.335,.029),a.water)
    block("Feeder canal",(.16,-1.114,.064),(2.082,.153,.033),a.water)
    for x in (1.207,.922):
        for i in range(7):
            block("Canal curb",(x,-.964+.343*i,.089),(.086,.327,.096),a.foot,.008)
    for x in (-.52,.273,1.051):
        spar((x-.126,-1.013,.091),(x+.126,-1.013,.091),a.oak,.046,.079)
    # Bent date palm, with a scarred collar under two whorls of curved fronds.
    x,y=-.823,.84
    tube("Thick palm trunk",[(x,y,.041),(x-.059,y,.434),(x+.015,y,.865),
         (x,y,.99)],.077,"wood_bark",sides=9)
    profile_z("Old leaf scars",[(.082,.859),(.118,.975),(.068,1.038)],
              "wood_bark",center=(x,y),sides=9,cap=True)
    date=plain("Clusters of dates",(.357,.118,.038))
    for i in range(12):
        angle=tau*i/12
        u,v=cos(angle),sin(angle)
        r=.467 if i%2 else .588
        h=.858 if i%2 else .682
        # Distinct healthy upper and trailing lower branches.
        a.blade((x,y,1.016),(x+r*u*.46,y+r*v*.46,1.16 if i%2 else 1.085),
                (x+r*u,y+r*v,h),.118,a.leaf if i%2 else a.tip,.362)
        if i%2:
            a.blade((x,y,1.018),(x+.117*u,y+.117*v,.852),
                    (x+.147*u,y+.145*v,.718),.071,date,1.18)


def maize(a):
    # Offset benches and pale stone revetments with a stair at the outer edge.
    stone=material("stone_limestone")
    for tier in range(3):
        x=-.037-.085*tier
        y=-.712+.80*tier
        z=.182+.176*tier
        block("Shoulders of the maize terrace",(x,y,(z+.035)/2),(2.239,.792,z-.035),a.path,.032)
        block("Cultivated loam",(x,y,z+.006),(2.108,.701,.045),a.soil)
        block("Irrigation cut",(x-.942,y,z+.027),(.106,.707,.024),a.water)
        for i in range(7):
            block("Retaining course",(x-.948+i*.316,y-.385,z-.066+.009*sin(i*17)),
                  (.312,.073,.147),stone,.012)
        for i in range(3):
            top=z-.088+.059*i
            block("Steps",(x+1.197,y-.255+i*.257,top*.5+.011),(.22,.257,top-.022),stone)
        for j in (-1,1):
            for i in range(8):
                u=x-.756+i*.231+.023*j
                v=y+.157*j+a.rng.uniform(-.024,.024)
                height=a.rng.uniform(.32,.472)
                a.blade((u,v,z+.015),(u+.015,v,z+height*.572),(u+.04,v,z+height),
                        .035,a.leaf,1.02)
                a.blade((u+.037,v,z+height-.044),(u+.058,v,z+height+.05),
                        (u+.084,v,z+height+.115),.025,a.awn)
                for k in range(6):
                    phase=i*1.49+j+k*2.4
                    dx,dy=cos(phase)*.173,sin(phase)*.166
                    h=z+.048+height*k*.101
                    a.blade((u+.018,v,h),(u+dx*.504,v+.55*dy,h+.131),
                            (u+dx,v+dy,h+.046),.057,a.leaf if k<4 else a.tip)
                a.blade((u,v,z+.138),(u,v-.046,z+.206),(u,v-.076,z+.291),.042,a.awn,.97)


def cistern_garden(a):
    # Raised timber vegetable beds. A stave tank and common feed pipe collect
    # water from roof run-off; low bronze taps empty into each open trough.
    green=plain("Dark outer cabbage leaves",(.076,.184,.072))
    heart=plain("Heart leaves",(.31,.433,.156))
    for row in range(5):
        x=(row-2)*.524
        block("Garden bed",(x,.223,.105),(.418,1.973,.125),a.soil)
        for d in (-1,1):
            block("Railway sleeper",(x+d*.221,.223,.117),(.043,2.073,.142),a.oak)
            block("Tie bar",(x,.223+d*1.006,.117),(.475,.049,.142),a.plank)
            for y in (-.716,1.183):
                block("Iron stay",(x+d*.222,y,.128),(.058,.067,.154),a.iron)
        for i in range(8):
            y=-.617+i*.237
            u=x+(-1)**i*.061
            for k in range(12):
                phase=k*2.40+i
                dx,dy=cos(phase),sin(phase)
                reach=.162-k*.008
                z=.222+.013*k
                a.blade((u,y,.156),(u+.099*dx,y+.113*dy,z-.015),
                        (u+dx*reach,y+dy*reach,z+.043),.082,(green,a.leaf,heart)[k//4])
    for x in (1.15,-.724):
        spar((x,-.93,.044),(x,-.93,.292),a.iron,.048)
    profile_z("Stave tank",[(.174,.048),(.201,.37),(.184,.583),(.165,.583),(.165,.54)],
              a.oak,center=(1.102,-1.012),sides=12,cap=True)
    for z,r in ((.166,.201),(.49,.194)):
        profile_z("Black iron hoop",[(r,z),(r,z+.046)],a.iron,
                  center=(1.102,-1.012),sides=12)
    profile_z("Water in barrel",[(.17,.544),(.17,.556)],a.water,
              center=(1.102,-1.012),sides=12,cap=True)
    tube("Feed line",[(-1.123,-.932,.262),(1.021,-.932,.262)],.038,a.brass,sides=8)
    for i in range(5):
        x=(i-2)*.524
        tube("Bent taps",[(x,-.932,.261),(x,-.717,.261),(x,-.702,.205)],.029,a.brass,sides=7)


def farm(style, footprint, work):
    if tuple(footprint)!=(3,3):
        raise ValueError("Production farms require their three-tile plot")
    a=Plot(style)
    headland(a)
    {"west_europe":harvest, "steppe_nomad":harvest, "nordic_viking":harvest,
     "east_asia":paddy, "desert_oasis":oasis, "byzantine_med":vineyard,
     "ironforge_guild":cistern_garden, "meso_sun":maize}[style](a)
    a.plant()
