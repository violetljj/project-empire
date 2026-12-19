"""Prow carvings on a stave sanctuary; a brass choir cast in the guild quarter."""
from math import pi

from abbey_cloisters import bell, herb, light, rose
from fortress_relief import standard
from keep_stone import courses, oblong, port, rake
from nordic_viking_keel import keel
from siege_fittings import turn


def _stave_door(k):
    """Two knot-carved jambs, a metal threshold and split plank leaves."""
    y=-1.014
    k.box((0.,y+.098,.714),(.947,.34,.945),'tar')
    for i in range(-3,3):
        k.box(((i+.5)*.106,y-.088,.713),(.096,.032,.856),'cut' if i%2 else 'oak')
    for h in (.462,.919):
        k.box((0.,y-.104,h),(.654,.042,.057),'iron')
    for s in (-1,1):
        x=.413*s
        k.box((x,y-.093,.734),(.116,.148,.913),'oak')
        k.box((x,y-.105,1.113),(.176,.166,.099),'cut')
        k.box((s*.078,y-.134,.703),(.059,.041,.069),'gold')
        for t in (-1,1):
            for j in range(4):
                d=.044*t*(-1)**j
                depth=y-.178-.004*t
                k.beam((x+d,depth,.409+.156*j),(x-d,depth,.566+.156*j),
                       .021,.022,'honey' if t==1 else 'cut')
    rake(k,0.,-1.439,.755,.354,.234,4)
    keel(k,(0.,-.914,1.165),.784,1.23,.387,.093,north=True,beast=.384,tail=False,
         courses=2,boards=4,plain=True)


def _galleries(k):
    # A low covered walk surrounds the central steep roofed volume.
    y=.137
    ring=oblong(0.,y,1.117,.941,.102)
    courses(k,ring,[(.019,.119,None),(.168,.119,'sill'),(.221,.076,'stone'),
                    (.286,.082,'oak')],top=True)
    k.box((0.,y,.802),(1.586,1.531,1.114),'tar')
    for j in range(-2,3):
        light(k,j*.247,y+.767,.429,.158,.466,'cut','amber',(0.,1.))
    for s in (-1,1):
        x=1.098*s
        for j in range(5):
            v=y+(j-2)*.431
            k.box((x,v,.687),(.099,.112,.847),'oak')
            k.box((x,v,.395),(.144,.164,.217),'cut')
            k.box((x,v,.982),(.143,.217,.097),'cut')
            if j<4:
                k.beam((x,v+.199,1.041),(x,v,.868),.044,.048,'reed')
                k.beam((x,v+.221,1.044),(x,v+.431,.868),.044,.047,'reed')
        for j in range(3):
            light(k,.794*s,y+(j-1)*.454,.415,.276,.566,'oak','amber',(s,0.))
        k.box((x,y,.556),(.089,1.749,.064),'tar')
        k.box((x,y,1.072),(.119,2.011,.101),'cut')
        for u in (-.681,.686):
            k.box((u,y+s*.863,.672),(.122,.115,.823),'oak')
        k.box((0.,y+s*.864,1.068),(2.292,.144,.131),'tar')
    k.roof((0.,y,1.129),2.631,2.186,.609,'coal','oak',hip=.518,axis='y')
    for s in (-1,1):
        for j in (-1,0,1):
            v=y+j*.55
            k.beam((s*1.314,v,1.144),(s*.56,v,1.496),.037,.036,'tar')
        standard(k,'nordic_viking',(s*.86,-.862,1.104),.331,.617)


def stave(k):
    y=.137
    _galleries(k)
    _stave_door(k)
    k.box((0.,y,1.698),(1.386,1.417,.931),'tar')
    for s in (-1,1):
        for j in range(-2,3):
            for p,q in ((.697*s,.271*j),(.275*j,.714*s)):
                k.box((p,y+q,1.752),(.085,.083+.002*j,.747),'oak')
        for t in (-1,1):
            k.box((.678*s,y+.69*t,1.794),(.129,.129,.742),'cut')
        k.box((.707*s,y,2.106),(.182,1.593,.178),'oak')
        k.box((0.,y+.739*s,2.112),(1.509,.154,.133),'cut')
        for t in (-1,1):
            k.beam((s*.637,y+t*.442,2.062),(s*1.014,y+t*.442,2.161),.073,.071,'oak')
        standard(k,'nordic_viking',(.82*s,y,2.121),.401,.504,(0.,s))
    k.roof((0.,y,2.173),2.068,1.916,.549,'moss_tile','oak',hip=.616,axis='y')
    # Receding tiers converge on one slender, interlaced ridge.
    k.box((0.,y,2.681),(.849,1.056,.476),'tar')
    for s in (-1,1):
        for t in (-1,1):
            k.box((s*.423,y+t*.495,2.724),(.096,.104,.421),'cut')
            k.beam((s*.417,y+t*.386,2.772),(s*.742,y+t*.386,2.933),.066,.061,'cut')
        for j in (-1,0,1):
            k.box((s*.431,y+.228*j,2.774),(.037,.074,.262),'oak')
        k.box((0.,y+.551*s,2.877),(.987,.171,.11),'cut')
        k.box((0.,y+.541*s,2.975),(.798,.125,.153),'tar')
    keel(k,(0.,y,2.936),1.646,1.538,.529,.082,north=True,beast=.643,tail=True,
         courses=3,boards=6,plain=True)
    for s in (-1,1):
        herb(k,s*1.128,-1.091,.023,.221,'herb')


