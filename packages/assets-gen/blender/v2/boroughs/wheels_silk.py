"""The oasis sends the wind inside; the straits take their sails out to it.
All bearings and their swept clearances are in the mill's local frame.
"""
from math import cos, sin, pi, tau

from works import spindle, wheel


def _place(k, start, x, y, a=0):
    c,s = cos(a),sin(a)
    for i in range(start,len(k.verts)):
        u,v,z = k.verts[i]
        k.verts[i] = x+c*u-s*v,y+s*u+c*v,z


def _batter(k,x,y,z,w,end,h,mat):
    def corners(width,height):
        return [(x+a*width/2,y+b*width/2,height) for a,b in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    low,high = corners(w,z),corners(end,z+h)
    k.panel(low[::-1],mat)
    k.join(low,high,mat)
    k.panel(high,mat)


def _meal(k,x,y,r,z=.038,tied=False):
    k.drum((x,y,z),r*.691,r,r*.881,8,'felt')
    if tied:
        k.drum((x,y,z+r*.881),r,r*.265,r*.947,8,'linen')
        k.drum((x,y,z+r*1.828),r*.205,r*.38,r*.24,7,'oak')
    else:
        k.drum((x,y,z+r*.881),r,r*.893,r*.564,8,'linen')
        k.dome((x,y,z+r*1.438),r*.819,r*.469,8,'straw',2)


def _banner(k,x,y,z,w,h):
    k.box((x,y,z),(w+.084,.054,.047),'cut')
    for i in range(5):
        def pt(j,t):
            u = j/5
            return x+w*(u-.5)+.016*t,y+.025*sin(8*u+t)-.071*t,z-h*t*(.85+abs(.3*u-.15))
        k.sheet([pt(i,0),pt(i+1,0),pt(i+1,.857),pt(i,.857)],'team')
        k.sheet([pt(i,.857),pt(i+1,.857),pt(i+1,1),pt(i,1)],'gold')


def _port(k,x,y,z,w,h):
    k.box((x,y,z+h*.5),(w,.061,h),'shade')
    k.box((x,y-.021,z), (w+.057,.119,.045),'chalk')
    for s in [-1,1]:
        k.box((x+s*w*.496,y-.026,z+h*.49),(.031,.058,h),'oak')


def _vents(k):
    # Four slit piers frame three open mouths. There is no wall behind
    # the head mouldings: sky and the coloured vanes alternate in the gaps.
    for i in range(4):
        start = len(k.verts)
        for x in [-.486,-.162,.162]:
            k.box((x,-.486,1.878),(.077,.084,.757),'lime')
            k.box((x,-.513,1.895),(.048,.055,.724),'chalk')
            k.box((x,-.486,1.581),(.125,.127,.085),'sand')
            k.box((x,-.486,2.224),(.108,.118,.064),'fossil')
        for x in [-.324,0,.324]:
            for s in [-1,1]:
                # The two halves of a lancet meet above a deep stone reveal.
                pts = [(x+s*dx,-.446,z) for dx,z in
                       [(0,2.354),(.082,2.306),(.128,2.224),(.162,2.224),(.162,2.404),(0,2.404)]]
                for panel in [pts[:2]+pts[4:], pts[1:5]]:
                    k.extrude(panel if s>0 else panel[::-1],(0,-.091,0),'lime')
        for u in [-.271,.271]:
            k.box((u,-.506,2.409),(.052,.202,.047),'tar')
        k.box((0,-.489,2.42),(1.158,.152,.071),'chalk')
        k.box((0,-.488,2.467),(1.213,.202,.039),'cut')
        _place(k,start,0,0,i*pi/2)
    # Only a narrow bridge crosses the open top of the wind well.
    k.box((0,0,2.428),(1.167,.088,.063),'oak')
    k.drum((0,0,2.397),.112,.084,.106,10,'iron')
    k.drum((0,0,2.503),.063,.031,.063,8,'gold')


def _wind_house(k):
    _batter(k,0,0,.036,1.218,1.183,.194,'lime')
    _batter(k,0,0,.219,1.168,.955,1.234,'sand')
    _batter(k,0,0,.649,1.112,1.096,.126,'indigo')
    _batter(k,0,0,.765,1.094,1.093,.031,'gold')
    k.box((0,0,1.433), (1.064,1.064,.089),'lime')
    k.box((0,0,1.493), (1.138,1.138,.071),'chalk')
    for side in range(4):
        start = len(k.verts)
        for x in [-.44,-.217,0,.217,.44]:
            k.box((x,-.526,.704),(.063,.075,.047),'turquoise')
            k.box((x,-.496,1.389),(.058,.148,.087),'oak')
        _port(k,-.054 if side%2 else .138,-.512,.986,.121,.242)
        if side in [1,2]:
            _port(k,-.174,-.569,.308,.117,.217)
        _place(k,start,0,0,side*pi/2)
    # Recessed service door in a projecting stone reveal.
    k.arch((-.155,-.568,.579),.177,.072,.144,'chalk',8,.184)
    k.door(-.155,-.602,.058,.323,.552)
    for u in [-.372,.061]:
        k.beam((u,-.605,.074),(u,-.569,.596),.093,.146,'lime')
    k.box((-.155,-.662,.091),(.442,.188,.108),'quarry')
    k.box((-.155,-.766,.063),(.494,.117,.052),'chalk')
    start = len(k.verts)
    k.window(.165,-.584,.299,.393,.312)
    _banner(k,-.174,-.535,1.354,.263,.493)
    _place(k,start,0,0,-pi/2)
    _vents(k)


def _quern(k):
    # The miller's outdoor dressing stone. The raised hopper leaves its
    # hand-cut rings, central spindle and flour chute visible from the lane.
    x,y = .53,-.639
    for z,r,h,mat in [(.037,.35,.121,'quarry'),(.157,.306,.177,'lime'),
                      (.332,.313,.06,'sill'),(.391,.307,.136,'fossil')]:
        k.drum((x,y,z),r,r*.978,h,12,mat)
    k.drum((x,y,.524),.107,.093,.037,10,'iron')
    k.drum((x,y,.557),.048,.042,.229,7,'oak')
    for s in [-1,1]:
        u = x+s*.278
        k.box((u,-.461,.487),(.07,.076,.891),'oak')
        k.box((u,-.461,.133),(.134,.131,.19),'stone')
        k.beam((u,-.461,.719),(x,-.462,.913),.056,.054,'cut')
    k.box((x,-.462,.911),(.714,.086,.089),'cut')
    k.beam((x,-.652,.736),(x,-.462,.908),.068,.057,'oak')
    _batter(k,x,-.469,.882,.106,.361,.187,'oak')
    _batter(k,x,-.469,1.051,.376,.381,.038,'cut')
    k.dome((x,-.469,1.087),.153,.063,9,'straw',2)
    k.beam((.252,-.658,.351),(.053,-.737,.265),.112,.049,'cut')
    _meal(k,.038,-.762,.133)


def _palm(k):
    base = (.677,.674,.043)
    k.beam(base,(.723,.62,.683),.103,.091,'tar',True)
    k.beam((.723,.62,.665),(.664,.584,1.201),.072,.079,'oak',True)
    for i in range(10):
        a = 2.4*i
        def blade(t,s):
            r = (.296-.024*(i%3))*t
            w = s*.066*sin(t*pi)
            return (.664+r*cos(a)-w*sin(a),.584+r*sin(a)+w*cos(a),
                    1.166+.173*sin(t*pi)-.044*abs(s)*sin(t*pi)+(.078-.078*(i%4))*t)
        for s in [-1,1]:
            for j in range(4):
                a0,b = j/4,(j+1)/4
                pts = [blade(a0,0),blade(b,0)]
                if j!=3:
                    pts.append(blade(b,s))
                if j:
                    pts.append(blade(a0,s))
                k.sheet(pts,('leaf','sage','turf')[i%3])
    k.shrub(.782,.457,.04,.163,'blossom')


def _scoops(k):
    # Five bowed vanes on a vertical spindle. Both rims and all ties are
    # part of this rotor; the outer fins never sweep through a masonry pier.
    k.drum((0,0,1.534),.056,.061,.856,10,'tar')
    for z in [1.586,2.316]:
        k.drum((0,0,z-.045),.112,.11,.092,10,'cut')
    for i in range(5):
        angle = tau*i/5+.27
        def arc(t,z):
            a = angle+.528*sin(pi*t)-.169*t
            r = .094+.282*t
            return r*cos(a),r*sin(a),z
        for z in [1.586,2.316]:
            k.beam((0,0,z),arc(1,z),.043,.04,'oak')
        for t in [.023,.983]:
            k.beam(arc(t,1.571),arc(t,2.333),.025,.026,'cut')
        for j in range(6):
            a,b = j/6,(j+1)/6
            for low,high,mat in [(1.586,1.691,'madder'),(1.691,2.316,'linen' if i%2 else 'honey')]:
                k.sheet([arc(a,low),arc(b,low),arc(b,high),arc(a,high)],mat)


def _windcatcher(k):
    x,y = -.162,.237
    start = len(k.verts)
    _wind_house(k)
    _place(k,start,x,y)
    _quern(k)
    _palm(k)
    _meal(k,-.757,-.513,.151,tied=True)
    k.pot(-.813,-.783,.037,.127,.227,'clay')
    k.pot(.773,.105,.037,.132,.237,'jade')
    first = len(k.verts)
    _scoops(k)
    _place(k,first,x,y)
    return first,'MillWindcatcher',(x,y,1.962)


def _cap(k):
    # The cap bears on a ring of individually projected ends of joists.
    for i in range(12):
        a = tau*i/12
        start = len(k.verts)
        k.box((0,-.457,1.212),(.074,.214,.091),'oak')
        if i%2:
            _port(k,0,-.414,1.355,.113,.222)
        _place(k,start,0,0,a)
    k.drum((0,0,1.239),.531,.544,.061,16,'cut')
    k.drum((0,0,1.296),.442,.436,.378,16,'lime')
    k.drum((0,0,1.652),.55,.574,.054,16,'oxblood')
    k.drum((0,0,1.704),.573,.064,.351,16,'terra')
    for i in range(8):
        a = i*pi/4
        k.beam((.57*cos(a),.57*sin(a),1.715),(.057*cos(a),.057*sin(a),2.062),
               .033,.029,'copper' if i%2 else 'clay')
    k.drum((0,0,2.046),.089,.031,.098,9,'gold')
    k.drum((0,0,2.144),.046,0,.085,8,'gold')


def _rotunda(k):
    k.drum((0,0,.037),.649,.626,.204,16,'quarry')
    k.drum((0,0,.238),.603,.432,1.011,16,'lime')
    for z,r in [(.254,.616),(.776,.539),(1.091,.481)]:
        k.drum((0,0,z),r,r-.018,.086,16,'brick')
    # The arch turns toward the west loading steps, not the centre of the rotor.
    start = len(k.verts)
    k.arch((0,-.548,.523),.184,.079,.156,'snow',8,.195)
    k.door(0,-.594,.061,.342,.49)
    for x in [-.217,.217]:
        k.beam((x,-.604,.074),(x,-.536,.537),.086,.147,'chalk')
        k.box((x,-.573,.499),(.118,.167,.058),'snow')
    for i in range(3):
        k.box((0,-.901+.104*i,.066+i*.027),(.505,.129,.058+i*.054),'quarry' if i!=1 else 'chalk')
    _place(k,start,0,0,-.368)
    for angle in [-1.57,-2.63,2.67,1.064,.36]:
        start = len(k.verts)
        _port(k,0,-.482,.879,.132,.205)
        if abs(angle)>2:
            k.window(.031,-.572,.342,.262,.268)
        _place(k,start,0,0,angle)
    _cap(k)
    # A stationary iron bearing stops short of the wind shaft.
    spindle(k,(0,-.486,1.567),.141,.18,'oak','y','cut',12)
    spindle(k,(0,-.649,1.567),.075,.184,'iron','y','gold',10)


def _hoist(k):
    # Sacks pass up the east stair and through the grain hatch.
    for i in range(5):
        k.box((.708,-.297+i*.143,.084+i*.053),(.414,.145,.094+.106*i),'quarry')
        k.box((.708,-.318+i*.143,.132+i*.106),(.44,.149,.034),'chalk')
    k.box((.715,.538,.303),(.409,.416,.534),'brick')
    k.box((.709,.538,.582),(.458,.435,.062),'chalk')
    for u in [.564,.871]:
        k.box((u,.593,1.034),(.063,.074,.891),'oak')
        k.beam((u,.582,1.218),(u,.313,1.47),.042,.047,'cut')
        k.box((u,.583,1.47),(.069,.697,.072),'oak')
    k.box((.714,.312,1.454),(.451,.064,.076),'cut')
    wheel(k,(.72,.316,1.409),.118,.053,8,'tar','cut','x')
    k.beam((.719,.412,1.391),(.719,.412,1.064),.017,.018,'straw')
    _meal(k,.719,.412,.134,.787,True)
    k.cloth((.707,.699,1.526),.479,.449,.038,.091,'wine','cut')


def _petal(k,i):
    # The head and clew pull on different spokes. Scoop the foot, twist
    # the root and push a full belly out of the spoke plane under load.
    base = pi/8+i*pi/4
    def point(r,a,depth):
        return r*cos(base+a),depth,r*sin(base+a)
    def spar(r,a=0):
        return point(r,a,.044*r)
    def fabric(t,u):
        curve = sin(t*pi)
        a = .047+.036*curve+u*(.277+.292*t-.056*curve)
        r = .196+t*(.676-.127*4*u*(1-u))
        pressure = (.172+.012*(i%3))*(.375+.625*t)*curve**1.24*sin(pi*u)**1.134
        depth = .044*r-.017-.009*u*(1-t)-pressure-.025*sin(pi*u)*t
        return point(r,a,depth)
    k.beam(spar(.066),spar(.947),.039,.036,'oak')
    for u in [.236,.893]:
        k.beam(spar(u-.026),spar(u+.026),.056,.054,'cut')
    k.beam(spar(.921),spar(.921,pi/4),.013,.013,'tar')
    k.beam(fabric(1,1),spar(.915,pi/4),.014,.015,'cut')
    k.beam(fabric(1,0),spar(.873),.018,.017,'cut')
    k.beam(fabric(0,1),point(.088,.167,-.084),.018,.016,'oak')
    k.beam(fabric(0,0),spar(.166),.019,.023,'oak')
    # A rear stay, clear of the cloth all the way out to the end knot.
    k.beam(point(.11,.055,.131),spar(.904),.013,.014,'cut')
    radial = [0,.146,.33,.521,.74,.938,1]
    width = [0,.072,.295,.534,.737,.933,1]
    for a,b in zip(radial,radial[1:]):
        for c,d in zip(width,width[1:]):
            mat = 'linen' if i%3 else 'felt'
            if b==1 or c==0 or d==1:
                mat = 'honey' if d!=1 else 'cut'
            k.sheet([fabric(a,c),fabric(b,c),fabric(b,d),fabric(a,d)],mat)


def _wind_fan(k):
    x,y,z = .011,.242,1.567
    start = len(k.verts)
    _rotunda(k)
    _place(k,start,x,y)
    _hoist(k)
    _meal(k,-.617,-.356,.154)
    _meal(k,-.772,-.122,.128,tied=True)
    k.crate(-.73,.158,.037,.26,.236,.223)
    k.pot(-.784,.357,.037,.114,.217,'clay')
    start = len(k.verts)
    _banner(k,.164,-.494,1.179,.286,.438)
    _place(k,start,x,y,-pi/2)
    first = len(k.verts)
    spindle(k,(0,-.017,0),.104,.348,'tar','y','cut',12)
    spindle(k,(0,-.044,0),.163,.086,'oak','y','gold',12)
    spindle(k,(0,.087,0),.14,.065,'oak','y','cut',12)
    spindle(k,(0,-.18,0),.066,.059,'gold','y','iron',9)
    for i in range(8):
        _petal(k,i)
    pivot = x,-.673,z
    for j in range(first,len(k.verts)):
        u,v,w = k.verts[j]
        k.verts[j] = x+u,pivot[1]+v,z+w
    return first,'MillFan',pivot


def build(k,style):
    return _windcatcher(k) if style=='desert_oasis' else _wind_fan(k)
