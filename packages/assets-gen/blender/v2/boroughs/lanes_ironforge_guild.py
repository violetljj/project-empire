"""The dye stairs and the copper walks, two households growing into shops."""
from math import cos, pi, sin, tau

from guild_bench import bench, pin
from ironforge_guild_works import entry, flue, lamp, pennant
from ironforge_lane_frames import bay, lean, room, shutters
from siege_fittings import axle, turn
from smith_tools import turn as vessel


def gambrel(k,x,y,z,w,d,rise,*,steps=0,transverse=False):
    """Warm fired tiles folded over two pitches. The crow steps cap the fire wall."""
    start = len(k.verts)
    if transverse:
        w,d = d,w
    a,b = .5*w,.5*d
    def pt(s,t,v):
        u,h = ((1.,0.),(.632,.703),(0.,1.))[t]
        return s*u*a,v,z+rise*h
    for s in (-1,1):
        for i in (0,1):
            sheet = [pt(s,i,-b),pt(s,i,b),pt(s,i+1,b),pt(s,i+1,-b)]
            k.extrude(sheet[::s],(0,0,.047),'umber_tile' if not i else 'terra')
            for j in range(6):
                v = (j/5-.5)*(d-.073)
                u,h,l = pt(s,i,v)
                t,_,r = pt(s,i+1,v)
                k.beam((u,h,l+.04),(t,h,r+.04),.023,.031,'oxblood')
            u,_,h = pt(s,i,0.)
            k.box((u,0,h+.022),(.063,d+.059,.059),'tar' if not i else 'clay')
        v = s*(b-.054)
        profile = [pt(-1,0,v),pt(1,0,v),pt(1,1,v),pt(1,2,v),pt(-1,1,v)]
        k.extrude(profile,(0,-.071,0),'plaster')
        k.box((0,v-.037,z),(w,.117,.083),'tar')
        for l in (-1,1):
            for i in (0,1):
                k.beam(pt(l,i,v-.034),pt(l,i+1,v-.034),.117,.064,'oak')
        k.box((0,v-.034,z+.47*rise),(.07,.118,rise),'oak')
        k.box((0,v-.034,z+.52*rise),(1.454*a,.108,.045),'oak')
    k.box((0,0,z+rise+.037),(.101,d+.083,.073),'clay')
    if steps:
        # The parapet stands *proud* of the tiles, not stripes painted over them.
        span = (w-.056)/(2*steps+1)
        for i in range(-steps,steps+1):
            t = abs(i)/(steps+.5)
            h = rise*(1.-.46*t-1.21*max(0.,t-.576))+.134
            u = i*span
            k.box((u,-b-.051,z+h*.5-.032),(span,.126,h+.073),'brick')
            k.box((u,-b-.055,z+h+.013),(span+.023,.171,.057),'quarry')
        k.box((0,-b-.102,z-.019),(w+.037,.089,.096),'sill')
        pin(k,0,-b-.122,z+rise*.518,.247*rise,.061,'tar',10)
        pin(k,0,-b-.163,z+rise*.518,.171*rise,.044,'amber',10)
        for i in (-1,1):
            k.beam((-.13*rise,-b-.19,z+rise*(.518+i*.13)),
                   (.13*rise,-b-.19,z+rise*(.518-i*.13)),.026,.025,'oak')
    turn(k,start,x,y,pi/2 if transverse else 0.)


def web(k,x,y,z,w,h,colour):
    """Weighted selvedge, dyed chevrons and an undyed fringe on a loosened bolt."""
    axle(k,x,y,z,w+.069,.039,'oak')
    def pt(i,t):
        u=i/8
        bend = sin(tau*u+.6)
        zag = (.038 if i%2 else 0.) if .58<t<.91 else 0.
        return (x+(u-.5)*w+.026*t, y-.042-.05*t+.042*bend*t, z-t*h+zag+.019*t*bend)
    for i in range(8):
        for a,b,m in ((0.,.623,colour),(.623,.711,'honey'),(.711,.842,colour),
                      (.842,.944,'linen'),(.944,1.,colour)):
            k.sheet([pt(i,a),pt(i,b),pt(i+1,b),pt(i+1,a)],m)
        if i%2:
            u,v,l = pt(i,1.)
            k.beam((u,v,l),(u+.017,v,l-.062),.016,.019,'reed')


