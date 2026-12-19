"""The general's field command and a sun-bearer's awning of bound cane."""
from math import cos, sin, tau

from camp_kit import arms, chest, desk, drum, roll, rug
from bastion_standards import badge
from camp_standards import colour, guy, spans, tieback
from east_asia_roofs import lamp


def _silk(k):
    """One long ridge, a hollow between corner ties and two flicked terminals."""
    def cloth(u,t):
        d=abs(t)
        return (.748*u, .153+t*(.479+.095*abs(u)**3),
                1.33-.418*d-.432*d*(1.-d)+(.157+.061*d)*abs(u)**3)
    us=tuple(i/6 for i in range(-6,7))
    for s in (-1,1):
        for a,b in spans(us):
            for t,u in spans((0.,.159,.439,.667,.759,.916,.958,1.)):
                tone='honey' if t in (.667,.916) else 'team' if t==.759 else 'bluecloth'
                if abs(a+b)>1.63 and t<.667:
                    tone='madder'
                k.sheet([cloth(a,s*t),cloth(b,s*t),cloth(b,s*u),cloth(a,s*u)],tone)
            if s==1:
                k.beam(cloth(a,0.),cloth(b,0.),.047+.005*a,.044,'oxblood')

            def hem(u,d):
                x,y,z=cloth(u,s)
                return (x,y+s*.018*d,z-(.148+.087*sin(u*tau*1.5)**2)*d)
            for d,t,mat in [(0.,.843,'madder'),(.843,1.,'honey')]:
                k.sheet([hem(a,d),hem(a,t),hem(b,t),hem(b,d)],mat)

        x0,y0,h=cloth(s,0.)
        k.beam((x0,y0,.018),(x0,y0,h+.049),.063,.061,'oxblood')
        k.beam((x0,y0,h-.043),(x0+.138*s,y0,h+.121),.067,.059,'gold')
        k.beam((x0+.138*s,y0,h+.11),(x0+.064*s,y0,h+.183),.049,.046,'cut')
        for t in (-1,1):
            for a,b in spans((0.,.159,.439,.667,1.)):
                k.beam(cloth(s,t*a),cloth(s,t*b),.033-.003*a,.031,'honey')
            x,y,z=cloth(s,t)
            k.beam((s*.653,.153+.489*t,.018),(x,y,z+.054),.06,.059,'oxblood')
            k.drum((x,y,z+.027),.06,.023,.094,7,'gold')
            guy(k,(x,y,z-.033),s*.926,.925 if t>0 else -.577)
        for a,b in spans(us):
            if s==-1:
                continue
            def back(u,d):
                x,y,z=cloth(u,s)
                return (x*(.871+.129*(1.-d)),y-.06*d+.019*sin(21*u),z*(1.-d)+.048*d)
            for t,v in spans((0.,.194,.61,.72,.938,1.)):
                k.sheet([back(a,t),back(b,t),back(b,v),back(a,v)],
                        'bluecloth' if t in (.61,.938) else 'felt')
    # Raised centre panels let the field table be seen in profile.
    for s in (-1,1):
        for a,b in spans(us):
            def flank(u,t):
                x,y,z=cloth(s,u)
                h=.231+.53*max(.0,-u+.22)
                return (x-s*.038*t+.012*sin(u*13.),y,z*(1.-t)+t*h)
            for t,v in spans((0.,.213,.73,.888,1.)):
                k.sheet([flank(a,t),flank(b,t),flank(b,v),flank(a,v)],
                        'indigo' if t==.888 else 'linen')
        tieback(k,(s*.674,-.354,.912),(s*.275,-.337,.845),.113,'bluecloth','honey')
        p=cloth(.705*s,-1.)
        k.beam((p[0],p[1]+.012,p[2]),(p[0],p[1]-.083,p[2]-.143),.032,.03,'oak')
        lamp(k,p[0],p[1]-.08,p[2]-.149,.283)


def headquarters(k):
    _silk(k)
    rug(k,.013,.068,1.241,.867,'madder','honey')
    desk(k,.014,-.091,.03)
    roll(k,-.31,.384,.042,.407,.112,'felt')
    arms(k,'east_asia',.626,-.645,.279,count=3,height=.82,r=.153)
    drum(k,-.554,-.696,-.179)
    colour(k,'east_asia',-.782,-.161,1.536,.324,.737,-1.22)


