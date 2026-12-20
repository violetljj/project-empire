"""Three sun courts. A straight timber gallery, a wind-scoop and a bridged stair."""
from math import sin, cos, tau
from bastion_armory import rack, scorpion
from bastion_battery import Front, battery, belt, hinged, parapet, stair, teeth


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


def sun_steps(k):
    from meso_sun_battery import ramparts
    ramparts(k)