def vat(k,x,y,r,colour):
    vessel(k,x,y,[(h*r+.026,t*r,m) for h,t,m in (
        (0.,.83,'oak'),(.32,.874,'oak'),(.481,.923,'iron'),(1.205,.98,'cut'),
        (1.354,1.,'iron'),(1.376,.86,'cut'),(1.173,.86,'tar'),(1.17,.849,colour))],10)
    for j in range(3):
        u = x+(j-1)*r*.408
        k.beam((u-r*.159,y-r*.264,1.185*r+.024),(u+r*.16,y+r*.217,1.23*r+.03),
               .326*r,.297*r,colour,True)
    k.beam((x,y,r),(x+.504*r,y+.635*r,2.41*r),.029,.034,'oak')


def madder(k):
    """Open ground for the first pair of dye vats; a low ridge runs across the lane."""
    room(k,.048,.318,1.341,.862,.866,'plaster',sill=.285)
    gambrel(k,.052,.316,.841,1.589,1.112,.463,transverse=True)
    flue(k,.432,.424,.817,1.535,.213)
    entry(k,.209,-.169,.372,.619)
    bay(k,.728,.332,.372,.353,.253,angle=pi/2,depth=.126)
    shutters(k,-.633,.303,.351,.373,.266,-pi/2)
    shutters(k,.104,.764,.343,.427,.287,pi)
    for x in (-.824,-.092):
        k.beam((x,-.268,.024),(x,-.269,.969),.066,.063,'tar')
        k.beam((x,-.173,.329),(x,-.266,.813),.057,.066,'oak')
        k.box((x,-.268,.086),(.112,.146,.129),'sill')
    axle(k,-.461,-.271,.889,.841,.044,'cut')
    web(k,-.621,-.283,.878,.284,.504,'madder')
    web(k,-.296,-.283,.878,.251,.378,'indigo')
    vat(k,-.594,-.644,.246,'wine')
    vat(k,-.153,-.633,.161,'indigo')
    k.crate(.623,-.426,.026,.344,.304,.256)
    for i in range(3):
        pin(k,.541+i*.084,-.434,.335,.051,.318,'straw' if i==1 else 'madder')
    pennant(k,.547,-.239,.814,.209,.293)


def indigo(k):
    """Narrow brick shop and two high runners for stretching lengths of wool."""
    room(k,-.236,.183,.994,1.116,1.132,'plaster',sill=.29)
    gambrel(k,-.246,.174,1.119,1.255,1.376,.525,steps=3)
    flue(k,-.461,.394,1.051,1.972,.219)
    entry(k,-.159,-.436,.389,.662)
    bay(k,-.751,.167,.469,.541,.345,angle=-pi/2,depth=.128)
    shutters(k,-.184,.759,.42,.518,.344,pi)
    lamp(k,.107,-.519,.884)
    # Old timber frames have a slotted rear cross rail for storing the rods.
    lean(k,.596,-.011,.812,.698,.879,1.079,mat='coal')
    for u in (.326,.871):
        k.box((u,.72,.502),(.071,.075,.959),'oak')
        k.beam((u,.07,.842),(u,.739,.328),.045,.048,'cut')
    for z in (.254,.583):
        k.box((.601,.693,z),(.597,.089,.063),'tar')
    for j in range(5):
        k.beam((.36+j*.099,.371,.038),(.399+j*.099,.653,.748+.117*sin(j)),
               .051,.056,'cut' if j%2 else 'oak')
    web(k,.593,-.042,.852,.408,.485,'indigo')
    vat(k,.619,-.552,.264,'indigo')
    h = bench(k,-.641,-.639,.488,.286,.347,tool=False)
    for j in range(3):
        x=-.777+j*.135
        pin(k,x,-.659,h+.073,.072,.313,('indigo','madder','linen')[j],9)
        pin(k,x,-.816,h+.073,.036,.026,'tar')
    pennant(k,-.574,-.711,1.101,.232,.333)


