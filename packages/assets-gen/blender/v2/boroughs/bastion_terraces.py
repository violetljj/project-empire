"""Three sun courts. A straight timber gallery, a wind-scoop and a bridged stair."""
from math import sin, cos, tau
from bastion_armory import rack, scorpion
from bastion_battery import Front, battery, belt, hinged, parapet, stair, teeth
from bastion_standards import standard


def _command(k, deck):
    from east_asia_roofs import lamp, post, screen, tiles
    # A second raised passage overlooks the springald. The two swept eaves
    # share a ridge, but are separated by a dark band of clerestory shutters.
    k.box((0.,.632,deck+.066),(1.936,.831,.142),'stone')
    k.box((0.,.632,deck+.145),(2.011,.872,.061),'quarry')
    for s in (-1,1):
        for x in (-.872,-.292,.292,.872):
            post(k,x,.61+s*.324,deck+.169,deck+.917,.079,ornate=abs(x)>.4)
        k.box((0.,.61+s*.324,deck+.88),(2.146,.106,.104),'oxblood')
        x = s*.877
        k.box((x,.611,deck+.878),(.114,1.091,.087),'cut')
        lamp(k,x,.091,deck+.884,.286)
        screen(k,x,.612,deck+.187,.536,.446,side=s,paper='shade',wood='oxblood')
    screen(k,0.,.94,deck+.186,1.714,.616,paper='oak')
    tiles(k,(0.,.608,deck+.947),2.424,1.294,.304,.145,'slate',detail=1,hip=.354)
    k.box((0.,.619,deck+1.201),(1.628,.614,.352),'shade')
    for s in (-1,1):
        for i in range(-4,5):
            k.box((i*.191,.619+.321*s,deck+1.209),(.061,.048,.285),'oxblood')
        k.box((0.,.619+.323*s,deck+1.326),(1.84,.073,.065),'cut')
        k.box((.801*s,.619,deck+1.336),(.082,.794,.061),'oxblood')
    tiles(k,(0.,.621,deck+1.379),2.097,.985,.382,.083,'coal',detail=1,hip=.416,gilt=True)


def ports_of_jade(k):
    """Splayed brick corners, long descending firing gallery and a hipped command roof."""
    plan = [(-.798,-1.428),(.798,-1.428),(1.476,-.756),(1.45,1.091),
            (1.183,1.366),(-1.183,1.366),(-1.45,1.091),(-1.476,-.756)]
    deck, r = .957, .889
    faces = battery(k,plan,[
        (.026,1.,None), (.147,.992,'sill'), (.514,.879,'stone'), (.547,.865,'quarry'),
        (.856,.865,':stone'), (.914,.90,'chalk'), (deck,r,'quarry')
    ],[2,1,2,0,0,0,2,1])
    parapet(k,plan,deck,r,'chalk',rise=.237,cap='sill')
    for i,n in enumerate((3,2,4,1,5,1,4,2)):
        f = faces[i]
        teeth(k,f,deck+.237,n,'chalk','coal',depth=.163,rise=.161,fill=.637)
        if i % 2 == 0:
            for j in range(n):
                a = f.length*((j+.5)/n-.5)
                f.bar(k,a,.012,deck+.323,.049,.033,.119,'shade')
        if i in (0,2,6):
            f.hang(k,'east_asia',deck+.181,.417,.654)
    hinged(k,faces[4],.038,.052,.399,.662,frame='oxblood')
    _command(k,deck)
    stair(k, Front((-1.,.197),(1.,.197)),deck,.615,.287,0.,.447,.166,3)
    rack(k,-.559,.777,deck+.176)
    scorpion(k,-.122,-.539,deck,-.222,.786)


