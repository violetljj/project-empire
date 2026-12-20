"""The jaws of dawn. A gate between two batteries, not a second pyramid."""
from math import cos, pi, sin

from bastion_standards import standard
from keep_stone import courses, loopholes, oblong
from meso_sun_guard import jaguar, vane
from meso_sun_masons import braziers, cornice, medallion, staircase, talud
from meso_sun_reeds import canopy
from meso_sun_stone import agave, banner, pier, taper


def _frets(k,y,h,span,n):
    """Small recessed angular spirals fitted to the throat of the cornice."""
    pitch = span/n
    for i in range(n):
        x = (i+.5-n/2)*pitch
        ring = [(-.487,-.184),(-.171,-.184),(-.171,.027),(.106,.027),
                (.106,-.121),(.001,-.121),(.001,-.217),(.229,-.217),(.229,.138),
                (-.278,.138),(-.278,-.066),(-.487,-.066)]
        k.extrude([(x+a*pitch,y,h+b*pitch) for a,b in ring],
                  (0,-.038,0),'sand' if i%3 else 'gold')


def _mouth(k,x):
    """Carved guardians looking over the step at the foot of each pier."""
    taper(k,x,-2.042,.024,.631,.565,.343,'stone',.061,.068)
    cornice(k,x,-2.035,.338,.627,.613,.118,'quarry','sill','brick')
    jaguar(k,x,-2.034,.455,.633)


def _merlon(k,x,y,z,w,d,h):
    taper(k,x,y,z,w,d,h*.712,'stone',.033,.053)
    taper(k,x,y,z+h*.696,w-.054,d-.025,h*.247,'quarry',-.017,.049)
    taper(k,x,y,z+h*.936,w-.012,d+.022,h*.113,'chalk',.017,.032)


def _signal(k,x,y,z,s):
    """A ragged strip of dyed cotton tethered on two cords; not a rigid board."""
    def thread(t,u):
        wave = sin(t*pi*2.71+u*.603)
        hem = max(0.,t-.683)*sin(u*pi)
        return (x+s*(.517*t-.047*wave*t),
                y-.112*t+.182*wave*t,
                z+.040*t-.112*sin(t*pi)-u*(.364-.047*t)+.287*hem)
    k.drum((x,y,2.396),.038,.019,z-2.314,7,'oak')
    k.drum((x,y,z+.079),.073,.012,.161,7,'gold')
    for i in range(8):
        a,b = i/8,(i+1)/8
        for j,mat in enumerate(('honey','madder','brick','madder','honey')):
            u,v = (0.,.12,.412,.578,.86,1.)[j:j+2]
            k.sheet([thread(a,u),thread(a,v),thread(b,v),thread(b,u)],mat)


def _battery(k,s):
    x,y = s*1.607,-1.298
    # The dark, battered footing is laid in running bond. Corbels sit under
    # a much lighter arrow gallery, not on coloured courses of equal height.
    talud(k,x,y,.026,1.663,1.791,.863,.222,bands=3,pitch=.412)
    taper(k,x,y,.862,1.273,1.471,.464,'stone',.086,.087)
    cornice(k,x,y,1.273,1.292,1.443,.142,'quarry','stone','brick')
    ring = oblong(x,y,.548,.615,.096)
    loopholes(k,ring,.0,1.402,2.191,(2,0,2,0,2,0,2,0),.181,.327,'lime','stone')
    for j in (-1,1):
        for t in (-1,1):
            a,b = x+j*.486,y+t*.552
            taper(k,a,b,1.376,.218,.231,.664,'quarry',.03,.032)
            taper(k,a,b,2.003,.212,.236,.174,'stone',-.063,.031)
            _merlon(k,a,b,2.547,.276,.281,.389 if t<0 else .269)
        k.beam((x+j*.508,y,1.857),(x+j*.607,y,2.208),
               .164,.164,'stone',bevel=True)
        taper(k,x+j*.563,y,2.41,.192,1.273,.18,'stone',.037,.029)
        taper(k,x,y+j*.564,2.407,1.179,.217,.163,'quarry',.029,.032)
        _merlon(k,x+j*.561,y,2.555,.201,.321,.203)
    cornice(k,x,y,2.139,1.386,1.512,.29,'quarry','stone','oak')
    standard(k,'meso_sun',(x,-2.081,2.326),.617,1.083)
    # Paired towers, but two jobs: a watch fire and the outer signal pole.
    if s<0:
        taper(k,x,y,2.418,.623,.675,.173,'stone',.037,.064)
        braziers(k,x,y,2.571,.298)
    else:
        taper(k,x+.147,y,2.42,.329,.357,.25,'stone',.042,.031)
        _signal(k,x+.149,y,3.503,s)


