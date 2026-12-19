"""Setting-out yards: interlocking brackets at full size and an eagle in the rough."""
from math import pi

from bastion_standards import standard
from east_asia_roofs import lamp, post, screen, tiles
from guild_bench import bench, dividers, mallet, pin
from meso_sun_stone import agave, coping, pier, stairs, taper
from siege_fittings import stack, turn


def _bay(k):
    # The trestle is temporary; an exposed corner assembly teaches how the
    # purlin ends are carried. Leave the right-hand rolls of tile off entirely.
    for x in (-.678,.724):
        post(k,x,-.68,.027,1.18,.144)
        k.box((x,-.68,1.206),(.221,.217,.132),'cut')
        for j in range(3):
            length=.329+j*.126
            h=1.307+j*.153
            k.box((x,-.68,h),(length,.11,.093),'oxblood')
            k.box((x,-.68,h+.087),(.127,length+.041,.086),'oak')
            for s in (-1,1):
                k.box((x+s*(length-.084)*.5,-.68,h+.077),(.089,.148,.089),'cut')
                k.box((x,-.68+s*length*.394,h+.169),(.143,.101,.084),'cut')
        k.beam((x,-.679,.739),(x*.442,-.679,1.216),.08,.096,'cut')
        k.box((x,-.681,1.782),(.126,.916,.099),'tar')
    k.box((.006,-.681,1.195),(1.832,.142,.148),'oxblood')
    for y in (-.936,-.399):
        k.box((.014,y,1.81),(2.223,.094,.135),'cut')
    for i in range(10):
        u=-1.045+i*.232
        k.beam((u,-1.163,1.791),(u,-.213,1.987),.087,.107,'oak')
        k.box((u,-1.158,1.793),(.109,.093,.128),'gold' if i%3==0 else 'cut')
    for i in range(4):
        a,b=-1.151+i*.231,-.925+i*.231
        k.extrude([(a,-1.197,1.824),(b,-1.197,1.824),(b,-.189,2.049),(a,-.189,2.049)],
                  (0.,0.,.043),'slate')
        k.beam((a,-1.193,1.871),(a,-.193,2.086),.046,.052,'coal')
    dividers(k,.121,-.769,1.242,.474)
    k.box((-.658,-.762,1.237),(.438,.106,.103),'tar')
    standard(k,'east_asia',(-.656,-.899,1.232),.386,.512)


def joinery(k):
    for x in (-1.058,1.058):
        for y in (.186,1.201):
            post(k,x,y,.022,1.798,.133,ornate=y<.4)
        k.box((x,.698,.929),(.132,1.115,1.716),'plaster')
        k.box((x,.696,.214),(.221,1.146,.381),'stone')
        screen(k,x+.057*(1 if x>0 else -1),.707,.604,.93,.723,
               side=1 if x>0 else -1,wood='oxblood')
        k.box((x,.681,1.681),(.137,1.305,.193),'oak')
    k.box((0.,1.176,.94),(2.058,.137,1.77),'plaster')
    k.box((0.,1.166,.184),(2.163,.234,.316),'sill')
    for y in (.178,1.197):
        k.box((0.,y,1.728),(2.471,.158,.189),'oxblood')
    for s in (-1,1):
        start=len(k.verts)
        screen(k,0.,0.,.54,.715,.863)
        turn(k,start,s*.517,1.247,pi)
        lamp(k,s*.869,.071,1.684,.353)
        k.box((s*.417,1.081,.893),(.118,.21,1.694),'oxblood')
    k.door(.014,1.063,.029,.633,1.164)
    tiles(k,(0.,.682,1.814),2.781,1.503,.562,.151,'slate',detail=1,gilt=True)
    standard(k,'east_asia',(-1.24,.719,1.684),.497,.771,(0.,-1.))
    _bay(k)
    bench(k,.123,-.898,.79,.411,.393)
    # Sample tenons and a partially fitted timber under the open side.
    for s in (-1,1):
        k.box((-.332,.097+s*.186,.129),(.773,.116,.212),'tar')
    for i in range(4):
        k.box((-.69+i*.175,.041,.271),(.136,.701,.109),'cut')
    for i in range(3):
        k.box((-.558+i*.201,.122,.386),(.132,.747,.126),'oak')
    k.box((1.163,-.373,.311),(.406,.112,.156),'oak')
    for u in (1.035,1.16,1.285):
        k.beam((u,-.363,.3),(u,-.009,1.044),.064,.069,'cut')
        k.box((u,-.009,1.011),(.071,.083,.086),'oxblood')
    stack(k,1.164,-.562,1.263)
    k.crate(-1.148,-.601,.021,.394,.491,.383)
    # Ridge sections still waiting to be fitted above the exposed rafters.
    for j in range(3):
        for s in (-1,1):
            p=(-1.146,-.762+.009*j,.473+j*.061)
            q=(-1.146+(.15-.008*j)*s,p[1],.396+j*.061)
            k.extrude([p,q,(q[0],-.44-.008*j,q[2]),(-1.146,-.44-.008*j,p[2])][::s],
                      (0.,0.,.064),'slate' if j%2 else 'coal')
    for v in (-.696,-.511):
        k.box((-1.145,v,.649),(.08,.031,.038),'reed')
        for s in (-1,1):
            k.beam((-1.145,v,.656),(-1.146+s*.15,v,.573),.024,.026,'reed')
            k.beam((-1.146+s*.15,v,.573),(-1.146+s*.15,v,.306),.021,.024,'reed')


