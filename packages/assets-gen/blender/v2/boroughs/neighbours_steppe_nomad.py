"""Domestic pitches in the wind fair: felt, carved ash and travelling trades."""
from math import cos, pi, sin, tau

from camp_kit import chest, desk, drum, rug
from camp_standards import guy, rope, tieback
from grain_felt import _sack
from nomad_rites import pennon
from nomad_rites_tack import bows
from nomad_seats_caravan import tilt
from nomad_seats_lash import chain, hem, lathe, scales, silk, stake
from siege_fittings import carriage
from steppe_nomad import _fly, _hearth, _lodge, _roll, _rug, _span, _step, _wheel
from steppe_nomad_goods import _basket


def _walls(k, x, front, back, half, base, head, band, door, width, height):
    """A rectangular, collapsible screen behind the stakes of a pitched fly."""
    ends = [(x-half,front),(x+half,front),(x+half,back),(x-half,back)]
    def ring(h):
        u = (h-base)/(head-base)
        return [(a+.017*sin(u*pi)*(a-x),b+.017*sin(u*pi)*(b-.2),h) for a,b in ends]
    lower = ring(base)
    for t,mat in ((.094,'tar'),(.162,band),(.68,'felt'),(.743,band),(.916,'linen'),(1.,'oak')):
        upper = ring(base+t*(head-base))
        k.join(lower,upper,mat)
        lower = upper
    for a,b in ends:
        stake(k, (a,b,base),(a,b,head+.018),.041,'cut')
    for side in (-1,1):
        u = x+side*(half+.019)
        for v,w in [(front,back),(back,front)]:
            _span(k, (u,v,base+.132),(u,w,head-.094),.036,'oak')
        a = door+side*(width*.5+.013)
        _span(k, (a,front-.049,base),(a,front-.049,base+height),.057,'oxblood')
    k.door(door,front-.041,base+.008,width,height)


def _bench(k, x, y, w, depth, z):
    for side in (-1,1):
        u = x+side*w*.381
        for sign in (-1,1):
            _span(k, (u,y+depth*.412*sign,.031),(u,y-depth*.307*sign,z-.019),.043,'oak')
    k.box((x,y,z-.032),(w,depth,.064),'cut')


def _dairy(k):
    # The smaller store stays cool: its smoke eye is covered and the flap
    # tied down. A split rail carries curds in cloth over the draining tubs.
    _lodge(k, -.211,.311,.036,.611,.682,.572,'indigo',n=12)
    _lodge(k, .628,.383,.036,.319,.446,.36,'madder',n=10,clerestory=True)
    k.dome((.628,.383,.891),.097,.09,8,'oxblood',rings=2)
    _rug(k, .628,.073,.48,.262,.356,'wine')
    rug(k, -.211,-.587,.421,.566,'indigo')
    for x in (.177,.844):
        stake(k, (x,-.559,.028),(x,-.478,1.021),.037,'honey')
        _span(k, (x,-.232,.037),(x,-.498,.793),.031,'cut')
    _span(k, (.112,-.493,.947),(.902,-.493,.947),.049,'tar')
    for i in range(3):
        x = .282+i*.216
        z = .602-.043*(i%2)
        rope(k, (x,-.495,.962),(x,-.536,z+.202),.013,.019,'reed')
        lathe(k, (x,-.534,z),(0,0,1),
              [(0,.044),(.039,.087),(.094,.097),(.17,.035),(.19,.038),(.219,.049)],
              ['felt','linen','linen','oak','felt'],7)
    _bench(k, .524,-.638,.708,.315,.31)
    for x in (.338,.673):
        k.drum((x,-.643,.31),.113,.143,.111,8,'oak')
        k.drum((x,-.643,.421),.128,.128,.006,8,'snow')
    _basket(k, -.691,-.71,.038,.166,('snow','linen'))
    k.pot(-.672,-.369,.038,.146,.319,'clay')
    stake(k, (-.836,-.252,.031),(-.792,-.228,1.394),.041,'gold')
    pennon(k, (-.791,-.229,1.308),(.548,-.012,-.131),.201,'team',.27)


