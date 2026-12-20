"""Windwash Court, the Shield order's open-air infirmary. Street at -Y.

The high linen loft catches the breeze above the wards. Shorter tiled
returns frame a sunlit washing court; the lane can see straight in.
"""
from math import cos, pi, sin, tau
from ford_spur_wood import banner, loft, roof
from ford_river_kit import lathe


def linen(k, x, y, top, width, drop, seed, back=False):
    # Fold over the rod, billow forward, and gather again at the selvage.
    # The woven indigo stripe follows the creases, not a flat decal.
    def edge(u, t):
        wave = sin(11*u+seed+.52*t)
        belly = .129*sin(pi*t*.86)+.034*wave*(.46+t)
        gust = .062*t*t*cos(4*u+seed)
        return (x+width*(u-.5)+gust, y+belly*(.684 if back else -.65),
                top-drop*t-.044*sin(pi*u)+t*.027*wave)
    for i in range(6):
        for a,b,key in ((0.,.816,'linen'),(.816,.898,'indigo'),(.898,1.,'linen')):
            panel=[edge(i/6,a),edge(i/6,b),edge((i+1)/6,b),edge((i+1)/6,a)]
            k.panel(panel,key)
            k.panel(panel[::-1],key)


def court(k):
    plan = [(-1.467,-1.138),(-1.226,-1.467),(.779,-1.467),(1.467,-.886),
            (1.467,1.198),(1.181,1.467),(-1.213,1.467),(-1.467,1.197)]
    k.extrude([(x,y,0.) for x,y in plan],(0,0,.067),'sill')
    for i in range(5):
        for j in range(3):
            x = -.411+j*.361
            k.box((x,-1.257+i*.366,.078),(.354,.357,.043),
                  'quarry' if (i+j)%3 else 'fossil')
    # Scalloped wash basin, nested stone lip, still green water.
    x,y = -.071,-.511
    lathe(k,x,y,.091,[(.233,0.),(.272,.073),(.278,.241),(.319,.249),
                      (.321,.313),(.261,.329),(.253,.22)],
          ['sill','quarry','chalk','fossil','chalk','sill'],12)
    k.panel([(x+.26*cos(i*tau/12),y+.26*sin(i*tau/12),.347)
             for i in range(12)],'jade')
    for i in range(3):
        k.box((-.989+(i-1)*.212,-1.253,.116),(.208,.192,.123),'quarry')


def cooling(k):
    # Two long faces open to the wind. Project the upper deck on short
    # diagonal knees and leave air visible between the hanging sheets.
    k.box((0,.86,.168),(2.72,1.021,.245),'quarry')
    k.box((0,.909,.652),(2.551,.21,.91),'lime')
    k.box((0,.861,1.119),(2.75,1.031,.118),'oak')
    k.box((0,.861,1.187),(2.79,1.052,.057),'fossil')
    k.box((0,.229,.132),(.74,.223,.174),'quarry')
    k.box((0,.121,.118),(.821,.087,.068),'fossil')
    for s in (-1,1):
        # The through ward can be approached from either side of the block.
        u = .909+s*.116
        k.box((0,u,.641),(.629,.049,.731),'tar')
        for t in (-1,1):
            k.box((t*.278,u+s*.042,.624),(.067,.093,.676),'oak')
            k.box((t*.12,u+s*.037,.617),(.221,.047,.627),'cut')
            k.box((t*.086,u+s*.071,.609),(.035,.039,.132),'gold')
        k.box((0,u+s*.026,.955),(.677,.088,.081),'oak')
        y = .86+s*.447
        for x in (-1.265,-.428,.428,1.265):
            k.box((x,y,1.226),(.091,.096,2.148),'oak')
            k.box((x,y,.409),(.181,.17,.311),'sill')
            k.box((x,y,.576),(.191,.19,.063),'quarry')
            k.box((x,y,2.136),(.152,.149,.079),'cut')
            k.beam((x,y-s*.257,.746),(x,y,1.084),.072,.08,'cut')
        k.box((0,y,2.221),(2.73,.13,.117),'oak')
        k.box((0,y,1.42),(2.618,.071,.071),'cut')
        for x in (-.846,0.,.846):
            arch = [(x+.396*cos(i*pi/6),y,1.889+.304*sin(i*pi/6)) for i in range(7)]
            loft(k,arch,(0,1,0),.068,.081,'cut')
        # Hand rail hung below the curved head, held off the outer post.
        rod = y+s*.058
        k.box((0,rod,2.057),(2.674,.051,.047),'tar')
        for i,x in enumerate((-.838,0.,.838)):
            if s==1 and i==1:
                continue
            linen(k,x,rod,2.071,.641 if i!=1 else .721,
                  [.671,.778,.572][i],i+s,s==1)
        if s==1:
            k.box((0,y,.935),(2.622,.078,.087),'cut')
            for x in (-.843,.843):
                linen(k,x,y+.012,.957,.55,.497,3,True)
            banner(k,0,y+.031,2.04,.372,.692)
    for s in (-1,1):
        x = s*1.267
        k.box((x,.86,2.218),(.124,.967,.133),'oak')
        k.box((x,.86,1.42),(.109,.907,.074),'cut')
        k.box((x,.86,1.282),(.071,.891,.2),'team')
        for u in (-1,1):
            k.beam((x,.86+u*.396,1.813),(x,.86+u*.11,2.211),.065,.073,'cut')
        k.box((x,.86,2.317),(.086,.092,.246),'cut')
    # A shallow hipped roll instead of a church gable or bell tower.
    def point(u,v):
        a = abs(v)
        return (u*(1.139+.253*a),.86+v*.544,
                2.264+.492*(1.-a)*(1.-.53*a)+.14*u*u)
    roof(k,point,[-1.,-.63,0.,.63,1.],[-1.,-.44,0.,.44,1.],.068,material='copper')
    for s in (-1,1):
        ridge = point(s,0.)
        for t in (-1,1):
            k.beam(ridge,point(s,t),.068,.062,'cut')
        k.panel([point(s,-1.),point(s,1.),ridge][::s],'moss_tile')
        k.box((1.127*s,.86,2.921),(.138,.111,.129),'cut')