def scarlet(k):
    """A lintel-to-lintel drying gallery across the master's double-depth workshop."""
    room(k,-.018,.334,1.478,.879,1.375,'plaster',sill=.628)
    gambrel(k,0.,.313,1.349,1.717,1.154,.492,transverse=True)
    room(k,-.458,-.191,.652,.842,1.503,'brick',sill=.294)
    gambrel(k,-.444,-.214,1.484,.943,1.036,.557,steps=3)
    flue(k,.578,.423,1.328,2.235,.236)
    entry(k,.108,-.167,.357,.641)
    bay(k,-.449,-.637,.93,.411,.331,depth=.146)
    shutters(k,-.794,-.194,.437,.336,.294,-pi/2)
    shutters(k,-.794,-.171,.977,.36,.291,-pi/2)
    shutters(k,-.444,-.632,.422,.294,.273,0.)
    shutters(k,.773,.372,.803,.403,.316,pi/2)
    for x in (-.351,.324):
        shutters(k,x,.791,.842,.407,.273,pi)
        k.box((x,.792,.362),(.394,.063,.222),'sill')
        for i in range(4):
            k.box((x+(i-1.5)*.084,.819,.362),(.042,.04,.163),'shade')
    for x in (-.011,.772):
        k.beam((x,-.089,.785),(x,-.586,1.333),.056,.083,'oak')
        k.beam((x,-.083,1.328),(x,-.629,1.332),.075,.075,'tar')
    axle(k,.374,-.566,1.325,.997,.037,'cut')
    web(k,.146,-.577,1.313,.259,.423,'indigo')
    web(k,.484,-.577,1.313,.273,.719,'madder')
    web(k,.723,-.577,1.313,.121,.584,'honey')
    vat(k,.618,-.519,.238,'wine')
    axle(k,-.467,-.782,.201,.574,.148,'wine',10)
    axle(k,-.467,-.782,.201,.612,.057,'cut',9)
    axle(k,-.467,-.782,.201,.621,.034,'tar',8)
    for s in (-1,1):
        u=-.467+s*.174
        axle(k,u,-.782,.201,.044,.153,'reed',10)
        k.box((u,-.779,.071),(.057,.336,.069),'tar')
    pennant(k,-.159,-.741,1.461,.194,.381)


def vault(k,x,y,z,w,d,rise,*,glass=False,across=False):
    """Bent copper sheets on ribs. A fanlight closes the end of the barrel."""
    start = len(k.verts)
    if across:
        w,d = d,w
    def pt(i,v,r=1.):
        a = pi*i/10
        return (.5*w*r*cos(a),v,z+rise*r*sin(a))
    b = d*.5
    def rib(i,v,delta):
        return pt(i,v,1.+delta/min(w*.5,rise))
    for i in range(10):
        # Fold the edge over the rafter. Narrow vents or panes take the
        # place of alternate sheets in the freestanding forcing house.
        strip = [pt(i,-b),pt(i,b),pt(i+1,b),pt(i+1,-b)]
        mat = ('mist' if i%3 else 'smoke') if glass else 'copper'
        k.sheet(strip,mat)
        for j in range(5):
            v = (j*.5-1.)*b
            if not glass and j==2:
                continue
            # One uninterrupted channel across the roof, no buried end caps.
            metal = 'iron' if glass or j in (0,4) else 'bronze'
            for s in (-1,1):
                a = v+s*.021
                k.panel([rib(i,a,-.008),rib(i,a,.024),rib(i+1,a,.024),
                         rib(i+1,a,-.008)][::-s],metal)
            k.panel([rib(i,v-.021,.024),rib(i,v+.021,.024),
                     rib(i+1,v+.021,.024),rib(i+1,v-.021,.024)],metal)
    for i in (0,10):
        k.beam(pt(i,-b-.041),pt(i,b+.041),.073,.089,'tar')
    for i in ((2,5,8) if glass else (5,)):
        k.beam(pt(i,-b-.037),pt(i,b+.037),.053,.059,'iron',True)
    for s in (-1,1):
        v = s*(b-.019)
        for j in range(10):
            k.panel([pt(j,v),pt(j+1,v),(0.,v,z)][::-s],'oak' if s==1 else 'tar')
        k.box((0,v,z),(w+.054,.088,.099),'tar')
    if w>.8:
        for t in (-.241,0.,.241):
            k.box((t*w,b,z+.263*rise),(.071,.053,rise*.465),'shade')
        k.box((0,b+.013,z+.512*rise),(.679*w,.072,.042),'cut')
    # Leaded panes sit inside a visible timber reveal. The brass hub is
    # a semicircle, so that the fan reads as a window, not a wagon wheel.
    for i in range(10):
        a,b0 = pt(i,-b,.8),pt(i+1,-b,.8)
        c,e = pt(i,-b,.286),pt(i+1,-b,.286)
        k.panel([c,a,b0,e],'amber' if i in (2,3,6,7) else 'smoke')
        k.panel([(0,-b,z),c,e],'gold')
        if not i%2:
            k.beam(c,a,.033,.028,'iron')
    turn(k,start,x,y,pi/2 if across else 0.)


