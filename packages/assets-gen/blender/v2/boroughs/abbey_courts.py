"""A stepped wall of three bells and a two-storey felt lookout over the quiet ger."""
from math import cos, sin, tau

from abbey_cloisters import bell, herb, light, rose
from byzantine_med import _walk
from fortress_relief import standard
from keep_stone import courses, oblong, port, rake
from steppe_nomad import _lodge


def _bellwall(k,x,y):
    """Two lower arches, one high opening. The bell yokes span real voids."""
    k.box((x,y,2.403),(1.214,.331,.152),'stone')
    k.box((x,y,2.497),(1.324,.364,.078),'chalk')
    for z,spring,top,n,r in [(2.53,2.873,3.172,2,.147),(3.21,3.496,3.754,1,.119)]:
        span=.564 if n==2 else .511
        edges=[x+(j-.5*n)*span for j in range(n+1)]
        _walk(k,edges,y,z,spring,top,.066,.259,small=True)
        for u in edges:
            k.box((u,y,z+.041),(.159,.309,.101),'quarry')
        for j in range(n):
            u=.5*(edges[j]+edges[j+1])
            k.box((u,y-.016,spring+.024),(span,.104,.063),'tar')
            bell(k,u,y-.037,spring+.015,r)
    for s in (-1,1):
        k.box((x+s*.507,y,3.238),(.329,.381,.071),'slate')
        k.drum((x+s*.543,y,3.269),.062,.026,.141,7,'quarry')
    k.box((x,y,3.785),(.727,.381,.063),'tar')
    k.box((x,y,3.873),(.056,.237,.155),'oak')
    k.roof((x,y,3.801),.914,.545,.161,'slate','tar',hip=.089,axis='y')


def _herbwalk(k):
    """A slate lean-to and its low herb bed leave the bell wall dominant."""
    x,y=.846,.423
    k.box((x,y,.118),(.995,1.743,.184),'stone')
    k.box((x,y,.221),(1.014,1.769,.072),'quarry')
    for i in range(4):
        v=y+.526*(i-1.5)
        k.box((1.248,v,.321),(.167,.156,.147),'quarry')
        k.box((1.248,v,.769),(.087,.099,.77),'oak')
        k.box((1.248,v,1.108),(.176,.143,.125),'cut')
        k.beam((1.253,v,.881),(.966,v,1.273),.053,.06,'tar')
        k.beam((.363,v,1.471),(1.386,v,1.143),.059,.071,'oak')
    k.box((1.246,y,1.144),(.126,1.749,.083),'tar')
    k.extrude([(.339,-.485,1.474),(1.384,-.485,1.15),
               (1.384,1.351,1.15),(.339,1.351,1.474)],(0.,0.,.056),'slate')
    k.box((.91,-.779,.137),(.816,.545,.21),'stone')
    k.box((.91,-.779,.263),(.892,.624,.075),'chalk')
    k.box((.91,-.779,.306),(.761,.496,.023),'loam')
    for i in range(3):
        herb(k,.648+.249*i,-.75+.069*sin(i*3.74),.302,.184,'herb' if i%2 else 'blossom')


