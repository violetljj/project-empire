"""River armourer's bloomery. Cold work under a timber monitor, hot work
outside it. Blender Z up, street to -Y; the flue is independent of the roof."""
from math import cos, pi, sin, tau

from ford_spur_wood import banner, roof

FLUE = (-.77, -.54, 3.38)


def hearth(k):
    x, y, top = FLUE

    # The lower haunches sit outside the roof line. Change the batter at the
    # shoulders, then follow it with each individual band of hammered iron.
    def octagon(w, z):
        return [(x+a*w,y+b*w,z) for a,b in
                [(-.66,-1),(.66,-1),(1,-.66),(1,.66),(.66,1),(-.66,1),(-1,.66),(-1,-.66)]]
    profile = [(.651,.061,None),(.651,.218,'stone'),(.604,.254,'quarry'),
               (.587,.873,'stone'),(.618,.913,'sill'),(.618,1.024,'quarry'),
               (.573,1.049,'fossil'),(.526,1.269,'oxblood'),(.542,1.275,'shade'),
               (.524,1.354,'moss_tile'),(.505,1.359,'shade'),(.382,1.827,'clay'),
               (.399,1.834,'shade'),(.383,1.92,'moss_tile'),(.357,1.924,'shade'),
               (.292,2.258,'stone'),(.331,2.302,'quarry'),(.331,2.385,'sill'),
               (.272,2.41,'fossil'),(.236,2.846,'firebrick'),(.26,2.855,'shade'),
               (.26,2.921,'moss_tile'),(.231,2.932,'tar'),(.229,3.139,'clay'),
               (.271,3.19,'oxblood'),(.271,3.258,'clay'),(.303,3.271,'sill'),
               (.303,top,'quarry'),(.183,top,'fossil'),(.172,3.014,'shade')]
    # The neck is fired masonry, not a vertical timber plank. Record just
    # this return so that the other stonework stays cool.
    prev = None
    for w,z,mat in profile:
        ring = octagon(w,z)
        if prev:
            start=len(k.verts)
            surface='stone' if mat=='firebrick' else mat
            for j in range(8):
                k.panel([prev[j-1],prev[j],ring[j],ring[j-1]],surface)
            if mat=='firebrick':
                k.flue_neck = slice(start,len(k.verts))
        prev = ring
    k.panel(prev,'shade')
    for s in (-1,1):
        for t in (-1,1):
            k.beam((x+s*.476,y+t*.476,1.016),(x+s*.251,y+t*.251,2.313),.057,.059,'shade')
            k.beam((x+s*.295,y+t*.293,1.803),(x+s*.295,y+t*.293,1.912),.074,.076,'slate')
            k.box((x+s*.341,y+t*.57,.577),(.142,.173,.697),'quarry')
        for u in (-.246,0.,.246):
            k.box((x+u,y+s*.534,1.312),(.038,.029,.041),'sill')

    # An open arch with dark reveals and a receding bed of embers. These
    # are warm swatches of the shared atlas, not an emissive point light.
    def arch(t, r, depth):
        return x+r*cos(t),depth,.461+r*.868*sin(t)
    k.box((x,-1.151,.418),(.582,.071,.3),'shade')
    for j in range(9):
        a,b=j*pi/9,(j+1)*pi/9
        k.panel([arch(a,.289,-1.19),arch(b,.289,-1.19),(x,-1.19,.461)],'shade')
        r=.427 if j==4 else .387
        k.extrude([arch(a+.007,r,-1.083),arch(b-.007,r,-1.083),
                   arch(b-.007,.271,-1.083),arch(a+.007,.271,-1.083)],
                  (0,-.211 if j==4 else -.171,0),'fossil' if j%3==1 else 'sill')
    for side in (-1,1):
        k.box((x+side*.333,-1.183,.38),(.126,.151,.168),'sill')
    for i in range(8):
        u=x-.225+i*.064
        h=.521+.066*sin(i*4.)-.076*abs(i-3.5)/3.5
        k.panel([(u-.039,-1.197,.336),(u+.041,-1.197,.336),
                 (u+.021,-1.197,h)],'madder' if i%2 else 'oxblood')
        k.panel([(u-.036,-1.203,.326),(u+.034,-1.203,.326),
                 (u-.011,-1.203,h-.066)],'gold' if i%3 else 'clay')
    k.box((x,-1.202,.267),(.922,.344,.118),'sill')
    k.box((x,-1.326,.328),(.769,.093,.039),'shade')
    for s in (-1,1):
        k.box((x+.329*s,-1.242,.159),(.163,.201,.162),'stone')
    # A bed of coal visible from above; the inner orange billet rests
    # on the iron sill. No point light and no new material at runtime.
    for j in range(5):
        u=x+.108*(j-2)
        k.box((u,-1.245,.353+.009*sin(j)),(.097,.097,.045),'clay' if j%2 else 'madder')
    k.beam((x-.245,-1.264,.391),(x+.211,-1.23,.398),.046,.042,'straw')
    # Hot brick alternates with cool dressed stone. A flared corbel table
    # bears the top rim; square studs follow the straps round the stack.
    for j in range(8):
        a=pi*j/4
        dx,dy=cos(a),sin(a)
        radius=.259 if j%2==0 else .309
        k.beam((x+dx*(radius-.038),y+dy*(radius-.038),3.048),
               (x+dx*radius,y+dy*radius,3.255),.086,.073,'oxblood')
        k.beam((x+dx*radius,y+dy*radius,3.214),
               (x+dx*radius,y+dy*radius,3.274),.107,.092,'sill')
    for a,b,low,high in [(.469,.445,1.605,1.695),(.318,.298,2.101,2.182)]:
        lo,hi=octagon(a,low),octagon(b,high)
        heel,lip=octagon(a-.043,low),octagon(b-.043,high)
        for j in range(8):
            k.panel([heel[j],lo[j],lo[j-1],heel[j-1]],'shade')
            k.panel([lo[j-1],lo[j],hi[j],hi[j-1]],'shade')
            k.panel([hi[j-1],hi[j],lip[j],lip[j-1]],'slate')
            if j%2:
                u,v,_=lo[j]
                s,t,_=lo[j-1]
                k.box(((u+s)*.5,(v+t)*.5,(low+high)*.5),(.054,.054,.049),'cut')


