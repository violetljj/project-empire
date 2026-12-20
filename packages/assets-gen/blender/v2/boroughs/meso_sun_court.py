"""A city growing around a calendar.

The entrance and the meridian never move. Reed sheds give way first to
one stair and then to a pair of screened wings flanking the upper court.
"""
from math import cos

from fortress_relief import standard
from meso_sun_calendar import observatory
from meso_sun_gardens import cascade, tuft
from meso_sun_masons import braziers, cornice, medallion, staircase, talud
from meso_sun_reeds import blind, palapa
from meso_sun_stone import agave, basket, taper


def _post(k,x,y,z,h,w):
    taper(k,x,y,z,w*1.31,w*1.353,h*.204,'stone',.042,.036)
    taper(k,x,y,z+h*.194,w,w*1.07,h*.603,'lime',.021,.037)
    taper(k,x,y,z+h*.79,w*.832,w*.91,h*.089,'brick',-.018,.026)
    taper(k,x,y,z+h*.86,w,w*1.13,h*.145,'quarry',-.047,.026)


def _hall(k, level, floor, roof):
    # Tall, unobstructed passage into a shaded audience hall.
    taper(k,0,.917,floor,2.115,1.24,roof-floor-.079,'lime',.035,.061)
    k.door(0,.301,floor,.554,.679)
    for s in (-1,1):
        blind(k,s*.684,.303,floor+.271,.281,.237)
        for y in (-.816,.067):
            x = s*.736
            _post(k,x,y,floor,roof-floor-.159,.238)
            k.beam((x,y,roof-.475),(.421*s,y,roof-.196),
                   .178,.151,'stone',bevel=True)
        k.beam((x,-1.079,roof-.204),(x,.46,roof-.204),
               .341,.167,'sill',bevel=True)
        # A framed doorway deep in the arcade rather than a dark mark on a wall.
        taper(k,s*.356,.253,floor,.14,.172,.621,'stone',.017,.022)
        taper(k,s*.304,.249,floor+.612,.206,.187,.126,'quarry',-.019,.019)
    k.beam((-.529,.252,floor+.758),(.529,.252,floor+.758),
           .217,.132,'oak',bevel=True)
    taper(k,0,.237,roof-.201,2.039,2.422,.099,'stone',-.081,.086)
    cornice(k,0,.238,roof-.136,2.357,2.702,.136)
    # The lintel holds the team cloth away from the stone and the players'
    # sightline through to the door. The small sun stays below the calendar.
    for sign in (-1,1):
        standard(k,'meso_sun',(.756*sign,-1.151,roof-.093),.391,.576+level*.049)
    taper(k,0,-1.067,roof-.231,.458,.164,.249,'sill',-.026,.034)
    medallion(k,0,-1.172,roof-.093,.161)


def _porch(k, s, floor, high=False):
    """A workshop roof with its true weight carried on four mortised posts."""
    x = s*1.461
    h = 1.049 if high else .882
    for sign in (-1,1):
        y = -.104+sign*.616
        for t in (-1,1):
            u = x+t*.264
            k.beam((u,y,floor),(u+.014*sign,y,floor+h),.089,.094,'oak',bevel=True)
            taper(k,u,y,floor,.167,.174,.173,'stone',.023,.024)
            k.beam((u,y,floor+h-.29),(x,y,floor+h-.049),.057,.07,'cut')
        k.box((x,y,floor+h-.038),(.767,.096,.103),'cut')
    palapa(k,x,-.124,floor+h,.902,1.674,.477,.227)
    k.crate(x,-.164,floor,.398,.375,.286)
    if s<0:
        basket(k,x,-.583,floor,.195)
    else:
        k.pot(x,-.598,floor,.171,.327,'jade')
    # A sunken garden in the lee of the roof.
    taper(k,x,1.109,floor,.643,.892,.638,'stone',.052,.056)
    cornice(k,x,1.109,floor+.573,.681,.938,.116,'lime','stone','oak')
    tuft(k,x,1.208,floor+.682,.273,'straw')
    agave(k,x,.887,floor+.694,.179)