def _eagle(k):
    # Block out the head as on a carving bench: eye recesses, stepped brow,
    # weathered cap and downward hooked beak, never a texture on a plain cube.
    taper(k,0.,0.,.182,.959,.831,.436,'sill',.042,.083)
    taper(k,0.,0.,.591,.907,.79,.603,'lime',.027,.139)
    taper(k,0.,0.,1.173,.939,.792,.242,'chalk',.069,.094)
    taper(k,0.,0.,1.402,.751,.744,.107,'jade',.011,.091)
    taper(k,0.,0.,1.504,.539,.57,.142,'fossil',.032,.096)
    for s in (-1,1):
        k.box((s*.271,-.348,.945),(.235,.105,.301),'sill')
        pin(k,s*.224,-.429,.969,.131,.107,'chalk',10)
        pin(k,s*.229,-.481,.963,.079,.069,'jade',10)
        pin(k,s*.229,-.512,.963,.044,.05,'shade')
        k.beam((s*.034,-.408,1.039),(s*.42,-.331,1.238),.192,.148,'sand')
        k.box((s*.34,-.364,1.224),(.161,.138,.119),'fossil')
        for i in range(3):
            k.beam((s*.411,-.21+i*.145,1.042),(s*.47,.002+i*.149,.491+.082*i),
                   .104,.151,'jade' if not i%2 else 'lime')
        k.box((s*.241,-.409,.711),(.204,.062,.118),'chalk')
    k.extrude([(-.116,v,z) for v,z in [(-.624,.788),(-.469,.606),(-.278,.836),
                (-.293,1.11),(-.457,1.042),(-.603,.937)]],(.232,0.,0.),'sand')
    k.box((0.,-.387,1.216),(.196,.139,.173),'gold')
    # Five feather sockets under the beak. One still shows the white chalk ground.
    for i in range(-2,3):
        u=i*.141
        h=.286+abs(i)*.039
        k.extrude([(u-.067,-.365,.632),(u-.057,-.365,h+.068),(u,-.365,h),
                   (u+.057,-.365,h+.068),(u+.067,-.365,.632)],
                  (0.,-.071,0.),'jade' if i%2 else 'chalk' if i==2 else 'sand')
    k.box((0.,-.408,.634),(.755,.079,.061),'gold')
    # Rough side under the artist's rule; chamfer lines are still unfaced.
    for i in range(3):
        k.box((0.,.385,.729+i*.133),(.598,.038,.047),'chalk')


def lapidary(k):
    taper(k,0.,.709,.023,2.722,1.408,.227,'sill',.054,.082)
    taper(k,0.,.701,.249,2.656,1.356,.193,'lime')
    coping(k,0.,.078,.426,2.657,.215,.091,10)
    stairs(k,-.782,-.736,.021,.696,.794,.479,6,.119)
    for x in (-1.071,-.232,1.071):
        for y in (.247,1.133):
            pier(k,x,y,.415,1.184,.206)
    k.box((-.013,1.202,1.024),(2.274,.133,1.217),'lime')
    for z in (.742,1.319):
        k.box((0.,1.267,z),(2.382,.086,.086),'jade')
    taper(k,0.,.688,1.597,2.534,1.26,.167,'lime',-.087)
    taper(k,0.,.686,1.748,2.809,1.4,.059,'jade',.009)
    coping(k,0.,.688,1.803,2.741,1.37,.121,11)
    for x in (-1.093,-.562,.0,.562,1.093):
        k.box((x,1.286,1.021),(.145,.111,1.26),'chalk')
        for z in (.731,1.301):
            k.box((x,1.288,z),(.172,.153,.111),'jade')
    # Reserve dressed plinth blocks on the roof for the next two figures.
    for x in (-.831,.733):
        taper(k,x,.77,1.9,.798,.903,.231,'fossil',.039,.053)
        taper(k,x,.759,2.129,.654,.784,.158,'chalk',.025,.026)
        k.box((x,.702,2.033),(.752,.851,.042),'sand')
        k.box((x,.747,2.278),(.636,.787,.076),'jade')
        k.box((x,.799,2.341),(.391,.531,.109),'chalk')
        for s in (-1,1):
            k.box((x+.251*s,.359,2.159),(.095,.078,.229),'sand')
        pin(k,x,.345,2.147,.123,.061,'gold',8)
        pin(k,x,.306,2.147,.069,.043,'sill',8)
    dividers(k,-.689,.018,1.781,.581)
    standard(k,'meso_sun',(-1.385,.577,1.721),.471,.846,(0.,-1.))
    standard(k,'meso_sun',(1.032,-.042,1.732),.447,.651)
    for x in (.086,.742):
        k.box((x,-.591,.136),(.19,1.121,.212),'tar')
    start=len(k.verts)
    _eagle(k)
    turn(k,start,.327,-.661,-.288)
    bench(k,-.725,-1.042,.823,.358,.386)
    # A trestle props up the unfinished back as the front is dressed.
    for x in (.069,.663):
        k.beam((x,-.354,.189),(x,-.242,1.502),.076,.101,'oak')
        k.beam((x,.031,.087),(x,-.306,.986),.074,.087,'cut')
    k.box((.374,-.239,1.471),(.816,.103,.116),'tar')
    k.box((1.099,-.6,.256),(.312,.538,.451),'quarry')
    mallet(k,1.099,-.607,.478)
    for i,(x,y) in enumerate([(.759,-1.236),(.948,-1.098),(.967,-1.264),(.39,-1.263)]):
        a=.067-.007*i
        k.extrude([(x-a,y-a,.026),(x+a,y,.026),(x-.014,y+a,.026)],
                  (.009,.019,.076-.008*i),'chalk' if i%2 else 'fossil')
    agave(k,-1.288,-.59,.027,.152)