def peal(k):
    x,y=-.392,.153
    frame=oblong(x,y,.742,1.016,.061)
    courses(k,frame,[(.014,.119,None),(.149,.119,'sill'),(.341,.08,'stone'),
                     (.409,.081,'quarry'),(.478,.0,'lime'),(1.77,.0,'stone'),
                     (1.848,.037,'chalk'),(1.909,.069,'quarry')],top=True)
    for s in (-1,1):
        u=x+s*.736
        for j in range(3):
            v=y+(j-1)*.602
            light(k,u+s*.006,v,.724,.362,.879,'chalk','bluecloth',(s,0.),bars=2)
        for j in range(4):
            v=y+(j-1.5)*.595
            k.box((u,v,.897),(.269,.156,1.622),'stone')
            k.box((u,v,.445),(.307,.191,.101),'quarry')
            k.box((u,v,1.636),(.287,.198,.128),'chalk')
    k.extrude([(x-.742,-.851,1.875),(x,-.851,2.705),(x+.742,-.851,1.875)],
              (0,2.008,0),'lime')
    k.roof((x,.218,1.932),1.742,2.227,.854,'slate','tar',hip=.113,axis='y')
    for s in (-1,1):
        k.box((x+s*.575,-.896,1.358),(.191,.212,1.898),'quarry')
        k.box((x+s*.575,-.874,2.318),(.239,.327,.163),'chalk')
    k.box((x,-.841,2.084),(1.029,.244,.619),'lime')
    _bellwall(k,x,-.841)
    port(k,x,-.864,.309,.672,.684,.41,'quarry','chalk',wood='oak')
    rake(k,x,-1.407,.78,.529,.265,4)
    rose(k,x,-.968,1.978,.279)
    light(k,x,1.157,2.013,.309,.384,'quarry','indigo',(0.,1.))
    for i in (-1,0,1):
        light(k,x+i*.356,1.169,.757,.281,.671 if i else .879,'quarry','indigo',(0.,1.))
    for s in (-1,1):
        k.box((x+s*.603,1.191,1.031),(.129,.155,1.511),'quarry')
        k.box((x+s*.603,1.197,1.718),(.17,.163,.124),'chalk')
    _herbwalk(k)
    standard(k,'west_europe',(x-.575,-1.083,1.985),.374,.696)
    k.box((-1.213,.148,1.798),(.221,.552,.071),'tar')
    standard(k,'west_europe',(-1.34,.148,1.79),.463,.833,(0.,-1.))


def _feltcap(k,x,y,z,r,h,cap):
    def ring(t):
        w=.064+r*(1.-t)
        return [(x+u*w,y+v*w,z+h*t*(.54+.46*t)+.096*abs(u*v)*(1.-t))
                for u,v in ((-1,-1),(0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0))]
    low=ring(0.)
    lip=[(u,v,p-.076) for u,v,p in low]
    k.join([(x+.57*(u-x),y+.57*(v-y),z-.061) for u,v,p in low],lip,'cut')
    k.join(lip,low,'tar')
    for t,mat in [(.152,cap),(.229,'honey'),(.586,'felt'),(1.,'linen')]:
        high=ring(t)
        k.join(low,high,mat)
        low=high
    k.panel(low,'gold')
    k.drum((x,y,z+h-.008),.086,.029,.137,8,'cut')
    for j in range(0,8,2):
        for a,b in [(0.,.229),(.229,.586),(.586,1.)]:
            k.beam(ring(a)[j],ring(b)[j],.032+.003*a,.032,'cut')


def _loft(k,x,y):
    """Narrow square timber galleries rise behind the round gathering place."""
    for s in (-1,1):
        for t in (-1,1):
            u,v=x+s*.387,y+t*.348
            k.box((u,v,.136),(.172,.182,.213),'sill')
            k.beam((u,v,.22),(x+s*.349,y+t*.307,2.298),.11,.127,'tar')
            k.beam((x+s*.373,v,.974),(x+s*.061,v,1.604),.072,.067,'cut')
            k.beam((u,y+t*.323,1.003),(u,y+t*.077,1.607),.082,.07,'oak')
    k.box((x,y,1.631),(1.059,.922,.123),'tar')
    k.box((x,y,1.967),(.691,.61,.612),'oxblood')
    for s in (-1,1):
        for t in range(-2,3):
            k.box((x+t*.214,y+s*.418,1.847),(.044,.044,.317),'cut')
            k.box((x+s*.478,y+t*.182,1.847),(.046,.044,.317),'cut')
        k.box((x,y+s*.418,2.009),(.984,.071,.062),'oak')
        k.box((x+s*.478,y,2.005),(.076,.835,.083),'oak')
    k.box((x,y,2.299),(1.198,1.112,.117),'tar')
    k.box((x,y,2.383),(1.064,1.031,.125),'oak')
    k.roof((x,y,2.355),1.267,1.236,.251,'felt','cut',hip=.472,sweep=.072)
    k.box((x,y,2.803),(.739,.733,.727),'felt')
    for s in (-1,1):
        for t in (-1,1):
            k.box((x+s*.361,y+t*.365,2.828),(.092,.096,.826),'oak')
        for u in (-.118,.118):
            k.box((x+.377*s,y+u,2.942),(.034,.158,.336),'shade')
            k.box((x+u,y+.375*s,2.941),(.172,.027,.334),'shade')
    for h,w,m in [(2.707,.892,'madder'),(3.149,.883,'cut'),(3.213,.965,'tar')]:
        k.box((x,y,h),(w,w-.02,.079),m)
    _feltcap(k,x,y,3.248,.571,.621,'madder')
    standard(k,'steppe_nomad',(x-.469,y,3.137),.369,.623,(0.,-1.))
    standard(k,'steppe_nomad',(x,y-.484,3.141),.369,.636)