def rear_hall(k):
    # Solid coal store: paired loading gates at the back, through-vents high
    # under each gable. The street-facing wall stays dark behind the work.
    k.box((0,.668,.723),(2.482,1.154,1.288),'lime')
    k.box((0,.664,.278),(2.54,1.191,.39),'stone')
    k.box((0,.663,.463),(2.576,1.218,.053),'quarry')
    for side in (-1,1):
        x = side*1.238
        for t in (-1,1):
            y=.667+t*.571
            k.box((x,y,.746),(.115,.117,1.309),'tar')
            k.box((x,y,.264),(.169,.168,.311),'sill')
            k.beam((x,y,.911),(x,y-t*.36,1.298),.085,.071,'oak')
            k.beam((x,y,.839),(x*.678,y,1.33),.072,.084,'oak')
        k.box((x,.665,1.31),(.135,1.406,.124),'oak')
        k.panel([(x,.021,1.336),(x,1.318,1.336),(x,.662,2.098)][::side],'honey')
        k.box((x,.665,1.526),(.076,.573,.331),'shade')
        for j in range(3):
            k.box((x+side*.057,.665,1.421+.105*j),(.096,.563,.049),'cut')
        for t in (-1,1):
            k.beam((x,.667+.646*t,1.331),(x,.667,2.065),.087,.082,'oak')
    # The far side faces the towpath. A strapped, soot-black louvre lets
    # the coal store breathe; the sign over it is a single forged shoe.
    k.box((-1.264,.662,.873),(.069,.805,.711),'shade')
    for j in range(5):
        k.box((-1.319,.668,.583+.131*j),(.087,.783,.084),'oak' if j%2 else 'cut')
    for s in (-1,1):
        k.box((-1.367,.662+.339*s,.866),(.039,.056,.735),'shade')
    k.box((-1.338,.662,.513),(.174,.968,.064),'sill')
    def shoe(i,r):
        t=2.394+i*.4606
        return -1.354,.662+r*cos(t),.928+r*sin(t)
    for j in range(10):
        k.extrude([shoe(j,.277),shoe(j,.185),shoe(j+1,.185),shoe(j+1,.277)],
                  (-.046,0,0),'moss_tile')
        if j in (0,2,7,9):
            k.box(shoe(j+.5,.225),(.119,.037,.035),'gold')
    for u in (-.84,.86):
        k.box((u,1.255,.843),(.57,.087,.536),'shade')
        for i in range(3):
            k.box((u+(i-1)*.161,1.306,.843),(.04,.059,.55),'cut')
        k.box((u,1.31,.551),(.657,.14,.068),'oak')
    for i in range(8):
        k.box(((i-3.5)*.116,1.277,.61),(.113,.092,1.048),'oak' if i%3 else 'cut')
    for s in (-1,1):
        k.box((s*.496,1.303,.656),(.084,.114,1.141),'tar')
        k.beam((s*.432,1.349,.984),(s*.045,1.349,.251),.042,.049,'shade')
    k.box((0,1.295,1.179),(1.141,.174,.117),'cut')
    k.box((0,1.375,.105),(1.116,.21,.113),'quarry')
    k.box((0,.67,1.319),(2.723,1.41,.131),'oak')
    def ridge(u,v):
        return 1.402*u,.665+v*.737,2.12-.823*abs(v)+.064*u*u
    roof(k,ridge,[-1.,-.5,0.,.5,1.],[-1.,-.51,0.,.51,1.],.078,material='umber_tile')