def _wheelwright(k):
    # A spare tilt lies across the plot, supported by the same ash hoops
    # as the wheels on the bench. The exposed bow faces west.
    _walls(k, .012,-.167,.744,.668,.036,.729,'wine',.193,.386,.561)
    def point(i,j):
        u, a = i/8, j*pi/10
        r = .565-.027*sin(2*pi*u)**2
        return (-.854+1.725*u, .276-r*cos(a),
                .717+.611*sin(a)-.051*sin(u*pi)**2-.02*sin(u*4*pi)**2)
    for i in range(8):
        for j in range(10):
            colour = 'wine' if j in (0,9) else 'honey' if j in (1,8) else 'felt'
            k.sheet([point(i,j),point(i+1,j),point(i+1,j+1),point(i,j+1)],colour)
    for i in range(0,9,2):
        chain(k,[point(i,j) for j in range(11)],.043,'oak' if i%4 else 'cut')
        if i in (0,8):
            x,_,z = point(i,0)
            centre = (x,.276,z)
            for j in range(10):
                k.sheet([centre,point(i,j),point(i,j+1)],'felt' if j in (2,7) else 'smoke')
            for j in range(0,11,2):
                _span(k, centre,point(i,j),.033,'oak')
            lathe(k, centre,(1,0,0),[(-.067,.063),(.067,.063)],['honey'],8)
    for j in (0,10):
        chain(k,[point(i,j) for i in range(9)],.059,'tar')
        for i in (0,8):
            x,y,z = point(i,j)
            stake(k, (x*.989,y,.025),(x,y,z+.038),.042,'honey')
    # A large wheel leans on the rail; its smaller mate rests on a prop.
    _bench(k, -.491,-.476,.636,.358,.307)
    _span(k, (-.863,-.436,.329),(-.151,-.439,.329),.066,'tar')
    start = len(k.verts)
    _wheel(k,0,0,.326)
    for i in range(start,len(k.verts)):
        x,y,z = k.verts[i]
        k.verts[i] = (-.53+y,-.818-x+.382*z,z)
    _wheel(k, .724,-.596,.227)
    _span(k, (.623,-.319,.039),(.698,-.632,.282),.049,'oak')
    _span(k, (.616,-.218,.664),(.616,-.329,.674),.036,'tar')
    _rug(k, .612,-.322,.675,.227,.346,'team')
    rug(k, .193,-.546,.419,.603,'wine')
    k.pot(-.107,-.334,.038,.086,.171,'iron')


def _bowyer(k):
    # An A-frame in two wings with a scooped spine. The lance tips cross
    # high above the awning; there is no roof post in the walk to the door.
    _walls(k, .111,-.246,.659,.391,.037,.643,'indigo',.137,.382,.541)
    def at(side, i, j):
        t,v = i/6,j/6
        return (.111+side*t*(.721+.046*v*v),-.369+1.196*v,
                1.412-.139*sin(pi*v)-t*.927-.106*sin(pi*t)-.029*t*sin(v*pi*3)**2)
    for side in (-1,1):
        for i,colour in enumerate(('wine','linen','felt','felt','indigo','honey')):
            for j in range(6):
                k.sheet([at(side,i,j),at(side,i+1,j),at(side,i+1,j+1),at(side,i,j+1)],colour)
        for j in (0,6):
            a = at(side,6,j)
            stake(k, (a[0],a[1],.037),a,.034,'cut')
            chain(k,[at(side,i,j) for i in range(7)],.043,'oak')
            _span(k, at(side,1,j),(.111-side*.09,a[1],1.516),.038,'cut')
            for i in range(6):
                k.sheet([(.111,a[1],.581),at(side,i,j),at(side,i+1,j)],'felt')
            guy(k, a,a[0]+side*.063,a[1]+(.064 if j else -.074))
        hem(k,lambda j:at(side,6,j),6,.066,'wine')
    _span(k, (.111,.827,.558),at(1,0,6),.041,'cut')
    chain(k,[at(1,0,j) for j in range(7)],.048,'tar')
    _span(k, (-.484,-.378,.594),(.704,-.378,.594),.059,'oak')
    _rug(k, .428,-.395,.64,.196,.295,'team')
    start = len(k.verts)
    bows(k)
    for i in range(start,len(k.verts)):
        x,y,z = k.verts[i]
        k.verts[i] = (.327+.918*x,.022+.897*y,.036+.894*z)
    _hearth(k, .759,-.69)
    rug(k, .137,-.578,.364,.494,'indigo')