def _gate(k):
    staircase(k,0.,-2.462,.038,1.059,.839,.461,6,.15)
    taper(k,0,-1.301,.019,1.574,.689,.481,'stone',.029,.047)
    for s in (-1,1):
        _mouth(k,s*.737)
        taper(k,s*.706,-1.294,.417,.467,.741,1.119,'stone',.046,.037)
        k.beam((s*.661,-1.299,1.344),(s*.413,-1.302,1.843),
               .726,.231,'quarry',bevel=True)
        taper(k,s*.617,-1.314,1.591,.461,.719,.194,'stone',-.062,.041)
        k.beam((s*.573,-1.628,.529),(s*.545,-1.628,1.54),
               .157,.142,'quarry',bevel=True)
        k.beam((s*.746,-1.653,.572),(s*.702,-1.653,1.571),
               .093,.081,'brick')
    # Deep double gates. Bronze bindings around the two beams are useful
    # landmarks at eye level; the lower passage stays clear from above.
    k.box((0,-1.336,1.151),(1.033,.144,1.349),'shade')
    for j in range(-3,4):
        k.box((j*.132,-1.409,1.152),(.123,.079,1.32),'tar' if j%2 else 'oak')
    for h in (.749,1.412):
        k.box((0,-1.451,h),(.982,.061,.083),'oxblood')
        for s in (-1,1):
            k.box((s*.377,-1.474,h),(.084,.031,.091),'gold')
    medallion(k,0.,-1.465,1.138,.166)
    taper(k,0,-1.30,1.774,1.877,.811,.181,'stone',-.056,.062)
    taper(k,0,-1.306,1.93,2.019,.818,.26,'brick',.019,.087)
    _frets(k,-1.711,2.067,1.843,5)
    cornice(k,0,-1.327,2.155,2.151,.909,.171,'quarry','stone','oak')
    # A recessed bridge walk with a parapet lower than the corner shoulders.
    for s in (-1,1):
        taper(k,s*.699,-1.355,2.307,.356,.581,.292,'stone',.047,.043)
        taper(k,s*.697,-1.354,2.593,.311,.579,.071,'quarry',.019,.031)
    taper(k,0,-1.619,2.313,1.218,.231,.183,'stone',.031,.027)


def _comb(k):
    """A pierced comb. The sun bridges two steep stone shoulders and a
    true screen of narrow vertical slots. Short copper blades echo the keep.
    """
    y = .919
    taper(k,0,y,3.574,2.827,.86,.156,'stone',.057,.086)
    for s in (-1,1):
        # The upper ends are corbelled inward; the slots are largest low down.
        for j in range(3):
            x = s*(.593+.268*j)
            h = .952-.166*j
            k.beam((x,y,3.713),(x-.204*s,y,3.713+h),
                   .409,.145,'quarry' if j==1 else 'stone',bevel=True)
            taper(k,x-.212*s,y,3.673+h,.487,.597,.141,'quarry',.048,.051)
        k.beam((s*1.229,y,3.646),(s*.601,y,4.55),.331,.123,'stone',bevel=True)
        vane(k,(s*.874,y,4.276),(s*1.241,y+.154,4.731),.237,True)
        vane(k,(s*.666,y,4.476),(s*.893,y+.135,4.941),.236)
        # Narrow hanging strips below the outer shade, loose at the tails.
        banner(k,s*1.071,y-.294,4.267,.17,.469,'madder')
    # Mount the cast disk in a low stepped niche, not on a stack of tiles.
    taper(k,0,y,3.713,1.05,.742,.89,'stone',.132,.084)
    taper(k,0,y,4.562,.797,.677,.179,'quarry',-.09,.071)
    taper(k,0,y,4.715,.901,.635,.192,'stone',.089,.071)
    taper(k,0,y,4.89,.667,.534,.151,'quarry',.064,.051)
    taper(k,0,y-.287,3.86,.903,.277,.929,'sill',.027,.05)
    medallion(k,0,y-.431,4.299,.431)
    for j in range(3):
        k.box((0,y+.321,4.232+j*.086),(.751-.179*j,.107+j*.031,.487-.116*j),
              ('sill','brick','sand')[j])