def monitor(k):
    # A second, lower crossing gable is *split* at the ridge. A raised
    # louvred lantern lets the heat out without surrendering the whole bay.
    x=.621
    for s in (-1,1):
        a=x+s*.643
        # Sit below the lowest section of the dip, including the outer
        # corner of the plate, not just the post centreline.
        k.box((a,-.611,1.107),(.116,1.543,.124),'tar')
        for y in (-1.224,-.463):
            k.box((a,y,.646),(.109,.115,.991),'oak')
            k.box((a,y,.207),(.228,.234,.244),'sill')
            k.box((a,y,.337),(.236,.239,.059),'quarry')
            k.beam((a,y,.786),(a,y+.277,1.15),.072,.078,'cut')
            k.beam((a,y,.853),(a-.291*s,y,1.184),.072,.081,'cut')
            k.box((a,y,1.071),(.157,.157,.091),'shade')
        k.beam((a,-1.224,1.179),(x,-1.224,1.764),.084,.094,'cut')
        def p(t,r):
            return x+r*s,-1.399+t*1.629,1.783-.856*r+.088*(2*t-1)**2
        for i in range(4):
            u,v=i/4,(i+1)/4
            tile=[p(u,.203),p(u,.786),p(v,.786),p(v,.203)][::s]
            k.panel(tile,'slate')
            k.panel([(a,b,z-.055) for a,b,z in tile[::-1]],'tar')
            k.beam(p(u,.786),p(v,.786),.062,.096,'cut')
            if i==0:
                k.beam(p(0,.191),p(0,.786),.078,.093,'oak')
        k.box((x+s*.204,-.619,1.762),(.042,1.487,.263),'shade')
        for j in range(2):
            k.box((x+s*.229,-.624,1.736+.103*j),(.074,1.502,.048),'cut')
        for j in range(4):
            k.box((x+s*.251,-1.319+.46*j,1.721),(.059,.07,.305),'tar')
        # The sill of the raised vent follows the dip in the street roof.
        # Fold the flashing down onto the first slates instead of leaving
        # a strip of daylight under the louvers.
        def fold(v):
            return x+s*.216,p(v,0)[1],1.684
        def toe(v):
            a,b,h=p(v,.309)
            return a,b,h+.014
        for j in range(4):
            t,u=j*.25,(j+1)*.25
            k.panel([fold(t),toe(t),toe(u),fold(u)][::s],'tar')
    k.box((x,-1.234,1.191),(1.411,.151,.127),'oak')
    k.box((x,-1.301,1.412),(.405,.084,.385),'shade')
    def cap(u,v):
        return x+v*.354,-.629+u*.773,2.063-.218*abs(v)+.061*u*u
    roof(k,cap,[-1.,-.35,.35,1.],[-1.,0.,1.],.066,material='moss_tile')
    def valley(t,s):
        r=.354*t
        a=x+s*r
        z=2.124-.218*t
        return a,.665-.737*(2.12+.064*(a/1.402)**2-z)/.823,z
    # A continuous saddle, flashed up against the rear pitch. The ridge
    # of the vent used to end in mid-air above the coal store.
    for s in (-1,1):
        a,b=valley(0.,s),valley(1.,s)
        p,q=cap(1.,0.),cap(1.,s)
        k.panel([p,q,b,a][::s],'moss_tile')
        k.panel([q,(q[0],q[1],1.435),b][::s],'tar')
        k.beam(a,b,.061,.069,'shade')
        k.beam(q,b,.047,.067,'shade')
    k.beam(cap(1.,0.),valley(0.,1),.093,.062,'clay')
    # The hot shop displays a hammer in relief above its open bay.
    k.box((x,-1.37,1.459),(.489,.059,.396),'tar')
    for s in (-1,1):
        k.box((x+s*.237,-1.402,1.454),(.036,.043,.404),'cut')
    k.beam((x-.118,-1.427,1.281),(x+.083,-1.427,1.587),.055,.046,'cut')
    k.beam((x-.077,-1.427,1.641),(x+.187,-1.427,1.469),.077,.104,'fossil')
    k.beam((x-.083,-1.427,1.646),(x-.037,-1.427,1.616),.087,.133,'stone')
    banner(k,1.26,-1.323,1.139,.266,.566)