def _windows(k,s,x,floor,roof):
    """A real open arcade behind the raised stair. Broad shadow lines
    separate the structural piers from the inner wall.
    """
    h = roof-floor
    y = .563
    taper(k,x-s*.184,y,floor,.488,2.191,h,'stone',.071,.055)
    k.box((x+s*.055,y,floor+h*.499),(.091,1.779,h*.778),'shade')
    taper(k,x,y,floor,.843,2.18,.198,'stone',.054,.056)
    for j in range(4):
        v = -.391+j*.613
        _post(k,x+s*.243,v,floor+.184,h-.231,.253)
        k.beam((x+s*.159,v,roof-.284),(x+s*.356,v,roof-.064),
               .151,.149,'quarry',bevel=True)
    for j in (0,1,2):
        k.box((x+s*.168,-.083+j*.613,floor+.352),(.126,.391,.252),'oak')
    cornice(k,x,.577,roof-.117,.914,2.291,.161,'quarry','stone','oak')


def _flank(k,s,floor,roof,high):
    x = s*1.428
    _windows(k,s,x,floor,roof)
    # A second *complete* route up from the plaza. The lowest steps sit
    # outside the foundation and rise clear of its lip over the first bay.
    staircase(k,x,-1.839,.04,.492,1.318,roof+.004,12,.145)
    for j in range(3):
        v = -1.633+.394*j
        h = (v+1.839)*roof/1.318
        start = .034 if j == 0 else floor-.086
        taper(k,x+s*.355,v,start,.151,.213,h-start,'stone',.014,.024)
        taper(k,x+s*.355,v,h,.169,.231,.066,'quarry',.011,.019)
    # Sunken medicinal bed. Rough stones rather than bright green borders.
    top = roof+.044
    taper(k,x,1.236,top,.74,.758,.224,'stone',.036,.037)
    k.box((x,1.215,top+.223),(.574,.511,.019),'loam')
    agave(k,x+s*.069,1.103,top+.228,.214)
    tuft(k,x-s*.095,1.299,top+.224,.271,'straw')
    if s>0:
        cascade(k,x+s*.398,1.211,top+.162,.174,(s,0))
    if high:
        # A covered fire receiver on each of the two outer platforms.
        taper(k,x+s*.079,.379,top,.528,.558,.209,'stone',.074,.066)
        cornice(k,x+s*.079,.379,top+.198,.411,.477,.099,'quarry','stone','brick')
        braziers(k,x+s*.079,.379,top+.289,.191)
    else:
        k.pot(x,.206,top,.172,.324,'clay')


def _upper_gallery(k,level,roof,deck):
    h = deck-roof
    # A doubled loggia. The calendar rests on a narrow central spine
    # instead of a closed storey stacked on another box.
    taper(k,0,.484,roof,1.246,1.756,h-.094,'sill',.034,.061)
    for s in (-1,1):
        for y in (-.581,.366,1.226):
            _post(k,s*.863,y,roof,h-.115,.233)
            k.beam((s*.844,y,deck-.358),(s*1.05,y,deck-.133),
                   .117,.147,'stone')
        for j in (0,1):
            k.box((s*.646,-.136+.934*j,roof+h*.52),(.079,.407,h*.561),'shade')
        k.beam((s*.859,-.838,deck-.165),(s*.859,1.452,deck-.165),
               .269,.104,'tar',bevel=True)
    taper(k,0,.292,deck-.184,2.128,2.413,.083,'stone',-.076,.083)
    cornice(k,0,.292,deck-.127,2.437,2.663,.127,'chalk','quarry','sill')
    # The low altar sits in a recess above the main entry.
    taper(k,0,-.406,roof,1.027,.259,.151,'stone',.045,.038)
    for i in range(-2,3):
        k.pot(i*.177,-.423,roof+.152,.077,.153+.038*cos(i*3),'jade' if i%2 else 'clay')


def court(k, variant):
    level = ('dark','feudal','castle').index(variant)
    floor,roof,deck = [(.367,1.34,1.34),(.483,1.458,2.027),(.607,1.601,2.298)][level]
    talud(k,0,.184,.032,3.733,2.914,floor-.108,.094,
          bands=1 if not level else 2,pitch=.574)
    cornice(k,0,.184,floor-.096,3.721,2.933,.096,'chalk','stone')
    staircase(k,0,-1.933,.044,1.081,.687,floor-.044,4+level,.15)
    _hall(k,level,floor,roof)
    for sign in (-1,1):
        if not level or (level==1 and sign<0):
            _porch(k,sign,floor,high=bool(level))
        else:
            _flank(k,sign,floor,roof,level==2)
    if level:
        _upper_gallery(k,level,roof,deck)
    observatory(k,level,deck)
    tuft(k,-.861,-1.426,.047,.206,'straw')
    tuft(k,.846,-1.386,.047,.189,'blossom')
    k.pot(.933,-1.049,floor,.124,.246,'clay')
