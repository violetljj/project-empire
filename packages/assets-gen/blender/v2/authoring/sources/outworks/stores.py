"""A pulley gable for grain and a folding paddock for the remounts."""
from math import cos, pi, sin, tau
from joinery import BOTH, shift


def manor_grange(k):
    # Space for two carts' worth of goods under one long, load-bearing hoist.
    y=.104
    k.stone_step(0,y,.023,1.43,1.338,.145)
    k.box((0,y,.534),(1.282,1.256,.738),'plaster')
    k.extrude([(-.648,y+.622,.87),(.648,y+.622,.87),(0,y+.622,1.458)],(0,-1.244,0),'plaster')
    for z in [.194,.485,.835]:
        k.box((0,y,z),(1.379,1.33,.047),'tar')
    for side in BOTH:
        x=side*.65
        for i in range(6):
            v=y-.625+i*.25
            k.beam((x,v,.145),(x,v,.92),.065,.073,'oak',True)
            k.box((x,v,.175),(.116,.113,.086),'sill')
            if i<5:
                k.beam((x,v,.507),(x,v+.25,.819),.041,.049,'oak',True)
                if i%2:
                    a=len(k.verts)
                    k.window(0,0,.232,.136,.168,'cut')
                    shift(k,a,x+side*.009,v+.125,side*pi*.5)
        for v in (-.536,.746):
            k.beam((.256*side,v,.19),(.256*side,v,.88),.065,.078,'tar',True)
            k.beam((.271*side,v,.49),(.638*side,v,.79),.049,.052,'oak',True)
            k.beam((.232*side,v,.85),(.435*side,v,1.08),.039,.052,'oak',True)
            k.beam((.187*side,v,.84),(.187*side,v,1.265),.049,.078,'tar',True)
            for z in (.185,.84):
                k.box((.653*side,v,z),(.108,.106,.064),'cut')
                k.rod((.653*side,v-.056,z),(.653*side,v+.066,z),.013,'iron')
        k.window(side*.457,-.531,.25,.203,.142,'oak')
    k.tiles(0,y,.827,1.582,1.456,.681,'slate',12,8)
    k.box((0,-.56,.48),(.455,.062,.63),'shade')
    k.box((0,.749,.51),(.416,.052,.649),'oak')
    for s in BOTH:
        k.beam((s*.186,.789,.198),(-s*.186,.789,.787),.038,.036,'cut')
        k.box((0,.797,.489+s*.227),(.407,.025,.046),'iron')
    k.flag(.461,.796,.831,.222,.37,angle=pi)
    for i in range(6):
        x=(i-2.5)*.068
        k.box((x,-.599,.467),(.065,.034,.583),'oak' if i%2 else 'cut')
    for s in BOTH:
        for z in (.293,.669):
            k.hinge(s*.116,-.623,z,.181)
        k.loop(s*.042,-.651,.422,.021,.033,.007,'iron')
    k.stone_step(0,-.669,.018,.602,.167,.08)
    for side in BOTH:
        k.box((0,.737 if side>0 else -.547,1.09),(.33,.06,.36),'shade')
        for i in range(7):
            k.box((.04*(i-3),.774 if side>0 else -.586,1.09),(.036,.024,.31),'oak' if side>0 else 'tar')
    k.box((0,-.643,.915),(.51,.238,.045),'cut')
    k.box((0,-.599,1.27),(.084,.61,.103),'tar')
    k.beam((0,-.622,.95),(0,-.846,1.256),.068,.066,'oak',True)
    k.rod((-.049,-.851,1.186),(.049,-.851,1.186),.067,'cut',20)
    k.rod((-.067,-.851,1.186),(.067,-.851,1.186),.026,'iron',12)
    k.cord([(0,-.691,1.23),(0,-.833,1.258),(0,-.904,1.231),(0,-.922,1.172),(0,-.922,.537)],.011)
    k.sack(0,-.871,.304,.098,.244)
    k.flag(-.472,-.646,.802,.253,.364)
    for i in range(4):
        k.sack(-.76+i*.172,-.774 if i<3 else -.713,.037,.095,.195+.037*(i%2))
    k.sack(-.502,-.796,.193,.085,.203)
    for i in range(3):
        k.bundle(.624+i*.111,-.629+.192*i)
    # A forged crescent on a long ash haft. Edge and spine have separate profiles.
    k.rod((.335,-.79,.052),(.592,-.752,.767),.018,'cut',9)
    k.rod((.561,-.757,.674),(.61,-.746,.807),.021,'iron',10)
    for i in range(12):
        def p(j,t):
            a=.32+j*.187
            r=.131-t*.045*(1-j/12)
            return .479+r*cos(a),-.76,.745+r*sin(a)
        k.extrude([p(i,0),p(i+1,0),p(i+1,1),p(i,1)] if i<11 else
                  [p(i,0),p(i+1,0),p(i,1)],(0,-.019,0),'iron')
    k.stockade(-.715,.715,.873,height=.272)
    for side in BOTH:
        k.crate(side*.822,.236,.04,.216,.373,.287)
        k.pot(side*.795,.587,.04,.118,.24,'unglazed')


