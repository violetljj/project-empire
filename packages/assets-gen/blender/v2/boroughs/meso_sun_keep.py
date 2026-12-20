"""A fortified staircase ending in an open, high bow gallery."""
from bastion_standards import standard
from keep_stone import loopholes, oblong
from meso_sun_gardens import cascade
from meso_sun_guard import crest, jaguar
from meso_sun_masons import cornice, medallion, staircase, talud
from meso_sun_stone import agave, taper


def _stair(k):
    talud(k,0,.169,.023,1.824,1.539,.596,.131,bands=3,pitch=.306)
    taper(k,0,.169,.61,1.623,1.331,.257,'stone',.075,.071)
    cornice(k,0,.169,.854,1.542,1.266,.147,'quarry','stone','sill')
    staircase(k,0,-.964,.036,.555,.521,.966,11,.107)
    for s in (-1,1):
        x = s*.611
        # A splayed pier anchors each of the two wings beside the main stair.
        taper(k,x,-.524,.031,.481,.617,.692,'sill',.076,.067)
        taper(k,x,-.527,.719,.35,.431,.212,'stone',-.019,.044)
        cornice(k,x,-.539,.903,.433,.469,.112,'quarry','stone')
        jaguar(k,x,-.565,1.012,.429)
        k.beam((x,-.783,.117),(x,-.636,.783),.188,.164,'stone',bevel=True)
        agave(k,s*.714,-.813,.036,.119)


def _gate(k):
    ring = oblong(0.,.177,.694,.581,.052)
    loopholes(k,ring,0.,.992,1.86,(0,0,3,0,3,0,3,0),.13,.392,'lime','sill')
    k.door(0,-.409,.998,.459,.642)
    for s in (-1,1):
        x = s*.331
        taper(k,x,-.499,.999,.183,.221,.556,'stone',.024,.027)
        k.beam((x,-.499,1.456),(.186*s,-.499,1.706),
               .229,.166,'quarry',bevel=True)
        taper(k,s*.307,-.488,1.67,.346,.248,.147,'stone',-.031,.029)
        for t in (-1,1):
            y = .173+t*.491
            taper(k,s*.713,y,.953,.207,.19,.753,'quarry',.026,.029)
            taper(k,s*.713,y,1.693,.168,.167,.179,'stone',-.054,.018)
            k.beam((s*.7,y,1.507),(s*.801,y,1.851),.138,.116,'sill')
    k.beam((-.511,-.501,1.788),(.511,-.501,1.788),.317,.163,'oak',bevel=True)
    # The cross-braced fighting floor projects beyond the archers below.
    taper(k,0,.136,1.804,1.533,1.337,.151,'stone',-.076,.091)
    cornice(k,0,.136,1.931,1.755,1.489,.163,'quarry','stone','brick')
    standard(k,'meso_sun',(0.,-.662,1.984),.491,.534)
    standard(k,'meso_sun',(-.874,.178,2.071),.54,.952,(0.,-1.))


def _fighting_floor(k):
    taper(k,0,.145,2.083,1.47,1.243,.214,'stone',.057,.091)
    taper(k,0,.145,2.293,1.419,1.19,.066,'chalk',.013,.062)
    # Four corners support the heavy roof; the smaller bronze mullions
    # between them are narrow enough to leave real arrow passages.
    for s in (-1,1):
        for t in (-1,1):
            x,y = s*.603,.148+t*.472
            taper(k,x,y,2.073,.259,.264,.296,'quarry',.026,.033)
            taper(k,x,y,2.351,.204,.218,.393,'lime',.033,.04)
            taper(k,x,y,2.73,.171,.189,.111,'stone',-.049,.022)
            k.beam((x,y,2.617),(s*.406,y,2.811),.161,.136,'stone',bevel=True)
            k.beam((x,y,2.637),(x,.146+.282*t,2.811),.123,.128,'stone')
            k.beam((.176*s,y,2.345),(.187*s,y,2.821),.068,.092,'oak')
        k.beam((.58*s,.136,2.349),(.58*s,.136,2.826),.089,.076,'oak')
    k.box((0,.291,2.541),(.432,.364,.439),'sill')
    taper(k,0,.146,2.796,1.393,1.176,.104,'sill',-.068,.057)
    cornice(k,0,.146,2.856,1.653,1.325,.156,'quarry','stone','oak')


def _crown(k):
    # Two low split screens brace the solar fan. Exposed roof and lintel
    # alternate with deep voids even from the high strategy camera.
    crest(k,0,.193,2.997,1.416,.911)
    for s in (-1,1):
        a = s*.489
        taper(k,a,-.154,2.997,.239,.428,.311,'stone',.048,.026)
        k.beam((a,-.138,3.23),(.331*s,.053,3.494),.189,.146,'stone',bevel=True)
        k.beam((s*.521,.563,3.032),(.409*s,.288,3.355),.146,.153,'sill')
    taper(k,0,-.158,3.003,.625,.354,.493,'stone',.039,.061)
    taper(k,0,-.132,3.436,.731,.414,.113,'quarry',.023,.044)
    medallion(k,0,-.346,3.361,.249)


def stair_keep(k):
    _stair(k)
    _gate(k)
    _fighting_floor(k)
    _crown(k)
    cascade(k,.867,.684,2.101,.15,(1.,0.))