def _sentry(k, x, y, z):
    """Small domed shoulder. The wind scoop, not the dome, is the dominant tower."""
    k.drum((x,y,z-.012),.39,.331,.611,12,'sand')
    k.drum((x,y,z+.53),.345,.377,.059,12,'plaster')
    k.drum((x,y,z+.586),.377,.365,.049,12,'turquoise')
    k.drum((x,y,z+.625),.378,.408,.074,12,'fossil')
    for i in range(8):
        a = tau*i/8
        k.beam((x+.307*sin(a),y-.307*cos(a),z+.688),
               (x+.272*sin(a),y-.272*cos(a),z+.956),.082,.091,'chalk')
    k.drum((x,y,z+.94),.338,.349,.062,12,'cut')
    k.dome((x,y,z+.996),.337,.241,14,'slate',4)
    k.drum((x,y,z+1.218),.061,.027,.132,8,'gold')


def _merlons(k, f, base, count):
    """A stepped merlon sheds wind; each cap reduces to a small pyramidal tooth."""
    for i in range(count):
        pitch = f.length/count
        u = pitch*(i+.5)-f.length/2
        f.bar(k,u,-.078,base+.064,pitch*.736,.174,.142,'sand')
        f.bar(k,u,-.078,base+.164,pitch*.467,.163,.068,'lime')
        f.bar(k,u,-.078,base+.228,pitch*.245,.142,.072,'chalk')


def wind_court(k):
    from desert_oasis import _shade, _wind

    plan = [(-1.327,-1.246),(-.662,-1.432),(.662,-1.432),(1.327,-1.246),
            (1.462,-.571),(1.186,.133),(1.407,.975),(.883,1.452),
            (-.883,1.452),(-1.407,.975),(-1.186,.133),(-1.462,-.571)]
    deck,r = 1.036,.889
    faces = battery(k,plan,[
        (.029,1.,None),(.181,.993,'sill'),(.463,.90,'sand'),(.497,.887,'lime'),
        (.867,.887,':sand'),(.939,.91,'plaster'),(.968,.911,'turquoise'),(deck,r,'lime')
    ],[1,2,1,0,1,1,0,0,0,1,1,0],reveal='fossil',arch=True)
    parapet(k,plan,deck,r,'sand',rise=.156,cap='plaster')
    for i,f in enumerate(faces):
        if i not in (5,6,8,9):
            _merlons(k,f,deck+.156,max(1,round(f.length/.464)))
        if i in (3,11):
            f.hang(k,'desert_oasis',deck+.105,.419,.71)
        if i in (0,2,4,10):
            for s in (-1,1):
                f.bar(k,.187*s,.048,.919,.065,.229,.056,'tar')
    hinged(k,faces[7],.222,.058,.406,.663,frame='oak')
    # A protected reserve of shafts below the malqaf and a diagonal awning.
    _sentry(k,.803,.614,deck)
    k.box((-.776,.721,deck+.219),(.76,.758,.481),'sand')
    k.box((-.776,.721,deck+.463),(.813,.774,.065),'lime')
    _wind(k,-.856,.765,deck+.477,.481,deck+1.548)
    # A single open mitred lip over the four returns of the wind scoop.
    first = len(k.verts)
    belt(k,[(-1,-1),(1,-1),(1,1),(-1,1)],deck+1.533,.263,.103,.043,'chalk')
    for i in range(first,len(k.verts)):
        x,y,z = k.verts[i]
        k.verts[i] = x-.856, y+.765, z
    for i in range(3):
        k.box((-.993+i*.204,.292,deck+.329),(.039,.161,.049),'tar')
    stair(k, Front((-1.,.342),(1.,.342)),deck,-.648,.707,.0,.392,.487,7,'lime','sand')
    _shade(k,(-.402,-.286,deck+.949),(.767,-.18,deck+.773),
           (-.626,.641,deck+1.049),(.662,.494,deck+.957),.172,'madder')
    rack(k,.087,.424,deck)
    k.crate(.018,.788,deck,.375,.296,.283)
    k.pot(.464,.671,deck,.094,.287,'turquoise')
    scorpion(k,.178,-.695,deck,-.1,.677)


def _sun_disk(k, x, y, z, r):
    """Concentric boss between four hewn rays. It is part of the lintel."""
    def ring(a, d):
        return [(x+r*a*cos(tau*i/12),y-d,z+r*a*sin(tau*i/12)) for i in range(12)]
    row = ring(.86,0.)
    for a,b,m in [(.854,.036,'oxblood'),(.716,.055,'gold'),(.518,.046,'turquoise')]:
        high = ring(a,b)
        k.join(row,high,m)
        row = high
    k.panel(row,'gold')
    for dx,dz in [(1,0),(0,1),(-1,0),(0,-1)]:
        k.box((x+dx*r*1.095,y-.019,z+dz*r*1.095),
              (r*(.49 if dx else .58),.051,r*(.49 if dz else .58)),'gold')


