"""The felt fuller and the saddler share a street, not a house plan."""
from math import cos, sin, pi, tau

from steppe_nomad_goods import _bridle


def _warp(k):
    """The loom leans back; loose warps separate above the woven selvage."""
    def p(u, v, d=0.):
        return (-.583+u*.295, -.814+.194*v-.082*u+d, .069+v*.651)
    for side in [-1,1]:
        k.beam(p(side,0),p(side,1.077),.046,.047,'cut')
        k.beam(p(side,0,.16),p(side,.732),.032,.039,'oak')
        x,y,z=p(side,0)
        k.box((x,y+.073,.055),(.067,.245,.045),'tar')
    for v in [.092,.677,1.009]:
        k.beam(p(-1.08,v),p(1.08,v),.044,.042,'cut')
    for i in range(11):
        u=-.81+i*.162
        k.sheet([p(u,.639),p(u+.049,.639),p(u+.049,1.),p(u,1.)],'linen')
    for j in range(6):
        a,b=-.87+.29*j,-.58+.29*j
        for lo,hi,m in [(.051,.123,'wine'),(.123,.171,'honey'),(.171,.478,'smoke'),
                        (.478,.53,'linen'),(.53,.632,'indigo')]:
            k.sheet([p(a,lo,-.027),p(b,lo,-.027),p(b,hi,-.027),p(a,hi,-.027)],m)
        mid=(a+b)*.5
        k.sheet([p(a,.322,-.031),p(mid,.184,-.031),p(b,.322,-.031),
                 p(mid,.465,-.031)],'linen' if j%2 else 'madder')
    k.beam(p(-.7,.821,-.037),p(.47,.736,-.037),.026,.029,'gold')


def _dye(k,x,y):
    # An open copper dye bath sits on a ring of coals, not a chimney.
    k.drum((x,y,.041),.22,.201,.085,9,'stone')
    k.drum((x,y,.121),.167,.147,.067,9,'amber')
    k.drum((x,y,.158),.106,.178,.115,9,'iron')
    k.drum((x,y,.273),.178,.195,.115,9,'copper')
    k.drum((x,y,.388),.202,.205,.042,9,'oak')
    k.drum((x,y,.429),.169,.169,.002,9,'wine')
    k.beam((x+.127,y-.084,.389),(x+.278,y-.191,.748),.039,.046,'cut')
    for side in [-1,1]:
        k.arch((x+side*.184,y,.362),.041,.018,.038,'iron',n=4)


def fullery(k):
    # One unbroken shawl pulled up by the eastern pair of masts. A hollow
    # sweep to the west sheds rain away from the loom under the south lip.
    def sail(u,v,h=0.):
        x=-.805+1.598*u
        y=.176+.687*v
        z=.843+.734*u*(.34+.66*u)+.103*(v*v-.65)
        return x,y,z+h-.032*sin(pi*u)*sin(3*pi*v)**2

    def knot(u,v,h,flare=0.):
        x,y,z=sail(u,v)
        return x*(1+flare),y*(1+flare),.032+h*(z-.043)
    corners=[(.112,-.383),(.161,-.633),(.323,-.698),(.659,-.698),
             (.828,-.658),(.908,-.408),(.908,.458),(.838,.739),
             (.687,.855),(.293,.855),(.132,.686),(.112,.38)]
    def seam(t,flare):
        return [knot(u,v,t,flare) for u,v in corners]
    k.join(seam(0.,0.),seam(1.,0.),'felt')
    for lo,hi,mat in [(0.,.108,'tar'),(.152,.225,'wine'),(.756,.82,'oak'),(.965,1.,'cut')]:
        k.join(seam(lo,.021),seam(hi,.021),mat)
    for i,(u,v) in enumerate(corners):
        a,b=corners[(i+1)%len(corners)]
        k.beam(knot(u,v,0,.028),knot(u,v,1,.028),.044,.045,'cut')
        if i!=2:
            k.beam(knot(u,v,.223,.031),knot(a,b,.793,.031),.033,.033,'oak')
            if i in (5,8,11):
                k.beam(knot(u,v,.793,.032),knot(a,b,.223,.032),.03,.03,'oak')
    k.door(0,-.318,.046,.452,.79)
    for side in [-1,1]:
        k.beam((.227*side,-.347,.05),(.227*side,-.347,.833),.051,.06,'oxblood')
    # The woven edge follows the curve of the roof, including the tassels.
    for j in range(10):
        a,b=-1+j*.2,-1+(j+1)*.2
        for lo,hi,mat in [(0,.064,'felt'),(.064,.167,'wine'),(.167,.197,'honey'),
                          (.197,.356,'linen'),(.356,.6,'felt'),(.6,.8,'felt'),
                          (.8,.891,'madder'),(.891,1,'felt')]:
            k.sheet([sail(lo,a),sail(hi,a),sail(hi,b),sail(lo,b)],mat)
        k.sheet([sail(0,a),sail(0,a,-.056),sail(0,b,-.056),sail(0,b)],'linen')
        k.panel([sail(.072,(a+b)/2,.005),sail(.117,a,.005),
                 sail(.16,(a+b)/2,.005),sail(.117,b,.005)],'linen')
    for u in (0,1):
        for v in [-1,1]:
            x,y,z=sail(u,v)
            k.beam((x,y,.034),(x,y,z+.081),.061,.064,'oak')
            k.drum((x,y,z-.078),.055,.054,.051,7,'honey')
            k.beam((x,y,z-.045),(x*1.158,y,.147),.022,.022,'cut')
            k.beam((x*1.158,y,.043),(x*1.158,y,.19),.044,.042,'tar')
        for j in range(5):
            a,b=-1+.4*j,-.6+.4*j
            k.beam(sail(u,a,.004),sail(u,b,.004),.038,.048,'cut')
    for v in [-1,-.4,.2,.8,1]:
        edge=abs(v)==1
        for u,w in [(0,.197),(.197,.356),(.356,.6),(.6,.8),(.8,1)]:
            k.beam(sail(u,v,.012),sail(w,v,.012),.043 if edge else .021,
                   .041 if edge else .022,'oak' if edge else 'cut')
    _warp(k)
    _dye(k,.624,-.648)
    # Clumps of uncarded fleece in a plaited hamper.
    k.drum((-.793,-.177,.045),.101,.145,.205,8,'reed')
    for i in range(5):
        a=tau*i/5
        k.dome((-.793+.076*cos(a),-.177+.076*sin(a),.235),
               .071,.078+.016*(i%3),5,'felt' if i%2 else 'linen',rings=2)
    k.dome((-.793,-.177,.251),.086,.121,6,'linen',rings=2)
    for j in range(4):
        k.box((.011,-.425-.124*j,.058),(.453,.114,.026),'cut' if j in (0,3) else 'oak')


