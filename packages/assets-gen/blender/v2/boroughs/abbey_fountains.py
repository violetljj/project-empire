"""Blue water under an open pointed arcade; an ochre shell above three half-domes."""
from math import cos, pi, sin, tau

from abbey_cloisters import herb, light, rose
from byzantine_med import _cupola
from byzantine_med_water import high_drum
from fortress_relief import standard
from keep_stone import courses, oblong, port, rake, roundel


def _olive(k,x,y,h):
    k.beam((x,y,.033),(x+.033,y+.028,.361*h),.083,.076,'oak')
    for i in range(5):
        a=i*2.4
        u=x+.091*sin(a)
        v=y+.093*cos(a)
        k.beam((x,y,.245*h),(u,v,h*.47),.043,.042,'tar')
        k.drum((u,v,h*.428),.112,.027,h*(.412+.173*sin(a*2.571)),6,'leaf' if i%2 else 'sage')
        k.drum((u,v,h*.286),.029,.112,h*.144,6,'leaf')


def _apse(k,x,y,s):
    """The intersection with the main wall hides the back half of the shell."""
    ring=roundel(x,y,12)
    courses(k,ring,[(.021,.572,None),(.167,.572,'sill'),(.258,.513,'chalk'),
                    (.343,.51,'brick'),(1.112,.496,'snow'),(1.169,.512,'brick'),
                    (1.23,.524,'chalk'),(1.294,.528,'brick'),
                    (1.351,.567,'terra')],top=True)
    a=0. if s>0 else pi if s<0 else pi*.5
    for j in (-1,0,1):
        angle=a+j*tau/6
        c,d=cos(angle),sin(angle)
        light(k,x+.486*c,y+.486*d,.463,.233,.53,'chalk','indigo',(c,d))
    k.dome((x,y,1.348),.553,.422,12,'terra')
    for j in range(0,12,2):
        t=j*tau/12
        def at(i,e):
            m=i*pi/8
            r=.559*cos(m)
            return x+r*cos(t)-e*sin(t),y+r*sin(t)+e*cos(t),1.348+.431*sin(m)
        for i in range(4):
            k.panel([at(i,-.017),at(i,.017),at(i+1,.017),at(i+1,-.017)],'clay')


def conches(k):
    x,y=.019,.136
    shell=oblong(x,y,.796,.754,.137)
    courses(k,shell,[(.019,.132,None),(.18,.129,'sill'),(.291,.042,'chalk'),
                     (.367,.037,'brick'),(1.596,.0,'snow'),(1.679,.022,'brick'),
                     (1.758,.032,'chalk'),(1.803,.062,'brick')],top=True)
    for s in (-1,1):
        _apse(k,x+s*.771,y,s)
        for t in (-1,1):
            u,v=x+.678*s,y+.618*t
            k.box((u,v,1.017),(.237,.266,1.642),'snow')
            k.box((u,v,1.819),(.276,.306,.086),'chalk')
            k.roof((u,v,1.869),.341,.357,.209,'terra','brick',hip=.135)
    _apse(k,x,y+.668,0)
    ring=roundel(x,y,12)
    courses(k,ring,[(1.759,.931,None),(1.882,1.016,'brick'),
                   (2.073,.768,'terra'),(2.131,.781,'chalk')],top=True)
    high_drum(k,x,y,2.106,.753,.697)
    _cupola(k,x,y,2.798,.942,.771,metal='terra',flutes=12,trim='gold')
    # A two-stage projecting portal, kept distinct from the lateral conches.
    k.box((x,-.748,.876),(1.282,.701,1.573),'snow')
    k.box((x,-.774,.19),(1.391,.712,.197),'quarry')
    k.box((x,-.774,1.596),(1.373,.705,.093),'brick')
    k.extrude([(x-.658,-1.146,1.626),(x,-1.146,2.179),(x+.658,-1.146,1.626)],
              (0.,.702,0.),'snow')
    k.roof((x,-.752,1.664),1.53,.909,.547,'terra','brick',axis='y')
    rose(k,x,-1.152,1.831,.178,'brick','wine',lobes=7)
    port(k,x,-1.099,.264,.67,.652,.369,'brick','chalk',wood='tar')
    rake(k,x,-1.442,.734,.343,.218,4,'quarry','chalk')
    for s in (-1,1):
        u=x+s*.557
        k.box((u,-1.132,.942),(.083,.126,1.31),'chalk')
        k.box((u,-1.137,1.448),(.159,.177,.134),'brick')
        standard(k,'byzantine_med',(u,-1.249,1.446),.311,.622)
        herb(k,x+s*1.135,-.755,.027,.203,'blossom')
        standard(k,'byzantine_med',(x+s*1.385,y,1.299),.348,.561,(0.,s))


def _ogive(k,x,y,width):
    """The pointed stone archivolt is pierced. No dark plane closes the walk."""
    r=width*.5
    def arc(i,w,d):
        a=i*pi/10
        return (x+(r-w)*cos(a),y+d,.713+(.496-w)*sin(a)*(1.-.396*abs(cos(a))))
    for i in range(10):
        for s in (-1,1):
            a,b=arc(i,.0,.112*s),arc(i+1,.0,.112*s)
            k.panel([arc(i,.071,.112*s),a,b,arc(i+1,.071,.112*s)][::-s],
                    'plaster' if i not in (0,9) else 'honey')
            a,b=arc(i,.0,.076*s),arc(i+1,.0,.076*s)
            k.panel([b,a,(*a[:2],1.264),(*b[:2],1.264)][::-s],'sand')
        k.panel([arc(i,.071,-.112),arc(i+1,.071,-.112),
                 arc(i+1,.071,.112),arc(i,.071,.112)],'fossil')
        k.panel([arc(i,.0,-.112),arc(i,.0,.112),
                 arc(i+1,.0,.112),arc(i+1,.0,-.112)],'lime')