def _factor(k):
    # A single steep crown with loose forward corners. The balance pans
    # project beyond the short side of the shelter into the light.
    _walls(k, -.048,-.193,.694,.592,.048,.994,'oxblood',.226,.413,.751)
    corners = [(-.869,-.576,.938),(-.138,-.479,1.095),(.806,-.553,1.143),
               (.806,.797,1.032),(-.847,.842,1.061)]
    peak = (-.268,.221,1.682)
    _fly(k,peak,corners,braid='bluecloth')
    for x,y,z in corners:
        stake(k, (x*.976,y,.031),(x,y,z+.046),.046,'gold')
        if abs(x)>.6:
            guy(k,(x,y,z),x*1.084,y*1.083)
    _span(k, peak,(-.268,.221,1.889),.049,'cut')
    pennon(k, (-.268,.221,1.839),(.621,.039,-.083),.144,'wine',.316)
    _bench(k,-.527,-.677,.814,.358,.312)
    scales(k, -.508,-.691,.312,.568)
    _sack(k, -.717,-.361,.047,.149)
    _sack(k, -.4,-.334,.047,.127)
    _basket(k, .602,-.766,.041,.149,('spice','straw'))
    _basket(k, .571,-.418,.041,.142,('linen','honey'))
    _rug(k, .764,-.584,1.107,.279,.489,'team')
    rug(k, .226,-.531,.447,.683,'wine')


def _scribe(k):
    # The scribe travels with a hood from a charter wagon, but only
    # needs a narrow writing desk and a stair that can be folded away.
    x = -.147
    base = carriage(k,x,.208,1.201,.913,.203,wood='tar')
    k.box((x,.211,base+.034),(1.083,1.312,.069),'oak')
    _walls(k,x,-.37,.819,.467,base+.068,1.159,'indigo',x,.434,.621)
    first = len(k.verts)
    tilt(k)
    for i in range(first,len(k.verts)):
        a,b,c = k.verts[i]
        k.verts[i] = x+.611*a,.018+.746*b,.05+c*.786
    _step(k, x,-.484,.502,4,(base+.025)/4)
    for s in (-1,1):
        # The hood's iron hoops terminate in a socket on the side rails.
        k.box((x+s*.505,.214,base+.078),(.082,1.426,.119),'tar')
        u = x+s*.312
        _span(k, (u,-.886,.062),(u,-.39,base+.084),.059,'tar')
        _span(k, (u,-.858,.359),(u,-.391,base+.414),.038,'cut')
        for y,z in [(-.866,.079),(-.415,.403)]:
            stake(k, (u,y,z),(u,y,z+.362),.032,'gold')
    _span(k, (x,-.482,1.767),(x,-.482,2.115),.043,'tar')
    k.drum((x,-.482,2.074),.049,.016,.078,7,'gold')
    pennon(k, (x,-.482,2.042),(.576,-.137,-.062),.178,'team',.74)
    desk(k,.582,-.659,-.097)
    chest(k,.742,.553,yaw=-.054)
    _roll(k,-.693,-.676,.033,.143,'wine')


