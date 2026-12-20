"""Healers' quilted cupolas and the ropewalks with upturned wing tips."""
from math import cos, pi, sin, tau

from camp_kit import chest, rug
from camp_standards import guy, rope, tieback
from neighbours_steppe_nomad import _bench, _walls
from nomad_rites import pennon
from nomad_seats_lash import chain, hem, lathe, silk, stake
from steppe_nomad import _step, _rug, _span
from steppe_nomad_goods import _basket


def _botanist(k, level):
    # Felt stretched around bent willow. The curved shoulders project well
    # past the lattice; a diamond border is sewn into the quilted surface.
    x,y = -.091,.171
    base = (.04,.129,.191)[level]
    eave = (.634,.806,.994)[level]
    top = (1.396,1.778,2.114)[level]
    radius = (.739,.779,.812)[level]
    border = ('smoke','indigo','peacock')[level]
    n = 24
    def pt(i,r,z):
        a = tau*i/n
        return x+r*radius*sin(a),y-r*radius*.898*cos(a),z
    def ring(r,z):
        return [pt(i,r,z) for i in range(n)]
    k.drum((x,y,.031),.928*radius,.876*radius,base-.019,16,'tar')
    prev = ring(.884,base)
    for r,t,m in ((.873,.091,'oak'),(.865,.183,border),(.84,.756,'felt'),
                  (.84,.818,'wine'),(.858,1.,'linen')):
        upper = ring(r,base+(eave-base)*t)
        k.join(prev,upper,m)
        prev = upper
    for i in range(2,n,2):
        _span(k,pt(i,.89,base),pt(i,.879,eave),.041,'oak')
        if i+2<n:
            _span(k,pt(i,.897,base+.088),pt(i+2,.888,eave-.085),.027,'cut')
            if level:
                _span(k,pt(i,.894,eave-.085),pt(i+2,.899,base+.088),.023,'tar')
    section = [(.99,-.037),(1.038,.031),(1.043,.134),(1.028,.218),(.985,.369),
               (.901,.537),(.756,.691),(.604,.791),(.396,.874),(.231,.927),(.182,1.)]
    if level==2:
        # A second cap lifts the smoke ring off the shoulders of the tent.
        section[6:] = [(.706,.635),(.414,.673),(.444,.789),(.283,.956),(.182,1.)]
    def quilt(i,j):
        r,t = section[j]
        seam = .5+.5*cos(i*pi)
        dip = .033*seam*sin(pi*max(0.,t))
        return pt(i,r-dip,eave+t*(top-eave)-dip)
    for j,tone in enumerate(('tar',border,'honey',border,'linen','felt','linen','felt','linen',border)):
        upper = [quilt(i,j) for i in range(n)]
        k.join(prev,upper,tone)
        prev = upper
    for i in range(0,n,2):
        chain(k,[quilt(i,j) for j in (1,3,4,5,6,7,8,9,10)],.021,'oak' if i%4 else 'cut')
        # The triangular applique meets its neighbour at an actual seam.
        for a,b,c in ((i,i+1,i+1),(i+1,i+2,i+1)):
            points = []
            for u,j in ((a,2),(b,2),(c,4)):
                v,w,z = quilt(u,j)
                points.append((x+(v-x)*1.014,y+(w-y)*1.014,z+.011))
            k.sheet(points,'wine' if i%4 else 'honey')
    lathe(k,(x,y,top),(0,0,1),[(-.028,.163),(.022,.169),(.062,.141),(.074,.126)],
          ['cut','gold','tar'],12)
    k.drum((x,y,top+.073),.097,.097,.006,12,'shade')
    # A small dry threshold, not an extended awning obscuring the dome.
    front = y-radius*.799
    k.door(x,front,base+.012,.397,eave-base-.071)
    for side in (-1,1):
        u = x+side*.211
        _span(k,(u,front-.026,base),(u,front-.026,eave-.018),.055,'oxblood')
        _span(k,(u,front-.027,eave-.142),(u,front-.151,eave-.027),.041,'cut')
    k.box((x,front-.044,eave-.03),(.561,.212,.045),'oak')
    _step(k,x,front-.109,.442,level+1,(base+.006)/(level+1))
    if not level:
        rug(k,x,-.736,.419,.327,'wine')
    stake(k,(-.687,-.493,.027),(-.701,-.493,eave+.091),.037,'honey')
    _rug(k,-.698,-.51,eave+.056,.238,.364,'team')
    chest(k,-.667,-.74,medical=True,yaw=.063)
    if level:
        _bench(k,.54,-.644,.688,.346,.322)
        for i,mat in enumerate(('blossom','herb','straw')):
            u = .316+i*.223
            k.pot(u,-.662,.323,.102,.141+i*.029,'clay' if i!=1 else 'turquoise')
            k.shrub(u,-.661,.444+i*.029,.129,mat)
    else:
        _basket(k,.481,-.709,.037,.189,('sage','straw'))
        k.pot(.65,-.381,.037,.151,.238,'clay')
        k.shrub(.65,-.381,.244,.195,'blossom')
    if level:
        _basket(k,.766,-.229,.037,.163,('sage','straw'))
        for a in (-.206,.426):
            stake(k,(.791,a,.017),(.819,a,eave+.047),.037)
        rope(k,(.821,-.206,eave),(.821,.426,eave),.056,.027,'reed')
        for j in range(3):
            v = -.104+.192*j
            _span(k,(.816,v,eave-.026),(.816,v,eave-.184),.025,'cut')
            k.drum((.816,v,eave-.316),.078,.027,.171,6,'sage' if j%2 else 'leaf')
    if level==2:
        # Embroidered awning and hanging bronze lamps over the medicinal herbs.
        def stall(i,j):
            u,v = i/6,j/4
            return (.209+.697*u,-.377-.483*v,1.189-.109*v-.065*sin(u*pi)-.057*sin(v*pi))
        for i,m in enumerate(('peacock','peacock','honey','honey','peacock','peacock')):
            for j in range(4):
                k.sheet([stall(i,j),stall(i+1,j),stall(i+1,j+1),stall(i,j+1)],m)
        hem(k,lambda i:stall(i,4),6,.075,'indigo')
        for i in (0,6):
            chain(k,[stall(i,j) for j in range(5)],.039,'cut')
        for u in (.229,.857):
            stake(k,(u,-.559,.038),(u,-.562,1.131),.03,'gold')
            _span(k,(u,-.557,1.081),(u,-.838,1.077),.039,'cut')
            _span(k,(u,-.698,1.08),(u,-.698,.945),.014,'tar')
            lathe(k,(u,-.698,.936),(0,0,1),
                  [(-.143,.036),(-.121,.074),(-.047,.068),(0,.031)],
                  ['gold','amber','bronze'],7)