def _drum(k,x,y,z):
    """A hide drum, actually suspended between two forked trestles."""
    for s in (-1,1):
        for t in (-1,1):
            k.beam((x+s*.411,y+t*.167,.017),(x+s*.396,y+t*.021,1.431),
                   .058,.067,'oak')
        k.beam((x+s*.189,y,z+.204),(x+s*.256,y,1.377),.027,.031,'reed')
    k.box((x,y,1.369),(1.002,.099,.109),'tar')
    def ring(r,d):
        return [(x+r*cos(i*tau/16),y-d,z+r*sin(i*tau/16)) for i in range(16)]
    prev=ring(.29,-.181)
    k.panel(prev[::-1],'linen')
    for r,d,m in [(.344,-.137,'gold'),(.363,0.,'madder'),
                  (.336,.134,'madder'),(.314,.174,'gold'),(.282,.181,'cut')]:
        loop=ring(r,d)
        k.join(prev,loop,m)
        prev=loop
    k.panel(prev,'felt')
    for i in range(12):
        a=i*tau/12
        k.box((x+.301*cos(a),y-.179,z+.301*sin(a)),(.026,.028,.027),'iron')
    k.beam((x-.337,y-.189,.028),(x-.151,y-.216,.774),.04,.04,'cut')
    k.box((x-.157,y-.217,.782),(.077,.089,.087),'oak')


def winter(k):
    x,y=-.224,-.075
    k.drum((x,y,.02),1.032,1.021,.129,16,'sill')
    k.drum((x,y,.142),1.025,.989,.054,16,'tar')
    _lodge(k,x,y,.187,.972,1.137,.604,'bluecloth',.223)
    _loft(k,-.254,.761)
    _drum(k,.916,-.773,.747)
    rake(k,x,-1.429,.801,.427,.151,3,'cut','oak')
    for s in (-1,1):
        v=x+s*.449
        k.box((v,-.961,.752),(.088,.101,1.116),'cut')
        k.box((v,-.96,1.227),(.132,.149,.134),'gold')
    k.box((x,-1.023,1.296),(1.089,.116,.104),'tar')
    for s in (-1,1):
        # A wind-combed row of silk knots runs to its own grommet on each post.
        start,stop=-.254+s*.522,1.294*s
        far=-.679 if s<0 else .174
        def pt(t,d=.0):
            return (start+(stop-start)*t,.273+(far-.273)*t,
                    2.421-1.423*t-.486*t*(1.-t)-d)
        k.box((stop,far,.541),(.072,.077,1.031),'oak')
        k.drum((stop,far,1.053),.047,.041,.063,6,'gold')
        for j in range(6):
            a,b=j/6,(j+1)/6
            k.beam(pt(a),pt(b),.017+.004*a,.019,'cut')
            k.sheet([pt(a),pt(b-.036),pt(b-.043,.17),pt(a,.221)],
                    ('madder','linen','team','honey')[j%4])
    standard(k,'steppe_nomad',(x-.588,-.958,1.185),.374,.687)
    herb(k,-1.013,-1.032,.021,.209,'herb')