def _windlight(k,x,y):
    # The small upper room is planted on a stepped sandstone drum. Light passes
    # through it between four thin pillars, above the shadow of the balcony.
    ring=roundel(x,y,8)
    courses(k,ring,[(.019,.466,None),(.281,.461,'stone'),(.567,.363,'sand'),
                    (.641,.375,'lime'),(1.71,.306,'sand'),(1.767,.328,'plaster'),
                    (1.849,.303,'turquoise'),(2.476,.262,'lime'),
                    (2.581,.303,'sand'),(2.701,.402,'plaster'),
                    (2.769,.407,'turquoise'),(2.831,.426,'lime')],top=True)
    for j in range(4):
        a=j*tau/4
        c,d=cos(a),sin(a)
        light(k,x+.276*c,y+.276*d,1.933,.146,.389,'plaster','indigo',(c,d))
        u,v=x+.221*c,y+.221*d
        k.drum((u,v,2.827),.067,.041,.435,7,'plaster')
        k.drum((u,v,3.212),.059,.087,.085,7,'gold')
    k.drum((x,y,3.287),.341,.344,.098,12,'fossil')
    k.dome((x,y,3.376),.329,.351,12,'plaster')
    k.drum((x,y,3.698),.059,.014,.162,8,'gold')
    for j in range(4):
        a=j*tau/4
        p=(x+.232*cos(a),y+.232*sin(a),2.573)
        k.beam(p,(x+.384*cos(a),y+.384*sin(a),2.734),.071,.074,'gold')
    standard(k,'desert_oasis',(x,y-.404,2.756),.327,.654)


def _basin(k,x,y):
    ring=roundel(x,y,12)
    courses(k,ring,[(.098,.359,None),(.241,.358,'sand'),(.287,.381,'lime'),
                   (.287,.303,'plaster'),(.192,.303,'turquoise')])
    k.panel(ring(.308,.224),'turquoise')
    k.drum((x,y,.211),.093,.046,.204,8,'fossil')
    k.drum((x,y,.414),.067,.156,.095,10,'lime')
    k.drum((x,y,.505),.155,.151,.036,10,'turquoise')
    for j in range(4):
        a=j*tau/4+.356
        def point(t,w):
            d=.133+.13*t
            return x+d*cos(a)-w*sin(a), y+d*sin(a)+w*cos(a), .536-.316*t*t
        for i in range(4):
            t,u=i/4,(i+1)/4
            k.sheet([point(t,-.012),point(t,.012),point(u,.012),point(u,-.012)],'porcelain')


def cistern(k):
    x,y=-.349,.416
    k.box((0.,.0,.076),(2.571,2.408,.111),'lime')
    hall=oblong(x,y,.821,.724,.104)
    courses(k,hall,[(.106,.065,None),(.235,.065,'stone'),(.317,.0,'fossil'),
                    (1.538,.0,'sand'),(1.612,.062,'lime'),(1.667,.066,'turquoise'),
                    (1.738,.087,'plaster')],top=True)
    for s in (-1,1):
        light(k,x+s*.491,y-.724,.589,.298,.667,'plaster','bluecloth')
    for j in (-1,0,1):
        light(k,x-.821,y+.387*j,.568,.297,.713,'lime','turquoise',(-1.,0.))
        light(k,x+.418*j,y+.724,.515,.292,.797,'lime','indigo',(0.,1.))
    port(k,x,y-.725,.157,.533,.714,.373,'lime','fossil')
    ring=roundel(x,y,16)
    courses(k,ring,[(1.724,.702,None),(1.839,.631,'lime'),
                    (1.952,.635,'turquoise'),(2.045,.698,'plaster')],top=True)
    _cupola(k,x,y,2.032,.729,.663,metal='plaster',flutes=8,trim='turquoise')
    _windlight(k,.823,.663)
    _basin(k,-.281,-.731)
    for s in (-1,1):
        u=s*1.213
        k.box((u,-.498,.303),(.156,1.184,.391),'sand')
        k.box((u,-.48,.502),(.188,1.224,.073),'fossil')
    for i in (-1,0,1):
        _ogive(k,.794*i,-1.123,.794)
    for i in range(4):
        u=(i-1.5)*.794
        k.box((u,-1.123,.224),(.19,.247,.207),'quarry')
        k.drum((u,-1.123,.301),.081,.064,.391,8,'lime')
        k.box((u,-1.123,.683),(.16,.246,.097),'plaster')
    k.box((0.,-1.119,1.271),(2.61,.355,.086),'turquoise')
    k.box((0.,-1.114,1.349),(2.687,.41,.093),'fossil')
    for i in range(-5,6):
        k.box((i*.231,-1.111,1.401),(.219,.309,.044),'lime' if i%2 else 'plaster')
    for s in (-1,1):
        k.box((s*1.198,-1.123,1.456),(.207,.229,.121),'sand')
        k.drum((s*1.198,-1.123,1.51),.122,.03,.131,8,'turquoise')
    for s in (-1,1):
        standard(k,'desert_oasis',(s*1.154,-1.347,1.303),.293,.585)
    standard(k,'desert_oasis',(x-.964,y,1.708),.408,.665,(0.,-1.))
    _olive(k,.904,-.107,1.289)