def _sun(k,x,y,z):
    """A ceremonial fan of bent plumes, lashed to a bronze solar disk."""
    for j in range(-4,5):
        a=j*.271
        reach=.584-.021*abs(j)+.036*(j%2)
        def vertex(d,w,lift):
            r=d*reach
            return (x+sin(a)*r+cos(a)*w,y+r*r*.43+lift,z+cos(a)*r-sin(a)*w)
        dye='madder' if j%3==0 else 'turquoise' if j%2 else 'indigo'
        keys=[(.128,.008),(.469,.048),(.81,.055),(1.,.011)]
        for (a0,w0),(a1,w1) in spans(keys):
            for s in (-1,1):
                k.sheet([vertex(a0,0.,-.014),vertex(a1,0.,-.014),vertex(a1,w1*s,0.),
                         vertex(a0,w0*s,0.)],dye if a1<1 else 'honey')
            k.beam(vertex(a0,0.,-.015),vertex(a1,0.,-.015),.012,.012,'reed')
    for r,t,mat in [(.224,.0,'tar'),(.191,.043,'gold'),(.137,.074,'team')]:
        k.extrude([(x+r*cos(i*tau/16),y-t,z+r*sin(i*tau/16)) for i in range(16)],
                  (0.,-.054,0.),mat)
    badge('meso_sun',lambda pts:k.panel([(x+.102*a,y-.134,z+.102*b) for a,b in pts],'linen'))


def _cotton(k):
    """The corner cords lift the left shoulder of the canopy like a bird's wing."""
    def point(u,d):
        x=u*(.736-.077*d)
        y=-.31+d*.974
        return (x,y,.873+.287*d+.227*u*u-.125*u-.606*d*(1.-d))
    us=tuple(i/7 for i in range(-7,8))
    for a,b in spans(us):
        for t,v in spans((0.,.073,.197,.338,.55,.794,.907,1.)):
            mat='felt' if abs(a+b)<1.43 else 'madder'
            if t in (.073,.794):
                mat='team'
            elif t in (0.,.907):
                mat='honey'
            elif abs(a+b)<.433:
                mat='turquoise'
            k.sheet([point(a,t),point(b,t),point(b,v),point(a,v)],mat)
        for t in (0.,1.):
            k.beam(point(a,t),point(b,t),.034+.003*a,.042,'reed')
        x,y,z=point(a,0.)
        drop=.094+.054*(int(a*7)%2)
        k.sheet([(x,y,z),(x+.094,y,z+.5*(point(b,0.)[2]-z)),
                 (x+.089,y-.017,z-drop),(x+.018,y-.018,z-drop)],
                'madder' if abs(a)>.417 else 'honey')
    for s in (-1,1):
        for t in (0.,1.):
            x,y,z=point(s,t)
            k.beam((x*.897,y,.014),(x,y,z+.063),.074,.073,'tar')
            k.drum((x,y,z-.091),.062,.062,.079,7,'reed')
            k.drum((x,y,z+.053),.061,.055,.08,7,'turquoise')
            guy(k,(x,y,z-.028),.925*s,-.505 if not t else .886)
        for t,v in spans((0.,.197,.338,.55,.794,1.)):
            k.beam(point(s,t),point(s,v),.022+.003*t,.023,'cut')
        # Bound cane panels on two low rails, their points free of the roof.
        for j in range(13):
            h=.483+j*.015+.023*sin(j*2.36)
            k.drum((s*.599,-.23+j*.069,.025),.038,.031,h,5,'reed' if j%3 else 'cut')
        for h in (.151,.408):
            k.box((s*.618,.167,h),(.054,.942,.044),'tar')
    for s in (-1,1):
        k.beam((.536*s,.549,.017),(.103*s,.641,1.268),.051,.047,'oak')
    _sun(k,.0,.624,1.28)


def feathers(k):
    _cotton(k)
    rug(k,.0,.074,1.162,.881,'madder','indigo')
    chest(k,.261,.062,medical=True)
    roll(k,-.292,.074,.042,.364,.118,'madder')
    drum(k,.498,-.671)
    arms(k,'meso_sun',-.541,-.588,-.315,height=.831,r=.19)
    k.pot(.124,-.568,.042,.098,.226,'clay')
    k.pot(.041,-.746,.039,.065,.174,'turquoise')