def _solar_gate(k, deck):
    from meso_sun_stone import taper, pier
    # The paired gate leaves are set in a deep socket under a stone lintel.
    taper(k,0.,.784,deck-.012,1.949,.764,.751,'lime',.046)
    k.box((0.,.397,deck+.341),(.786,.091,.702),'shade')
    for s in (-1,1):
        k.box((s*.181,.345,deck+.342),(.312,.056,.671),'tar')
        for i in range(3):
            k.box((s*(.08+.089*i),.309,deck+.335),(.077,.028,.629),'oak')
        pier(k,s*.491,.323,deck,.697,.189,'turquoise')
        for h in (.194,.507):
            k.box((s*.181,.293,deck+h),(.337,.027,.056),'cut')
    taper(k,0.,.679,deck+.679,2.021,1.041,.237,'stone',-.091)
    k.box((0.,.684,deck+.933),(2.262,1.243,.071),'fossil')
    taper(k,0.,.699,deck+.963,2.157,1.116,.218,'lime',.084)
    for x in (-.781,.781):
        k.box((x,.151,deck+.803),(.491,.105,.086),'turquoise')
    k.box((0.,.127,deck+.826),(.502,.174,.435),'oxblood')
    _sun_disk(k,0.,.039,deck+.834,.166)
    # The high end stops are not another continuous temple ridge.
    for s in (-1,1):
        for j,w in enumerate((.326,.224)):
            k.box((s*(.786-.048*j),.334,deck+1.215+j*.103),(w,.385,.103),
                  'clay' if not j else 'chalk')


def sun_steps(k):
    from meso_sun_stone import stairs
    # Two forward batteries enfilade the exposed stair; do not close the top
    # of the stair with a parapet or cap this notch with a full square block.
    plan = [(-1.427,-1.398),(-.527,-1.398),(-.527,-.269),(.527,-.269),
            (.527,-1.398),(1.427,-1.398),(1.427,-.47),(1.257,-.47),
            (1.257,.29),(1.461,.29),(1.461,1.342),(-1.461,1.342),
            (-1.461,.29),(-1.257,.29),(-1.257,-.47),(-1.427,-.47)]
    deck,r = .94,.923
    faces = battery(k,plan,[
        (.024,1.,None),(.156,.988,'iron'),(.238,.94,'stone'),(.315,.961,'sill'),
        (.408,.908,'lime'),(.773,.908,':lime'),(.821,.941,'fossil'),
        (.873,.936,'jade'),(deck,r,'chalk')
    ],[1,0,0,0,1,1,0,0,0,1,3,1,0,0,0,1],reveal='stone')
    stairs(k,0.,-1.421,.042,.712,1.193,.9,9,.104)
    for i in (0,4,5,7,9,10,11,13,15):
        f = faces[i]
        # Return the long capstones up to the end faces of their neighbours.
        stop = .098 if i in (5,11) else -.098 if i in (9,15) else 0.
        f.bar(k,stop,-.092,deck+.071,f.length-2*abs(stop),.208,.151,'lime')
        teeth(k,f,deck+.147,5 if i == 10 else 2,'chalk','stone',rise=.176,fill=.652)
    for i in (7,13):
        faces[i].hang(k,'meso_sun',deck+.104,.406,.634)
    _solar_gate(k,deck)
    for s in (-1,1):
        # Paired defence platforms with bundles of projectiles and two
        # smaller mantlets, leaving a clear approach to the gate.
        rack(k,.716*s,-.161,deck,4)
        k.drum((.849*s,-.73,deck-.006),.246,.214,.116,8,'sill')
        scorpion(k,.849*s,-.73,deck+.11,s*.182,.558)
    standard(k,'meso_sun',(-.776,.019,deck+.766),.378,.511)