def wheel(k):
    # An iron tyre on a pegged oak nave, sunk into the right-hand wall.
    def point(i,r,x):
        t=i*tau/12+.064
        return x,.671+r*cos(t),.677+r*sin(t)
    for i in range(12):
        for r,h,u,v,dye in [(.439,.534,1.303,1.303,'oak'),(.534,.534,1.303,1.418,'shade'),
                            (.534,.478,1.418,1.418,'moss_tile'),(.478,.439,1.418,1.418,'cut'),
                            (.439,.439,1.418,1.303,'oak')]:
            k.panel([point(i,r,u),point(i+1,r,u),point(i+1,h,v),point(i,h,v)],dye)
        if i%2==0:
            k.beam(point(i,.063,1.366),point(i,.457,1.366),.057,.07,'cut')
    for r,x,w,dye in [(.153,1.241,.182,'tar'),(.106,1.417,.051,'sill')]:
        k.extrude([point(i,r,x) for i in range(0,12,2)],(w,0,0),dye)


def anvil(k):
    # A broad foot on an end-grain stump. The curved horn points toward
    # the open hearth and clears the post, well inside the click footprint.
    x=.641
    y=-1.042
    def ring(r,h):
        return [(x+r*cos(i*pi/4),y+r*sin(i*pi/4),h) for i in range(8)]
    k.extrude(ring(.222,.076),(0,0,.361),'oak')
    for z in (.149,.354):
        k.extrude(ring(.234,z),(0,0,.043),'shade')
    k.box((x,y,.449),(.374,.255,.053),'moss_tile')
    k.box((x,y,.539),(.224,.174,.148),'shade')
    k.box((x+.031,y,.623),(.484,.222,.108),'moss_tile')
    k.box((x+.031,y,.676),(.489,.219,.023),'sill')
    k.extrude([(x-.413,y+.067,.671),(x-.201,y+.067,.578),(x-.201,y+.067,.672)],
              (0,-.134,0),'slate')


def bellows(k):
    """Iron-bound leather pleats under the cross-gable, nozzle to furnace."""
    # Both boards narrow at the pipe. A tilted top leaf opens around
    # that hinge; the alternating sections cast their own soft shadows.
    def rim(h,bulge):
        return [(.036+r*.895,-.634+w*bulge,.561+h*(.081+.354*r))
                for r,w in [(0.,-.077),(.532,-.221),(.864,-.222),(1.,-.115),
                            (1.,.115),(.864,.222),(.532,.221),(0.,.077)]]
    levels=[(0.,1.07,'oak'),(.128,1.07,'cut'),(.184,.913,'shade'),
            (.37,1.018,'oxblood'),(.51,.904,'tar'),(.68,1.019,'oxblood'),
            (.84,.901,'tar'),(.88,1.082,'cut'),(1.,1.082,'oak')]
    previous=None
    for h,w,tone in levels:
        row=rim(h,w)
        if previous:
            for i in range(8):
                k.panel([previous[i-1],previous[i],row[i],row[i-1]],tone)
        previous=row
    k.panel(previous,'oak')
    k.beam((-.242,-.634,.584),(.095,-.634,.604),.123,.114,'shade')
    for x in (.248,.798):
        k.box((x,-.634,.519),(.089,.529,.085),'tar')
        for s in (-1,1):
            k.box((x,-.634+s*.216,.276),(.074,.071,.407),'oak')
    k.beam((.705,-.634,.913),(1.19,-.634,1.105),.062,.073,'cut')
    k.beam((1.161,-.634,1.105),(1.146,-.832,.194),.023,.025,'tar')
    k.beam((1.146,-.832,.194),(1.043,-1.096,.143),.096,.051,'cut')


def build(k):
    plan=[(-1.483,-1.156),(-1.246,-1.483),(1.208,-1.483),(1.483,-1.223),
          (1.483,1.12),(1.182,1.483),(-1.313,1.483),(-1.483,1.234)]
    k.extrude([(x,y,0.) for x,y in plan],(0,0,.086),'sill')
    for i in range(6):
        k.box((.025+i*.217,-1.387,.083),(.209,.189,.042),'quarry' if i%3 else 'stone')
    rear_hall(k)
    hearth(k)
    monitor(k)
    wheel(k)
    anvil(k)
    bellows(k)