def crock(k,x,y,z,h,key):
    lathe(k,x,y,z,[(h*r,h*u) for r,u in
          ((.227,0.),(.381,.42),(.34,.689),(.223,.797),(.247,.937),(.161,.981))],
          (key,key,key,'cut','reed'),7)
    k.panel([(x+.163*h*cos(i*tau/7),y+.163*h*sin(i*tau/7),z+.98*h)
             for i in range(7)],'shade')


def wing(k,s):
    # One return is the dispensary, the short one a sheltered bench.
    x = .984*s
    end = -1.033 if s<0 else -.683
    upper = 1.142 if s<0 else .952
    depth = .168-end
    mid = end+depth*.5
    k.box((x,mid,.202),(.818,depth,.272),'sill')
    k.box((x,mid,.349),(.839,depth,.079),'quarry')
    for d in (-1,1):
        u = x+d*.307
        for y in (end,mid,.168):
            k.box((u,y,.168+upper*.5),(.084,.094,upper),'oak')
            k.box((u,y,.451),(.129,.147,.139),'fossil')
        k.box((u,mid,upper+.106),(.106,depth+.113,.107),'oak')
    # Blind outer wall pierced by blue vents under a projecting sill.
    u = x+.303*s
    k.box((u,mid,upper*.5+.225),(.067,depth-.054,upper-.203),'plaster')
    for i in (-1,1):
        y = mid+i*depth*.242
        peak = upper-.142
        k.box((u+.042*s,y,peak),(.034,depth*.247,.311),'shade')
        for j in (-1,0,1):
            k.box((u+.066*s,y+j*depth*.081,peak),(.036,.043,.318),'cut')
        k.box((u+.084*s,y,peak-.163),(.145,depth*.317,.048),'cut')
    # Recessed shelf and peg rail, visible from the open court.
    k.box((x,mid,.536),(.578,depth-.077,.106),'oak')
    if s<0:
        for i,key in enumerate(('jade','clay','bluecloth','reed')):
            crock(k,x+.127,mid+i*.249-.311,.581,.242+.052*sin(i*4),key)
    else:
        for i in range(3):
            k.box((x-.043,mid+.184,.642+i*.109),(.421-i*.045,.333,.105),
                  'linen' if i!=1 else 'indigo')
        banner(k,x,end-.054,.992,.33,.456)
    def tile(u,v):
        t = abs(v)
        return (x+.413*v,mid+u*(depth*.5+(.217 if u<0 else .017)),
                upper+.149+.433*(1.-t)*(1.-.29*t)+.095*u*u)
    roof(k,tile,[-1.,-.43,.19,1.],[-1.,-.49,0.,.49,1.],.067,material='copper')
    k.panel([tile(-1.,-1.),tile(-1.,1.),tile(-1.,0.)],'lime')
    k.panel([tile(1.,1.),tile(1.,-1.),tile(1.,0.)],'lime')
    k.box((x,.275,upper+.06),(.608,.245,.134),'cut')
    k.box((x,end,upper+.285),(.072,.086,.462),'oak')
    for t in (-1,1):
        k.beam((x+t*.31,end,upper+.116),(x,end,upper+.482),.058,.064,'cut')


def lamp(k):
    # Framed dispensary recess, amber vessel held in a shallow shell.
    x,y = -.984,-1.148
    k.box((x,y+.074,.842),(.52,.064,.962),'shade')
    for t in (-1,1):
        k.box((x+t*.222,y,.746),(.102,.165,.676),'quarry')
    arc = [(x+.218*cos(i*pi/8),y,1.069+.214*sin(i*pi/8)) for i in range(9)]
    loft(k,arc,(0,1,0),.093,.172,'fossil')
    k.box((x,y,.466),(.591,.277,.118),'chalk')
    k.box((x,y-.039,.924),(.057,.071,.429),'gold')
    lathe(k,x,y-.044,.649,[(.047,0),(.126,.067),(.121,.257),(.054,.327)],
          ['gold','honey','gold'],8)
    for t in (-1,1):
        k.box((x+t*.096,y-.108,.809),(.029,.033,.219),'tar')


def beds(k):
    # Hand-cut leaf fans and a few lavender spikes share the main swatches.
    for x,y,length in ((.481,-.498,1.173),(-.496,-.413,.935)):
        k.box((x,y,.155),(.172,length,.155),'cut')
        k.box((x,y,.234),(.154,length-.034,.031),'loam')
        for i in range(8):
            v = y+length*(i-3.5)*.119
            for j in range(6):
                a = j*2.4+i
                h = .343+.092*sin(j*8+i)
                p = (x,v,.238)
                tip = (x+.125*cos(a),v+.118*sin(a),h)
                q = (x-.049*sin(a),v+.046*cos(a),.336)
                k.panel([p,q,tip],'sage' if j%2 else 'leaf')
                k.panel([p,tip,q],'leaf')
            if i%3:
                h = .502+.078*sin(i*4)
                k.beam((x,v,.249),(x+.029,v,h),.019,.021,'leaf')
                k.box((x+.029,v,h),(.063,.061,.104),'herb' if i%2 else 'blossom')


def build(k):
    court(k)
    cooling(k)
    wing(k,-1)
    wing(k,1)
    lamp(k)
    beds(k)