def bloom(k,x,y,z,r,colour):
    """Leaf sprays and a loose cluster of small five-sided flowers."""
    for j in range(6):
        a = 2.4*j
        u,v = x+.633*r*cos(a),y+.609*r*sin(a)
        h = z+r*(.28+.135*(j%3))
        k.beam((x,y,z-.17*r),(u,v,h),.304*r,.285*r,('leaf','sage','turf')[j%3])
        if j%3!=1:
            k.drum((u,v,h-.057*r),.371*r,.22*r,.343*r,5,colour)
            k.drum((u,v,h+.266*r),.156*r,0.,.131*r,4,'honey')


def trellis(k,x,y,w,d,h):
    """The corners root in rough trellises. Only one side has grown over the canopy."""
    for s in (-1,1):
        u = x+s*w*.5
        for v in (y-.5*d,y+.5*d):
            k.box((u,v,.5*h),(.053,.061,h),'tar')
            k.box((u,v,.099),(.096,.109,.134),'stone')
        k.box((u,y,h),(.056,d+.11,.064),'oak')
        k.beam((u,y-d*.5,h-.23),(u,y-d*.21,h),.034,.038,'cut')
    for j in range(6):
        v = y+d*(j/5-.5)
        k.box((x,v,h+.05),(w+.153,.053,.052),'cut')
        if j!=3:
            bloom(k,x+w*(.28+.153*sin(3*j)),v,h+.091,.136,'rose' if j%2 else 'blossom')
    for j in range(5):
        u,v = x+.5*w-.024,y-.5*d-.029
        def point(t):
            return u+.047*cos(t*2.77),v+.057*sin(t*2.77),h*(.222+.163*t)
        k.beam(point(j),point(j+1),.036,.039,'leaf')


def nursery(k):
    """A cottage behind the seedling table; climb the rose around a corner post."""
    room(k,-.287,.18,.976,1.093,.939,'plaster',sill=.317)
    vault(k,-.297,.175,.917,1.235,1.414,.487)
    entry(k,-.216,-.421,.379,.663)
    lamp(k,-.543,-.508,.793)
    bay(k,-.792,.226,.419,.463,.251,angle=-pi/2,depth=.093)
    shutters(k,-.264,.752,.41,.443,.289,pi)
    shutters(k,.223,.239,.419,.372,.241,pi/2)
    trellis(k,.571,.196,.468,1.012,.833)
    for z in (.213,.424):
        k.box((.581,.672,z),(.419,.07,.057),'oak')
    k.box((.581,.563,.488),(.499,.071,.061),'cut')
    for u in (.337,.805):
        k.beam((u,.695,.339),(u,.563,.488),.041,.043,'tar')
    for i in range(3):
        k.beam((.382+i*.167,.192,.028),(.438+i*.141,.652,.625),.028,.035,'cut')
        k.box((.381+i*.166,.173,.116),(.107,.044,.134),'iron')
    h = bench(k,.501,-.596,.698,.323,.253,tool=False)
    for i in range(3):
        u = .247+.236*i
        k.pot(u,-.61,h,.109,.168+.037*(i%2),'clay')
        bloom(k,u,-.608,h+.169+.037*(i%2),.118,('rose','herb','blossom')[i])
    k.pot(-.657,-.656,.03,.142,.251,'clay')
    bloom(k,-.657,-.656,.279,.157,'blossom')
    pennant(k,.084,-.521,.908,.217,.306)


def mortar(k,x,y,z,r):
    vessel(k,x,y,[(z+h*r,t*r,m) for h,t,m in (
        (0.,.829,'gold'),(.202,.843,'gold'),(.35,.593,'bronze'),(.94,.969,'bronze'),
        (1.129,1.,'gold'),(1.172,.823,'gold'),(.946,.781,'shade'))],10)
    k.beam((x-.09*r,y,z+.823*r),(x+.759*r,y+.087*r,z+2.391*r),
           .316*r,.326*r,'oak',True)
    k.drum((x+.735*r,y+.086*r,z+2.25*r),.229*r,.253*r,.264*r,7,'cut')


