"""Crescent tilecutters: earthen kiln, a star panel and the last empty sockets."""
from math import cos, sin, pi, tau

from bastion_standards import standard
from desert_oasis import _room, _shade, _wind
from guild_bench import bench, dividers
from siege_fittings import turn


def _kiln(k,x,y):
    # Tapered mud-brick kiln with a deep cool mouth for stacking the saggers.
    z=.021
    r=.544
    for h,t,m in ((.238,.56,'sill'),(.299,.572,'brick'),(.874,.478,'sand'),
                  (.997,.464,'terra'),(1.131,.38,'lime'),(1.298,.247,'clay'),
                  (1.405,.204,'sand'),(1.773,.156,'brick'),(1.811,.209,'lime'),
                  (1.883,.189,'clay')):
        k.drum((x,y,z),r,t,h-z,12,m)
        r,z=t,h
    k.drum((x,y,1.881),.138,.137,.015,12,'shade')
    k.box((x,y-.549,.427),(.488,.124,.476),'shade')
    k.arch((x,y-.577,.622),.237,.116,.18,'chalk',9,.151)
    k.extrude([(x+.238*cos(i*pi/9),y-.511,.62+.152*sin(i*pi/9)) for i in range(10)],
              (0.,-.101,0.),'shade')
    for s in (-1,1):
        k.box((x+s*.294,y-.571,.434),(.119,.164,.391),'lime')
        k.box((x+s*.292,y-.573,.611),(.136,.183,.088),'terra')
    k.box((x,y-.579,.178),(.825,.425,.272),'sand')
    for j in range(3):
        k.box((x,y-.648,.35+j*.083),(.427,.149,.061),'terra' if not j%2 else 'clay')
    for i in range(12):
        a=tau*i/12
        k.box((x+.481*cos(a),y+.481*sin(a),.94),(.078,.086,.101),'turquoise')
    dividers(k,x-.485,y-.049,1.022,.586,-pi*.5)


def _panel(k):
    # Glaze faces are individually inset and stand proud of the mortar bed.
    z=.906
    def p(u,h,lift=0.):
        return (u,.22*h-lift,z+h)

    k.extrude([p(-.608,-.608),p(.608,-.608),p(.608,.608),p(-.608,.608)],
              (0.,-.08,0.),'plaster')

    def shard(poly,m):
        u=sum(center[0] for center in poly)/len(poly)
        h=sum(center[1] for center in poly)/len(poly)
        pts=[(a*.922+u*.078,b*.922+h*.078) for a,b in poly]
        if sum(a*e-b*c for (a,b),(c,e) in zip(pts,pts[1:]+pts[:1]))<0:
            pts.reverse()
        k.extrude([p(a,b,.076) for a,b in pts],(0.,-.026,0.),m)

    def polar(r,i):
        return r*cos(i*pi/8),r*sin(i*pi/8)
    # The central knot and eight split rays. The lower bay is still being laid.
    for i in range(8):
        a=i*2
        axis=polar(.505,a)
        left,right=polar(.313,a-1),polar(.313,a+1)
        apex=polar(.155,a)
        shard([(0.,0.),polar(.151,a-2),apex],'honey' if i%2 else 'gold')
        shard([polar(.155,a-2),left,apex],'indigo')
        shard([apex,left,axis],'copper')
        if i!=6:
            shard([axis,right,apex],'turquoise')
            corner=(cos((a+1)*pi/8),sin((a+1)*pi/8))
            edge=tuple(.523*t/max(abs(j) for j in corner) for t in corner)
            shard([right,axis,edge],'indigo')
            shard([edge,right,polar(.505,a+2)],'clay')

    for i in range(8):
        a,b=-.595+.149*i,-.451+.149*i
        for t in (-1,1):
            m='turquoise' if i%3 else 'indigo'
            shard([(a,t*.528),(b,t*.528),(b,t*.59),(a,t*.59)],m)
            if i not in (0,7):
                shard([(t*.528,a),(t*.528,b),(t*.59,b),(t*.59,a)],m)
    for s in (-1,1):
        k.beam(p(s*.617,-.625,.04),p(s*.617,.643,.04),.087,.136,'oak')
        k.beam(p(s*.546,.318,-.011),(s*.546,.337,.114),.073,.076,'tar')
        k.box((s*.54,.042,.096),(.127,.856,.134),'tar')
        k.beam(p(s*.546,-.619,.039),(s*.54,-.251,.109),.115,.096,'cut')
        k.beam(p(-.681,s*.617,.046),p(.681,s*.617,.046),.143,.081,'cut')


def _vent(k,x,y,angle):
    # Two ranks of pierced, glazed lattice let the vapours out of the drying room.
    start=len(k.verts)
    k.box((0.,0.,.837),(.476,.063,.683),'shade')
    for s in (-1,1):
        k.box((0.,-.029,.837+s*.328),(.611,.143,.086),'plaster')
        k.box((s*.222,-.034,.84),(.072,.093,.623),'terra')
        for j in range(2):
            z=.702+j*.271
            k.beam((0.,-.047,z-.131),(.194*s,-.047,z),.045,.049,'turquoise')
            k.beam((.194*s,-.047,z),(0.,-.047,z+.131),.045,.049,'turquoise')
    k.box((0.,-.061,.838),(.047,.054,.589),'lime')
    turn(k,start,x,y,angle)


def glaziers(k):
    _room(k,.494,.781,1.595,.986,1.474,terrace=False)
    for s in (-1,1):
        k.box((.494+s*.764,.782,1.535),(.079,.993,.149),'lime')
        k.box((.494,.781+s*.453,1.528),(1.478,.073,.146),'sand')
        _vent(k,.494+.345*s,1.274,pi)
    _vent(k,1.289,.774,.5*pi)
    _wind(k,.948,.924,1.387,.487,2.486)
    k.door(.245,.287,.026,.375,.953)
    k.window(.902,.283,.45,.45,.632,'oak')
    _kiln(k,-.812,.629)
    _shade(k,(.788,-.941,1.376),(1.32,-.903,1.286),(.49,.32,1.454),(1.228,.311,1.526),.148,'linen')
    for x,y in ((.788,-.941),(1.32,-.903)):
        k.box((x,y,.099),(.092,.09,.157),'sand')
    k.box((1.041,-.929,1.119),(.622,.079,.089),'oak')
    standard(k,'desert_oasis',(1.059,-1.076,1.114),.373,.483)
    bench(k,1.021,-.479,.521,.479,.407,tool=False)
    for i in range(3):
        for j in range(3):
            k.box((.895+i*.131,-.476,.444+j*.034),(.117+.002*j,.286-.004*j,.036),
                  ('turquoise','clay','plaster')[i])
    start=len(k.verts)
    _panel(k)
    turn(k,start,-.123,-.718,-.323)
    k.pot(-1.166,-.643,.024,.171,.388,'turquoise')
    k.pot(-1.076,-.983,.024,.119,.268,'clay')
    # The remaining lozenges have been cut, ready to be bedded in lime.
    k.box((-.127,-1.173,.076),(.63,.288,.109),'oak')
    k.extrude([(-.403,-1.233,.128),(-.074,-1.246,.128),(-.27,-1.052,.128)],
              (0.,0.,.049),'turquoise')
    k.extrude([(-.068,-1.218,.128),(.147,-1.277,.128),(.149,-1.058,.128)],
              (0.,0.,.042),'indigo')
    k.box((-.018,.266,1.456),(.541,.144,.138),'oak')
    standard(k,'desert_oasis',(-.019,.118,1.451),.423,.553)