def _chimes(k,x,y,z):
    """Seven unequal tubes with heavy bells at either end of the headstock."""
    k.box((x,y,z),(1.412,.217,.107),'iron')
    for i in range(-3,4):
        u=x+i*.156
        bottom=z-.926+.114*abs(i)
        top=z-.158
        k.drum((u,y,bottom),.061,.058,top-bottom,8,'gold' if i%2 else 'cut')
        k.drum((u,y,bottom-.039),.067,.063,.073,8,'copper')
        k.drum((u,y,top-.034),.069,.066,.067,8,'iron')
        k.beam((u,y,top+.016),(u,y,z),.027,.03,'gold')
        k.box((u,y-.061,bottom+.083),(.059,.011,.035),'shade')
    for s in (-1,1):
        u=x+s*.755
        k.box((u,y,z-.121),(.219,.231,.176),'cut')
        bell(k,u,y,z-.172,.126,'copper','gold')


def _aisle(k,s):
    x=.936*s
    k.box((x,.165,.858),(.631,1.936,1.468),'brick')
    k.box((x,.165,.223),(.782,2.074,.387),'stone')
    k.box((x,.165,.448),(.749,2.042,.111),'quarry')
    k.box((x,.165,1.552),(.681,2.022,.133),'iron')
    k.box((x,.165,1.643),(.719,2.099,.082),'cut')
    for j in (-1,0,1):
        light(k,s*1.253,.165+.617*j,.618,.334,.776,'quarry','amber',(s,0.),bars=2)
    for j in range(4):
        v=.165+.617*(j-1.5)
        k.box((s*1.279,v,.936),(.161,.129,1.094),'stone')
        k.box((s*1.281,v,1.401),(.186,.172,.189),'iron')
        k.beam((s*1.302,v,1.28),(s*1.121,v,1.675),.084,.067,'copper')
    k.roof((x,.165,1.719),.898,2.227,.349,'slate','iron',hip=.228,axis='y')
    for t in (-1,1):
        k.box((x,.165+.881*t,2.034),(.065,.089,.188),'gold')
    light(k,x,1.133,.59,.327,.808,'quarry','indigo',(0.,1.))
    k.box((x,-.844,1.181),(.446,.147,.66),'stone')
    standard(k,'ironforge_guild',(x,-.983,1.481),.416,.718)


def carillon(k):
    shell=oblong(0.,.051,.69,.992,.083)
    courses(k,shell,[(.017,.116,None),(.222,.116,'sill'),(.367,.077,'stone'),
                     (.435,.076,'quarry'),(.473,.0,'iron'),(2.011,.0,'brick'),
                     (2.103,.064,'quarry'),(2.171,.071,'cut')],top=True)
    port(k,0.,-.944,.239,.721,.763,.442,'quarry','cut',wood='tar')
    rake(k,0.,-1.438,.84,.493,.193,4)
    rose(k,0.,-.948,1.811,.226,'iron','copper')
    start=len(k.verts)
    rose(k,0.,0.,1.509,.375,'stone','amber')
    turn(k,start,0.,1.059,pi)
    for s in (-1,1):
        _aisle(k,s)
        k.box((s*.592,-.938,1.192),(.157,.133,1.733),'stone')
        for j in range(3):
            k.box((s*.589,-.966,.561+.671*j),(.182,.164,.085),'iron')
        for t in (-1,1):
            k.box((s*.619,.06+t*.773,2.611),(.185,.193,.999),'brick')
            k.box((s*.615,.06+t*.771,2.973),(.216,.215,.17),'stone')
        k.box((s*.631,.076,3.118),(.23,1.878,.163),'iron')
        for j in range(4):
            v=.071+(j-1.5)*.332
            k.box((s*.634,v,2.653),(.099,.083,.949),'copper')
        k.beam((s*1.226,.068,1.799),(s*.633,.068,2.528),.131,.128,'stone',True)
        k.box((s*1.203,.068,1.747),(.238,.235,.284),'stone')
        k.box((s*.911,.071,2.212),(.122,.176,.132),'gold')
        herb(k,s*1.078,-1.123,.023,.187,'blossom')
    k.box((0.,.369,2.658),(1.13,.765,1.152),'shade')
    for s in (-1,1):
        k.box((s*.337,.778,2.631),(.135,.081,.963),'oak')
    k.box((0.,.772,2.731),(1.223,.094,.082),'cut')
    for j in range(-2,3):
        light(k,j*.187,.754,2.269,.148,.591,'copper','amber',(0.,1.))
    for s in (-1,1):
        light(k,s*.461,1.049,.775,.189,.493,'quarry','indigo',(0.,1.))
    _chimes(k,0.,-.671,3.105)
    k.box((0.,.074,3.223),(1.425,1.798,.114),'cut')
    k.roof((0.,.079,3.295),1.881,2.051,.571,'coal','iron',hip=.275,axis='y')
    k.box((0.,-.743,3.292),(1.521,.241,.117),'copper')
    for j in range(-3,4):
        k.box((j*.194,-.819,3.318),(.07,.149,.134),'gold')