def forcing_house(k):
    """The flower seller has acquired a glasshouse and started to dry remedies."""
    room(k,.189,.302,1.132,.92,1.282,'brick',sill=.287)
    vault(k,.2,.301,1.268,1.411,1.186,.529,across=True)
    entry(k,.163,-.216,.382,.672)
    bay(k,.173,-.176,.816,.485,.27,depth=.134)
    shutters(k,.786,.368,.616,.419,.332,pi/2)
    shutters(k,.223,.776,.552,.541,.361,pi)
    # Four upright lights below the low, cool glass barrel.
    x = -.533
    room(k,x,-.057,.631,1.223,.784,'oak',sill=.206,cut=.092)
    vault(k,x,-.057,.789,.782,1.465,.395,glass=True)
    for i in range(4):
        v = -.462+.27*i
        k.box((-.869,v,.489),(.041,.216,.399),'mist' if i!=1 else 'turquoise')
        k.box((-.893,v,.546),(.037,.228,.027),'cut')
    k.box((x,-.688,.472),(.474,.041,.43),'smoke')
    for j in (-1,0,1):
        k.box((x+.152*j,-.717,.475),(.126,.025,.392),'mist' if j else 'amber')
    k.box((x,-.749,.241),(.569,.176,.124),'oak')
    for u in (-.71,-.539,-.378):
        bloom(k,u,-.776,.313,.116,'rose' if u<-.55 else 'blossom')
    lamp(k,.466,-.301,.963)
    h = bench(k,.656,-.501,.416,.369,.307,tool=False)
    mortar(k,.639,-.476,h,.127)
    k.pot(.662,-.803,.026,.116,.244,'celadon')
    bloom(k,.659,-.803,.264,.135,'herb')
    pennant(k,.583,-.308,1.232,.213,.296)


def dispensary(k):
    """Three different vaults, a high central stair and a blooming second-storey gallery."""
    room(k,-.013,.287,1.489,.958,1.204,'brick',sill=.336)
    room(k,.014,.078,.799,1.217,1.612,'plaster',sill=.297,cut=.101)
    vault(k,.018,.067,1.597,1.044,1.591,.507)
    for s in (-1,1):
        x = s*.624
        vault(k,x,.244,1.18,.533,1.223,.298,glass=s<0)
        shutters(k,s*.779,.347,.512,.437,.356,s*pi/2)
        begin = len(k.verts)
        k.window(0.,0.,.53,.381,.314,'cut')
        turn(k,begin,s*.349,.784,pi)
        k.box((x,-.295,.814),(.362,.22,.691),'oak')
        k.window(x,-.409,.59,.234,.48,'cut')
    entry(k,.012,-.579,.394,.679)
    bay(k,.013,-.547,1.004,.593,.367,depth=.173)
    for u in (-.29,.292):
        k.beam((u,-.503,.546),(u,-.795,.918),.058,.065,'oak')
    k.box((.015,-.724,.931),(.787,.198,.133),'tar')
    k.box((.015,-.811,.966),(.821,.061,.073),'cut')
    for i in range(4):
        bloom(k,-.284+i*.191,-.773,1.006,.127,('rose','blossom','herb','rose')[i])
    lamp(k,.303,-.689,.841)
    h = bench(k,.643,-.637,.434,.321,.335,tool=False)
    mortar(k,.657,-.652,h,.136)
    k.pot(-.578,-.639,.031,.178,.271,'celadon')
    for j in range(4):
        u,v,h = -.637+.136*cos(j*2.71),-.653+.121*sin(j*2.71),.591+.157*j
        k.beam((-.578,-.639,.286),(u,v,h),.039,.045,'tar')
        bloom(k,u,v,h,.172,'rose' if j%2 else 'blossom')
    k.drum((.018,-.487,2.088),.083,.046,.093,8,'iron')
    k.drum((.018,-.487,2.174),.062,.019,.102,8,'gold')
    pennant(k,-.391,-.722,1.604,.235,.385)


def build(k,variant):
    {'tier1e': madder, 'v5': indigo, 'tier3e': scarlet,
     'tier1f': nursery, 'v6': forcing_house, 'tier3f': dispensary}[variant](k)