def _wagon_hood(k):
    # A dismantled caravan tilt serves as the saddler's feed loft. Five
    # bent hoops hold a strip of weather-darkened leather on the west side.
    def rib(i,y,lift=0.):
        a=pi*i/10
        sag=.047*(1-((y-.074)/.711)**2)
        return (-.539+(.402+lift)*cos(a),y,1.097+(.503+lift)*sin(a)-sag)
    for j in range(4):
        y=-.637+.356*j
        for i in range(10):
            cloth='wine' if i in [1,8] else 'smoke' if i==9 else 'felt'
            k.sheet([rib(i,y),rib(i+1,y),rib(i+1,y+.356),rib(i,y+.356)],cloth)
        for i in (0,10):
            k.beam(rib(i,y),rib(i,y+.356),.063,.057,'oak')
    for i in range(10):
        for y in (-.637,.787):
            k.beam(rib(i,y),rib(i+1,y),.046,.044,'cut')
        for y in (-.281,.075,.431):
            # Straps lap the canvas; show only their exposed face.
            k.panel([rib(i,y-.013,.009),rib(i,y+.013,.009),
                     rib(i+1,y+.013,.009),rib(i+1,y-.013,.009)],'oak')
    for y,sign in [(-.531,-1),(.709,1)]:
        k.sheet([rib(i,y,-.047) for i in range(11)],'tar')
        k.beam((-.922,y,1.074),(-.156,y,1.074),.055,.053,'cut')
        for i in (2,4,6,8):
            k.beam((-.539,y+sign*.027,1.083),rib(i,y+sign*.027,-.05),.026,.033,'cut')


def saddlery(k):
    # A high, airy drying loft over an open rack. A gap between the
    # cantilever and the round sleeping tent lets the entry court breathe.
    _wagon_hood(k)
    k.box((-.538,.091,.799),(.766,1.372,.086),'tar')
    for x in [-.866,-.216]:
        for y in [-.526,.071,.694]:
            k.box((x,y,.561),(.076,.079,1.055),'oak')
            k.box((x,y,.119),(.104,.105,.153),'tar')
            k.box((x,y,.697),(.092,.096,.057),'cut')
        for z in [.845,.945,1.046]:
            k.box((x,.078,z),(.068,1.282,.093),'oak' if z==.945 else 'cut')
        for y,end in [(-.52,-.31),(.69,.453)]:
            k.beam((x,y,.456),(x,end,.78),.049,.051,'cut')
    for y in [-.526,.694]:
        k.box((-.538,y,.952),(.628,.061,.247),'tar')
        for i in range(5):
            x=-.805+i*.132
            k.box((x,y,.95),(.119,.076,.242),'oxblood' if i in (1,4) else 'oak')
    for sign in [-1,1]:
        k.beam((-.539+sign*.333,-.529,.498),(-.539+sign*.143,-.529,.761),
               .053,.056,'cut')
    # Horse tack is kept on pegs along the open side. A feed bin and
    # two coloured stoneware jars sit beyond the cross-braced post.
    k.box((-.898,.078,.676),(.062,1.328,.049),'oak')
    for y in [-.235,.38]:
        _bridle(k,-.932,y,.392,True)
    k.crate(-.614,.452,.049,.385,.334,.249)
    k.pot(-.562,.421,.298,.102,.201,'clay')
    k.pot(-.333,.522,.049,.118,.265,'smoke')
    # Low hitching rail and a hollow trough bound the short yard.
    for y in (-.83,-.12):
        k.beam((.823,y,.044),(.834,y,.664),.066,.067,'oak')
        k.drum((.833,y,.559),.059,.051,.065,6,'cut')
    k.beam((.832,-.891,.482),(.832,-.015,.527),.069,.065,'cut')
    k.box((.734,-.501,.132),(.239,.487,.093),'shade')
    for sign in [-1,1]:
        k.box((.734+sign*.113,-.501,.167),(.03,.505,.213),'oak')
        k.box((.734,-.501+sign*.244,.168),(.216,.035,.218),'cut')
    k.box((.734,-.502,.194),(.2,.457,.043),'smoke')
    for i in range(4):
        k.box((.35-.029*i,-.207-.114*i,.052),(.383,.102,.027),'cut' if not i else 'oak')