def _silkhouse(k):
    # Two pitched sections share a curved valley. The closed sleeping
    # chamber sits behind a walk-in display of fringed sample blankets.
    _walls(k, .016,-.121,.731,.624,.189,1.082,'wine',-.177,.452,.739)
    k.box((.016,.304,.112),(1.366,.966,.16),'tar')
    for j in range(4):
        k.box((-.177,-.176-j*.116,.162),(.603,.111,.052),'cut' if j==3 else 'oak')
    _step(k, -.177,-.673,.577,2,.072)
    for x in (-.404,.051):
        _span(k, (x,-.574,.149),(x,-.574,.033),.066,'tar')
    west, east = (-.422,.195,1.701),(.429,.18,1.933)
    a,b,c,d = (-.884,-.523,1.152),(.038,-.553,1.301),(.854,-.456,1.107),(.867,.795,1.159)
    e,f = (.032,.841,1.21),(-.822,.828,1.081)
    _fly(k, west,[a,b,e,f],(1,),'wine')
    _fly(k, east,[b,c,d,e],(3,),'madder')
    for x,y,z in (a,c,d,f):
        stake(k,(x*.984,y,.026),(x,y,z+.054),.048,'gold')
        _span(k,(x,y,z-.266),(x*.709,y*.688,z+.036),.042,'oak')
    for x,y,z in (west,east):
        k.drum((x,y,z+.096),.044,0,.121,7,'gold')
    # Drapery is hung from its own rail; the entrance remains in shade.
    _span(k, (.123,-.669,1.018),(.898,-.669,1.018),.062,'tar')
    for x in (.166,.862):
        stake(k,(x,-.673,.031),(x,-.669,1.107),.036)
    for x,w,h,tone in ((.29,.197,.544,'indigo'),(.509,.213,.662,'wine'),(.738,.212,.473,'team')):
        silk(k,x,-.692,.994,w,h,tone)
    tieback(k, (-.844,-.562,1.079),(-.358,-.572,1.097),.094,'madder','linen')
    _span(k, (-.862,-.548,1.093),(-.324,-.548,1.114),.043,'cut')
    _roll(k,-.638,-.621,.039,.092,'honey')
    _roll(k,-.855,-.612,.036,.107,'bluecloth')
    _roll(k,-.742,-.615,.206,.099,'wine')
    k.pot(.723,-.159,.038,.137,.347,'celadon')


def _drummer(k):
    # A raised smoke ring carried on eight short staves. Its second bell
    # of pleated felt is bound to the tent rather than to the drum stand.
    x,y = .213,.215
    _lodge(k,x,y,.173,.681,.766,.631,'wine',eye=.269)
    k.drum((x,y,.031),.688,.667,.145,16,'tar')
    k.drum((x,y,.129),.697,.697,.044,16,'cut')
    _step(k,x,-.53,.474,3,.043)
    def spoke(i,j):
        radius,z = ((.186,1.556),(.206,1.757),(.291,1.71),(.354,1.751),
                    (.309,1.823),(.246,1.868),(.159,1.985),(.101,2.069))[j]
        a = i*tau/24
        wave = .029*cos(i*tau/3) if 1<j<6 else 0.
        return (x+radius*cos(a),y+radius*sin(a),z+wave)
    for i in range(24):
        for j,tone in enumerate(('shade','oak','wine','gold','felt','linen','indigo')):
            k.sheet([spoke(i,j),spoke(i+1,j),spoke(i+1,j+1),spoke(i,j+1)],tone)
        if not i%3:
            _span(k,spoke(i,0),spoke(i,1),.043,'cut')
            chain(k,[spoke(i,j) for j in range(1,8)],.024,'oak')
    k.drum((x,y,2.061),.121,.106,.085,12,'gold')
    k.drum((x,y,2.145),.078,.079,.008,12,'shade')
    # The stretched drum heads dry under a lean-to. Do not run a guy
    # through the approach from the road to the raised felt threshold.
    def shade(i,j):
        t,v = i/6,j/5
        return (-.911+.609*t,-.728+1.238*v,
                .967+.146*t-.095*sin(v*pi)-.157*sin(t*pi)+.118*v)
    for i,mat in enumerate(('wine','honey','indigo','indigo','linen','wine')):
        for j in range(5):
            k.sheet([shade(i,j),shade(i+1,j),shade(i+1,j+1),shade(i,j+1)],mat)
    for i in (0,6):
        for j in (0,5):
            a,b,z = shade(i,j)
            stake(k,(a,b,.033),(a,b,z+.036),.044,'gold')
        chain(k,[shade(i,j) for j in range(6)],.039,'cut')
    hem(k,lambda i:shade(i,0),6,.112,'madder')
    drum(k,-.608,-.504,.218)
    chest(k,-.688,.097,yaw=-.319)
    _span(k, (.591,-.273,.894),(.637,-.547,.891),.043,'cut')
    silk(k,.674,-.567,.894,.304,.468)
    k.pot(.698,-.651,.037,.16,.272,'turquoise')


def build(k,variant):
    {'tier1b':_dairy, 'tier1c':_wheelwright, 'tier1d':_bowyer, 'v4':_factor,
     'tier3b':_scribe, 'tier3c':_silkhouse, 'tier3d':_drummer}[variant](k)
