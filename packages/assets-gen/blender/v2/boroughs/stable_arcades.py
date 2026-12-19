"""Watering yard and chariot stables, two very different kinds of shade."""
from math import cos, pi, sin

from bastion_standards import standard
from stable_courts import crib, farrier, litter, rail, truss
from stable_horses import horse


def cistern(k):
    # A wind scoop faces a canvas shade. The cistern feeds a long cool trough.
    k.box((-.891,.608,.82),(.786,1.244,1.623),'sand')
    k.box((-.891,.611,1.614),(.901,1.336,.141),'lime')
    k.box((-.891,.705,1.88),(.617,.694,.416),'sand')
    k.box((-.891,.683,2.048),(.739,.769,.082),'chalk')
    for s in (-1,1):
        for t in (-1,1):
            k.box((-.891+s*.262,.698+t*.284,2.256),(.119,.123,.424),'lime')
    k.box((-.891,.689,2.476),(.775,.797,.098),'turquoise')
    k.box((-.891,.688,2.538),(.737,.762,.089),'plaster')
    k.box((-.891,.693,2.269),(.085,.589,.411),'clay')
    for x in (.344,1.142):
        k.box((x,.699,.113),(.204,1.088,.165),'lime')
    for x in (-.449,.344,1.142):
        for y in (.289,1.214):
            k.box((x,y,.546),(.125,.139,1.083),'chalk')
            for z in (.125,.929):
                k.box((x,y,z),(.188,.194,.103),'turquoise' if z>.7 else 'sill')
        k.box((x,.751,.305),(.116,.952,.432),'sand')
        k.box((x,.751,.548),(.157,.998,.069),'cut')
    k.box((.396,1.221,.708),(1.661,.128,1.411),'lime')
    for x in (-.056,.738):
        k.arch((x,.294,.943),.337,.083,.221,'lime',n=9,rise=.318)
        k.box((x,.913,.146),(.578,.434,.189),'straw')
    k.box((.409,.737,1.378),(1.792,1.196,.108),'sand')
    # Hand woven shade projects beyond the wall onto the inner court.
    for x in (-.403,1.21):
        k.drum((x,.743,1.424),.032,.022,.623,7,'oak')
        k.drum((x,.067,.039),.048,.026,1.582,7,'tar')
        k.drum((x,.067,1.605),.047,.023,.118,6,'gold')
        k.beam((x,.743,1.917),(x,1.234,1.43),.029,.026,'cut')
    k.box((.39,.716,2.012),(1.712,.076,.069),'cut')
    k.box((.39,.069,1.614),(1.712,.076,.069),'oak')
    k.cloth((.395,.395,2.036),1.706,.667,.401,.125,'linen','turquoise')
    k.door(-.905,-.017,.041,.391,.67)
    k.arch((-.905,-.037,.742),.216,.081,.126,'fossil')
    k.box((-1.297,.592,1.376),(.134,1.257,.122),'clay')
    standard(k,'desert_oasis',(-1.394,.586,1.431),.578,.753,(0.,-1.))
    standard(k,'desert_oasis',(-.905,-.119,1.608),.431,.551)
    k.box((1.149,.154,1.184),(.355,.091,.403),'tar')
    farrier(k,1.149,.098,1.168,.142)

    litter(k,0,-.633,1.378,.757)
    crib(k,.943,-.656,length=1.032,rotation=pi/2,stone=True)
    horse(k,(-.079,-.551),-.354,.924,'grey_mare',relaxed=True,cloth='wine')
    rail(k,[(-1.266,-.152),(-1.268,-.856),(-1.073,-1.247),(-.334,-1.263)],
         high=.449,trim='gold',canvas='madder')
    rail(k,[(.577,-1.316),(1.246,-1.311),(1.318,-.724),(1.316,-.2)],high=.465,trim='gold')
    k.pot(-.946,-.427,.042,.177,.385,'clay')
    k.pot(-1.078,-.698,.042,.113,.309,'turquoise')
    truss(k,-.815,-.871)


def barrel(k,x,y,z,rx,ry,h):
    """A continuous vault. Masonry ribs project from its two open ends."""
    def edge(v,r,t):
        return x+(rx+r)*cos(t),y+v,z+(h+r)*sin(t)
    for j in range(12):
        a,b = j*pi/12,(j+1)*pi/12
        k.sheet([edge(-ry,0,a),edge(ry,0,a),edge(ry,0,b),edge(-ry,0,b)],'terra')
        for s in (-1,1):
            v=s*ry
            k.extrude([edge(v-.037,-.031,a),edge(v-.037,-.031,b),
                       edge(v-.037,.049,b),edge(v-.037,.049,a)],(0,.074,0),'chalk')
    for s in (-1,1):
        k.box((x+rx*s,y,z),(.106,2*ry+.064,.096),'brick')


def hippodrome(k):
    k.box((0,1.259,.737),(2.589,.155,1.43),'snow')
    for x in (-1.218,0.,1.218):
        for y in (.131,1.152):
            k.drum((x,y,.036),.102,.073,1.141,8,'plaster')
            for z in (.064,.978,1.104):
                k.box((x,y,z),(.232,.249,.102),'fossil' if z!=.978 else 'brick')
        k.box((x,.661,.292),(.134,1.063,.476),'brick')
        k.box((x,.661,.523),(.177,1.084,.072),'chalk')
        k.box((x,.672,1.164),(.216,1.264,.18),'snow')
    for x in (-.61,.61):
        barrel(k,x,.692,1.22,.604,.674 if x < 0 else .66,.483)
        k.arch((x,.16,1.029),.482,.122,.164,'brick',n=10,rise=.472)
        for s in (-1,1):
            k.beam((x+.565*s,.139,.628),(x+.571*s,.662,1.21),.064,.061,'cut')
        k.box((x,.482,.141),(.982,.755,.212),'straw')
        for h in (.297,.515):
            k.box((x,.127,h),(1.097,.093,.115),'oak')
    # The tack tower sits on the centre pier, clear of the entry arches.
    k.drum((0,.859,1.324),.375,.378,.599,10,'brick')
    k.drum((0,.859,1.856),.416,.416,.096,10,'chalk')
    k.dome((0,.859,1.952),.401,.337,10,'copper')
    k.drum((0,.859,2.254),.062,.013,.185,7,'gold')
    k.box((0,.025,1.361),(.407,.223,.447),'brick')
    k.box((0,-.095,1.361),(.364,.049,.411),'tar')
    farrier(k,0,-.132,1.343,.161)
    k.box((-1.24,.661,1.154),(.213,1.163,.174),'brick')
    standard(k,'byzantine_med',(-1.387,.683,1.181),.483,.593,(0.,-1.))
    standard(k,'byzantine_med',(.756,-.015,1.43),.426,.545)
    litter(k,-.021,-.628,1.361,.73)
    horse(k,(.068,-.668),-.408,.916,'chestnut',cloth='bluecloth')
    rail(k,[(-1.225,-.019),(-1.226,-.772),(-1.002,-1.279),(-.428,-1.29)],trim='gold')
    rail(k,[(.411,-1.296),(1.177,-1.304),(1.342,-.682),(1.287,-.086)],trim='gold')
    crib(k,.968,-.804,rotation=pi/2,stone=True)
    truss(k,-.926,-.566)
    truss(k,-.911,-.093)
    k.pot(-.794,-.974,.037,.103,.228)