def _command(k):
    shell = oblong(0.,1.132,1.729,.864,.171)
    talud(k,0.,1.132,.023,4.217,2.477,.931,.298,bands=3,pitch=.537)
    taper(k,0.,1.132,.938,3.686,1.944,.485,'stone',.114,.131)
    cornice(k,0.,1.132,1.375,3.679,1.931,.206,'quarry','stone','brick')
    loopholes(k,shell,.0,1.581,2.136,(0,0,3,0,7,0,3,0),.176,.288,'lime','sill')
    courses(k,shell,[(2.136,.0,None),(2.213,.075,'stone'),(2.268,.075,'sill'),
                     (2.327,.079,'quarry')],top=True)
    for u in (-1.247,-.717,.717,1.247):
        pier(k,u,.482,2.31,.889,.203,inlay='brick')
        k.beam((u,.477,2.931),(u,.239,3.192),.132,.131,'stone',bevel=True)
    # Deep arrow room, framed in weathered limestone. The porch is shaded
    # with two separate cloths so the great stair stays open to the sky.
    ring = oblong(0.,1.211,1.38,.437,.038)
    loopholes(k,ring,.0,2.305,3.169,(0,0,2,0,5,0,2,0),.172,.421,'stone','quarry')
    k.door(0,.787,2.304,.625,.721)
    for s in (-1,1):
        taper(k,s*.415,.748,2.303,.163,.153,.738,'quarry',.014,.021)
        k.box((s*1.009,.757,2.662),(.324,.081,.623),'sill')
        canopy(k,s*1.051,.086,3.266,.863,.574,.172,
               'madder','honey',widths=3)
        for dx in (-.333,.333):
            a = s*1.051+dx
            k.beam((a,.506,2.739),(a,-.195,3.051),.068,.066,'oak')
            k.beam((a,.333,3.241),(a,-.195,3.051),.064,.069,'cut')
    taper(k,0,1.052,3.145,2.97,1.574,.169,'stone',-.053,.066)
    k.box((0,1.052,3.389),(3.011,1.529,.212),'brick')
    _frets(k,.299,3.41,2.917,7)
    cornice(k,0,1.052,3.454,3.196,1.647,.168,'quarry','stone','sill')
    _comb(k)


def _rampart(k,s):
    x = s*1.861
    talud(k,x,.358,.021,1.147,2.911,.669,.213,bands=2,pitch=.522)
    taper(k,x,.359,.682,.858,2.597,.142,'quarry',.014,.057)
    ring = oblong(x,.359,.333,1.266,.07)
    slots = (0,0,4,0,0,0,0,0) if s==1 else (0,0,0,0,0,0,4,0)
    loopholes(k,ring,.0,.822,1.457,slots,.15,.318,'stone','quarry')
    cornice(k,x,.359,1.411,.859,2.53,.197,'quarry','stone','oak')
    for j in range(3):
        y = -.327+j*.406
        _merlon(k,s*2.146,y,1.593,.211,.267,.282+.034*cos(j))
    for y in (-.435,.507):
        taper(k,s*2.187,y,.048,.475,.326,.559,'stone',.085,.047)
        taper(k,s*2.212,y,.602,.339,.359,.181,'quarry',.048,.047)
        taper(k,s*2.177,y,.773,.193,.188,.644,'stone',.023,.042)
    taper(k,s*1.68,1.149,2.318,.308,.914,.268,'stone',.047,.031)
    standard(k,'meso_sun',(s*1.854,1.134,2.545),.478,.771,(0.,s))
    agave(k,s*1.316,-2.239,.029,.142)
    agave(k,s*2.145,-2.081,.03,.186)


def solar_axis(k):
    _gate(k)
    _command(k)
    taper(k,0.,-.449,.023,1.482,1.019,.479,'stone',.023,.054)
    staircase(k,0,-.951,.495,1.052,1.362,1.837,16,.146)
    for j in range(-3,4):
        _merlon(k,j*.442,1.948,2.31,.387,.236,.246)
    standard(k,'meso_sun',(0.,2.162,2.536),.652,1.086,(-1.,0.))
    for s in (-1,1):
        _battery(k,s)
        _rampart(k,s)
        for j in range(3):
            h = 1.224+.32*j
            taper(k,s*1.134,-.829+.393*j,.023,.867,.471,h,'stone',.092,.049)
            taper(k,s*1.134,-.829+.393*j,h+.017,.831,.397,.14,'quarry',.032,.041)