def _hank(k, x, y, z, length, tone):
    """A folded skein, tied twice around the waist."""
    def loop(i,r):
        a = i*tau/16
        return x+.074*r*cos(a),y+.023*sin(2*a),z+length*(r*sin(a)-1)*.5
    for i in range(16):
        k.sheet([loop(i,1),loop(i+1,1),loop(i+1,.757),loop(i,.757)],tone)
        _span(k,loop(i,1),loop(i+1,1),.022,'reed')
    for t in (.294,.376):
        _span(k,(x-.081,y-.018,z-length*t),(x+.081,y-.018,z-length*t),.025,'wine')


def _ropemaker(k, level):
    # Two outward-leaning lances draw a wing out on either side of the
    # family room. The ridge dips deeply at the centre, not at the eaves.
    base = (.041,.097,.163)[level]
    head = (.665,.845,1.034)[level]
    wing = (.476,.589,.695)[level]
    door = (.194,.212,.235)[level]
    _walls(k,.03,-.211,.718,.601,base,head,'wine',door,.392,head-base-.082)
    k.box((.03,.246,(base+.02)*.5),(1.285,1.02,base-.012),'tar')
    if level:
        _step(k,door,-.364,.416,level+1,(base-.016)/(level+1))
    rug(k,door,-.749,.392,.309,'indigo')
    def wingtip(i,j):
        u,v = i/8,j/5
        outer = abs(u)**2.4
        flare = .267*(1-abs(v))-.108*sin(pi*abs(v))
        return (.024+u*(.832-.074*abs(v)),.195+.652*v+.043*u,
                head+flare+wing*outer*(1-.667*abs(v))-.031*sin(i*pi/4)**2)
    for i in range(-8,8):
        for j in range(-5,5):
            t = max(-j-1,j)
            m = ('wine','felt','linen',('smoke','madder','wine')[level],'honey')[t]
            if abs(i+.5)>6.5:
                m = 'wine' if abs(i+.5)>7 else 'honey'
            elif t==2 and i%4 in (1,2):
                m = 'felt'
            k.sheet([wingtip(i,j),wingtip(i+1,j),wingtip(i+1,j+1),wingtip(i,j+1)],m)
    chain(k,[wingtip(i,0) for i in range(-8,9)],.051,'oak')
    for s in (-1,1):
        hem(k,lambda i:wingtip(i-8,5*s),16,.079,'wine')
        chain(k,[wingtip(i,5*s) for i in range(-8,9)],.03,'cut')
        for i in (0,4,8):
            if i==0 and s<0:
                continue
            chain(k,[wingtip(s*i,j) for j in range(-5,6)],.031,'cut')
        x,y,z = wingtip(8*s,0)
        stake(k,(x*.839,y,.03),(x,y,z+.064),.052,'honey')
        k.drum((x,y,z+.034),.051,0,.119,7,'gold')
        for j in (-5,5):
            a,b,h = wingtip(8*s,j)
            stake(k,(a,b,.029),(a,b,h+.047),.039,'cut')
            guy(k,(a,b,h),a*1.156,b*1.042)
            _span(k,(a,b,h-.162),(x,y,z-.034),.038,'tar')
    # Keep the fly above the lintel but below the high corner line.
    silk(k,.642,-.456,head+.043,.239,.338)
    _span(k,(.642,-.42,head+.043),(.642,-.173,head-.01),.041,'cut')
    # The winding stock: cross-braced legs, an axle and two flanges.
    for u in (-.792,-.213):
        for sign in (-1,1):
            _span(k,(u,-.67+sign*.141,.036),(u,-.67-sign*.034,.416),.046,'cut')
    _span(k,(-.906,-.67,.334),(-.113,-.67,.334),.062,'tar')
    lathe(k,(-.512,-.67,.334),(1,0,0),
          [(-.229,.198),(-.194,.198),(-.189,.139),(.193,.139),(.197,.198),(.234,.198)],
          ['oak','cut','reed','cut','oak'],12)
    for i in range(5):
        u = -.658+i*.073
        lathe(k,(u,-.67,.334),(1,0,0),[(-.017,.146),(.017,.146)],
              ['linen' if i%2 else 'straw'],10)
    _span(k,(-.884,-.671,.334),(-.884,-.806,.487),.038,'oak')
    _span(k,(-.877,-.804,.49),(-.968,-.804,.49),.044,'cut')
    k.pot(.687,-.683,.035,.144,.246,'clay')
    if level:
        for u in (-.853,-.128):
            stake(k,(u,-.564,.023),(u,-.564,head+.238),.029,'gold')
        _span(k,(-.903,-.564,head+.19),(-.062,-.564,head+.19),.056,'cut')
        for i,mat in enumerate(('linen','indigo','straw')):
            _hank(k,-.689+i*.209,-.589,head+.184,.381+.06*(i%2),mat)
    if level==2:
        x,y,z = wingtip(-8,0)
        pennon(k,(x,y,z+.061),(.614,-.132,-.188),.135,'wine',.603)
        # Wind curtain below the high wing. Its lower corner is tied to
        # the forward stake, outside the rope maker's work space.
        for s in (-1,1):
            a,b,c = wingtip(8*s,-5)
            tieback(k,(a,b,c-.042),(.826*s,.186,c+.217),.122,'wine','honey')
            _span(k,(a,b,c-.042),(.826*s,.186,c+.217),.044,'cut')


def build(k,variant):
    level, family = divmod(('tier1e','tier1f','v5','v6','tier3e','tier3f').index(variant),2)
    (_botanist,_ropemaker)[family](k,level)