def remount_corral(k):
    # The cloth roof folds into sections. Sawn poles occupy the otherwise empty back corner.
    x,y=-.218,.337
    k.drum((x,y,.036),.534,.526,.072,32,'tar')
    k.drum((x,y,.106),.5,.494,.399,32,'felt')
    for i in range(24):
        a=tau*i/24
        s,c=sin(a),cos(a)
        if c>-.9:
            k.rod((x+.503*s,y+.503*c,.097),(x+.501*s,y+.501*c,.493),.012,'cut',6)
        for radius,z in [(.47,.117),(.485,.26)]:
            u=x+s*radius
            v=y+c*radius
            k.beam((u,v,z),(x+radius*sin(a+.31),y+radius*cos(a+.31),z+.152),.022,.02,'tar')
    for z, mat in [(.114,'madder'),(.144,'gold'),(.412,'madder'),(.447,'team')]:
        k.drum((x,y,z),.514,.514,.049 if z>.443 else .027,36,mat)
    k.drum((x,y,.486),.565,.172,.271,36,'felt')
    k.drum((x,y,.482),.575,.533,.044,36,'team')
    k.drum((x,y,.519),.54,.516,.018,36,'gold')
    for i in range(18):
        a=tau*i/18
        k.rod((x+.57*cos(a),y+.57*sin(a),.491),(x+.153*cos(a),y+.153*sin(a),.769),.01,'oak',6)
        k.rod((x+.551*cos(a),y+.551*sin(a),.456),(x+.559*cos(a),y+.559*sin(a),.491),.012,'gold',6)
    k.drum((x,y,.748),.182,.171,.039,32,'oak')
    k.drum((x,y,.786),.148,.148,.004,32,'shade')
    for i in range(5):
        k.rod((x+.045*(i-2),y-.14,.791),(x+.045*(i-2),y+.14,.791),.009,'cut',6)
    k.door(x,y-.509,.069,.326,.352)
    for j in range(3):
        k.box((x,y-.528-j*.047,.04+.023*(2-j)),(.435,.06,.056),'cut')
    for a in (0,pi/2,pi,3*pi/2):
        i=len(k.verts)
        if a:
            k.stockade(-.852,.852,-.856,height=.361)
        else:
            k.stockade(-.852,-.49,-.856,height=.361)
            k.stockade(.06,.852,-.856,height=.361)
            for level in (.082,.326):
                k.beam((-.497,-.851,level),(.068,-.851,level),.04,.044,'oak')
            k.beam((-.489,-.856,.073),(.061,-.856,.308),.035,.043,'cut')
            k.flag(.321,-.887,.32,.218,.211)
        shift(k,i,angle=a)
    for u in (.467,.754):
        k.lathe((u,-.279,.026),(u,-.279,1.097),[(0,.053),(.63,.033),(.72,.046),(.76,.039),
                (.86,.037),(.93,.052),(1,.016)],['oak','cut','bronze','oak','team','gold'],14)
        k.rod((u,-.336,.765),(u,-.231,.765),.014,'bronze')
        k.loop(u,-.348,.64,.071,.124,.011,'cut',.011)
        k.loop(u+.004,-.369,.634,.074,.134,.008,'linen',.018)
        k.loop(u+.008,-.375,.671,.057,.085,.01,'cut',.005)
        for j in range(4):
            k.rod((u,-.279,.364+j*.027),(u,-.279,.38+j*.027),.058,'cut',12)
    k.beam((.382,-.279,.926),(.826,-.279,.926),.08,.069,'tar',True)
    for dx in (-.04,0,.04):
        k.rod((.379+dx,-.608,.071),(.526+dx,-.279,.9),.013,'cut',8)
    for i in range(3):
        k.bundle(.484,.078+i*.193)
    for j in range(7):
        k.rod((.692+j%3*.064,.017,.077+j//3*.063),(.686+j%3*.064,.697,.077+j//3*.063),.032,'cut')
    for i in range(4):
        k.sack(-.708,-.61+i*.134,.04,.075,.175)
    # Removable feed trough. Iron straps hold sloping staves to both end boards.
    k.box((.501,-.654,.17),(.427,.116,.068),'straw')
    for s in BOTH:
        k.box((.501+s*.216,-.654,.151),(.034,.187,.16),'cut')
        k.box((.501+s*.164,-.654,.09),(.041,.235,.088),'tar')
        k.box((.501,-.654+.079*s,.161),(.403,.031,.147),'oak')
        for x in (.34,.662):
            k.box((x,-.654+.089*s,.164),(.026,.021,.15),'iron')
            k.rod((x,-.654+.089*s,.21),(x,-.654+.107*s,.21),.008,'bronze',6)
