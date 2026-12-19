"""Signal pavilion, sun mirror and plated monitor of three different headlands."""
from math import cos, sin, tau, pi

from bastion_battery import battery, belt, hinged, parapet
from bastion_standards import standard
from east_asia_roofs import lamp, post, screen, tiles
from harbor_ordnance import gun, hatch, hawsers, light
from meso_sun_stone import pier, taper
from siege_fittings import axle, coil, turn


def _dragon(k,x,y,z,yaw,s):
    # Two swept horns and a pair of bronze brows flank the open muzzle.
    gun(k,x,y,z,yaw,s,wood='oxblood',sleeve='moss_tile')
    start=len(k.verts)
    for t in (-1,1):
        k.beam((t*.076,-.505,.617),(t*.127,-.312,.645),.058,.061,'copper')
        k.beam((t*.127,-.311,.634),(t*.167,-.236,.699),.047,.038,'gold')
        k.beam((t*.125,-.403,.518),(t*.097,-.496,.579),.062,.076,'copper')
        axle(k,t*.14,-.444,.557,.073,.043,'gold',6)
        axle(k,t*.173,-.444,.557,.037,.026,'tar',6)
        k.beam((t*.119,-.479,.441),(t*.16,-.271,.407),.041,.042,'gold')
    k.beam((0.,-.139,.552),(0.,-.398,.619),.042,.049,'copper')
    for i in range(start,len(k.verts)):
        u,v,w=k.verts[i]
        k.verts[i]=u*s,v*s,z+w*s
    turn(k,start,x,y,yaw)


def _pavilion(k):
    for u in (-.715,.609):
        for y in (.162,.719):
            post(k,u,y,.894,1.973,.106,ornate=y<.4)
        k.box((u,.438,1.899),(.113,.823,.098),'oak')
        k.box((u,.44,1.134),(.105,.461,.396),'plaster')
        k.box((u,.44,1.336),(.15,.557,.064),'oxblood')
    k.box((-.047,.73,1.362),(1.305,.134,.928),'plaster')
    for s in (-1,1):
        start=len(k.verts)
        screen(k,0.,0.,1.172,.46,.477)
        turn(k,start,-.052+s*.357,.797,pi)
        k.box((-.057+s*.271,.737,1.354),(.073,.181,.837),'oxblood')
    for v in (.132,.757):
        k.box((-.055,v,1.895),(1.636,.129,.118),'oxblood')
        k.box((-.056,v,1.96),(1.759,.149,.041),'cut')
    # The port gong hangs free of the shutters behind it.
    k.beam((-.251,.527,1.975),(-.251,.527,1.799),.027,.027,'tar')
    for r,h,z,m in ((.078,.05,1.775,'gold'),(.109,.166,1.614,'copper'),
                    (.151,.065,1.559,'gold')):
        k.drum((-.251,.527,z),r,r*.79 if r<.15 else r*.62,h,10,m)
    k.drum((-.251,.527,1.511),.051,.036,.103,7,'iron')
    tiles(k,(-.039,.44,1.993),1.808,1.025,.413,.122,'slate',gilt=True)
    for u in (-.618,.607):
        lamp(k,u,.044,1.903,.302)
    standard(k,'east_asia',(-.883,.424,1.897),.417,.642,(0.,-1.))


def dawn(k):
    plan=[(-.891,-.69),(-.603,-.827),(.571,-.827),(.912,-.589),
          (.945,.644),(.752,.878),(-.77,.878),(-.955,.711)]
    faces=battery(k,plan,[(.024,1.,''),(.21,.997,'sill'),(.386,.92,'stone'),
                          (.739,.92,':sill'),(.814,.972,'quarry'),(.92,.939,'stone')],
                  (0,2,0,2,0,0,0,2))
    parapet(k,plan,.915,.895,'plaster',rise=.165,deep=.126,cap='coal')
    _pavilion(k)
    _dragon(k,.121,-.235,.919,.296,1.251)
    for i in (0,2):
        f=faces[i]
        f.bar(k,0.,-.004,1.083,.271,.195,.374,'plaster')
        f.bar(k,0.,-.006,1.293,.313,.232,.083,'slate')
    faces[1].hang(k,'east_asia',.857,.407,.559,out=.123,u=-.187)
    hinged(k,faces[5],0.,.028,.391,.661,out=.03,frame='oxblood')
    hawsers(k,faces[7],-.19,.411,.565,out=-.09)
    hatch(k,-.544,-.379,.925,w=.278,d=.263)
    for i in (0,2):
        f=faces[i]
        f.bar(k,0.,.062,.453,.078,.097,.767,'tar')
        for h in (.218,.687):
            f.bar(k,0.,.077,h,.095,.112,.055,'cut')
    for i in (3,7):
        f=faces[i]
        for u in (-.318,.364):
            k.beam(f(u,-.011,.67),f(u,.016,.811),.093,.099,'oxblood')
            f.bar(k,u,.016,.813,.135,.079,.069,'cut')


def _mirror(k):
    # A raised copper heliograph, its stepped square rays bolted to the four
    # corners of the frame. The reverse is a disk of dark timber, not gold.
    x,y,z=-.17,.446,1.983
    start=len(k.verts)
    for side in (-1,1):
        k.box((side*.337,0.,1.79),(.091,.119,.603),'tar')
        k.box((side*.337,0.,2.052),(.129,.153,.084),'jade')
        k.beam((side*.312,.174,1.498),(side*.332,0.,2.018),.073,.084,'cut')
    axle(k,0.,0.,z,.873,.056,'gold')
    def ring(r,v):
        return [(r*cos(i*tau/16),v,z+r*sin(i*tau/16)) for i in range(16)]
    a=ring(.238,.086)
    k.panel(a[::-1],'oak')
    for r,v,m in ((.322,.057,'tar'),(.325,-.039,'jade'),(.271,-.056,'gold'),
                  (.258,-.026,'cut'),(.135,-.011,'honey'),(.079,-.061,'gold')):
        b=ring(r,v)
        k.join(a,b,m)
        a=b
    k.panel(a,'amber')
    for s in (-1,1):
        k.beam((s*.235,.069,z-.164),(-s*.235,.069,z+.164),.035+.006*s,.046,'cut')
        k.box((s*.332,.013,1.611),(.149,.197,.164),'sand')
        k.box((s*.333,.011,1.692),(.167,.218,.049),'jade')
    tapered=[(-.375,.098,1.59),(.378,.098,1.59),(.329,.098,1.737),(-.324,.098,1.737)]
    k.extrude(tapered,(0.,-.201,0.),'chalk')
    for i in range(8):
        a=i*tau/8
        e=.467 if not i%2 else .389
        def ray(r,w):
            return r*cos(a)-w*sin(a),.048,z+r*sin(a)+w*cos(a)
        k.extrude([ray(.297,-.052),ray(e,-.042),ray(e,.042),ray(.297,.052)],
                  (0.,-.103,0.),'gold' if i%2 else 'sand')
    turn(k,start,x,y,-.353)


def _feathers(k,x,y,z,turning):
    gun(k,x,y,z,turning,1.079,sleeve='iron',trim='copper',wood='cut')
    start=len(k.verts)
    # Mineral-green steps run up the cheeks of the pivot. A bundle of three
    # short vanes around each bolt makes this battery read as a dart launcher.
    for s in (-1,1):
        for j in range(3):
            u=s*(.229+j*.026)
            k.beam((u,.023-j*.057,.249),(u,.176-j*.069,.536-j*.046),
                   .069,.047,'jade' if j!=1 else 'gold')
    point=(0.,-.738,.63)
    ring=[(.063*cos(i*tau/4),-.601,.586+.065*sin(i*tau/4)) for i in range(4)]
    k.panel(ring[::-1],'sill')
    for i in range(4):
        k.panel([ring[i-1],ring[i],point],'iron' if i%2 else 'sill')
    k.beam((0.,-.389,.523),(0.,-.617,.594),.051,.05,'oak')
    for i in range(start,len(k.verts)):
        u,v,w=k.verts[i]
        k.verts[i]=(u,v,w+z)
    turn(k,start,x,y,turning)


def sun(k):
    plan=[(-.954,-.634),(-.694,-.627),(-.634,-.861),(.616,-.861),
          (.688,-.616),(.94,-.611),(.932,.799),(.716,.898),(-.921,.88)]
    faces=battery(k,plan,[(.024,1.,''),(.199,.99,'sill'),(.313,.915,'lime'),
                          (.41,.94,'sill'),(.715,.873,'sand'),(.797,.94,'jade'),
                          (.866,.942,'fossil')],[0]*len(plan))
    belt(k,plan,.85,.908,.107,.154,'lime',cap='chalk')
    for x in (-.674,.651):
        taper(k,x,-.483,.862,.361,.267,.369,'lime')
        taper(k,x,-.493,1.22,.384,.272,.086,'fossil',.011,.019)
        taper(k,x,-.501,1.298,.277,.191,.077,'jade',.017,.022)
    for u in (-.674,.516):
        for v in (.193,.666):
            pier(k,u,v,.86,.582,.161)
    taper(k,-.075,.431,1.411,1.554,.793,.109,'jade',-.024)
    taper(k,-.075,.435,1.511,1.632,.839,.077,'fossil',.016)
    _mirror(k)
    _feathers(k,.103,-.227,.865,.22)
    standard(k,'meso_sun',(-.926,.422,1.507),.391,.563,(0.,-1.))
    faces[2].hang(k,'meso_sun',.809,.41,.531,out=.104,u=-.182)
    hinged(k,faces[7],-.135,.033,.382,.625,out=.014)
    hawsers(k,faces[8],.288,.514,.578,out=-.081)
    for x in (-.442,.461):
        k.beam((x,-.857,.164),(x,-.789,.821),.099,.109,'tar')
        for i in range(2):
            k.box((x,-.863+i*.04,.243+.368*i),(.137,.107,.066),'reed')
    for u in (-.674,.516):
        k.box((u,.419,1.049),(.103,.591,.049),'oak')
        k.box((u,.421,1.175),(.103,.593,.044),'cut')
    for u in (-.494,-.322,.29):
        k.box((u,.692,1.082),(.076,.064,.465),'tar')
    for v in (1.062,1.214):
        k.box((-.08,.686,v),(1.174,.079,.055),'oak')


def _turret(k,x,y):
    # Iron cheeks and visor leave one broad firing port, not an overlaid slit.
    start=len(k.verts)
    k.drum((0.,0.,.779),.544,.572,.093,16,'iron')
    k.drum((0.,0.,.86),.521,.523,.098,16,'sill')
    k.drum((0.,0.,.945),.556,.572,.078,16,'iron')
    gun(k,0.,-.146,1.013,0.,1.156,twin=True,sleeve='smoke')
    def pt(i,r,h):
        a=-.263+i*(pi+.526)/12
        return r*cos(a),r*sin(a),h
    for i in range(12):
        for h,t,r,w,m in ((1.,1.132,.569,.577,'iron'),(1.132,1.622,.577,.551,'iron'),
                          (1.622,1.722,.551,.564,'sill')):
            a,b=pt(i,r,h),pt(i+1,r,h)
            c,d=pt(i+1,w,t),pt(i,w,t)
            k.panel([a,b,c,d],m)
            k.panel([pt(i,.534,t),pt(i+1,.534,t),pt(i+1,.534,h),pt(i,.534,h)],'tar')
            for j,s in ((i,1),(i+1,-1)):
                if j in (0,12):
                    k.panel([pt(j,.534,h),pt(j,r,h),pt(j,w,t),pt(j,.534,t)][::s],'sill')
        k.beam(pt(i,.575,1.101),pt(i,.557,1.679),.047,.044,'smoke')
        if i%2==0:
            for r,h in ((.579,1.071),(.558,1.577)):
                k.drum(pt(i,r,h),.037,.032,.075,6,'gold')
    # Bias the frontal edge of the blindage back towards the bearings.
    lid=[pt(i,.579,1.711) for i in range(13)]
    crown=[(.647*u,v*.829+.024,1.836) for u,v,_ in lid]
    k.extrude(lid,(0.,0.,.05),'iron')
    k.join([(u,v,h+.05) for u,v,h in lid],crown,'smoke')
    k.panel(crown,'iron')
    hatch(k,0.,.133,1.832,w=.354,d=.272,wood='sill')
    turn(k,start,x,y,.158)


def guild(k):
    plan=[(-.949,-.408),(-.631,-.772),(.572,-.772),(.934,-.411),
          (.924,.632),(.724,.865),(-.704,.865),(-.915,.632)]
    faces=battery(k,plan,[(.023,1.,''),(.187,.993,'sill'),(.268,.931,'iron'),
                          (.651,.931,':brick'),(.708,.963,'iron'),(.819,.969,'stone')],
                  (0,2,0,1,0,0,0,1))
    _turret(k,.269,-.147)
    # A caged light over a riveted brick magazine.
    x,y=-.521,.477
    for z,b,r,h,m in ((.794,.387,.392,.228,'iron'),(1.01,.361,.333,.759,'brick'),
                      (1.76,.336,.417,.126,'iron'),(1.882,.401,.418,.071,'sill')):
        k.drum((x,y,z),b,r,h,12,m)
    for z,r in ((1.196,.377),(1.681,.355)):
        k.drum((x,y,z),r,r,.054,12,'iron')
    for i in range(8):
        a=i*pi/4
        k.beam((x+.318*cos(a),y+.318*sin(a),1.917),
               (x+.291*cos(a),y+.291*sin(a),2.46),.043,.04,'iron')
    light(k,x,y,1.936,.169,wire='tar')
    k.drum((x,y,2.421),.342,.37,.069,12,'iron')
    k.drum((x,y,2.49),.37,.065,.313,12,'coal')
    k.drum((x,y,2.784),.083,.071,.122,8,'gold')
    for s in (-1,1):
        k.box((.462+s*.203,.574,1.03),(.088,.135,.449),'oak')
    axle(k,.459,.574,1.196,.641,.048)
    coil(k,.459,.574,1.196,.271,.143,'sill')
    faces[1].hang(k,'ironforge_guild',.741,.414,.556,out=.124,u=-.131)
    standard(k,'ironforge_guild',(-.926,.464,1.857),.376,.551,(0.,-1.))
    hinged(k,faces[5],-.233,.034,.327,.589,out=.011)
    hawsers(k,faces[7],.113,.532,.497,out=-.088)
    for i in (0,2):
        f=faces[i]
        for u in (-.147,.142):
            f.bar(k,u,.008,.468,.062,.122,.7,'iron')
            for h in (.277,.658):
                f.bar(k,u,.072,h,.039,.043,.045,'gold')
    for i in (3,5,7):
        f=faces[i]
        for u in (-.326,.309):
            f.bar(k,u,-.024,.874,.122,.125,.18,'tar')
            f.bar(k,u,-.026,.959,.163,.14,.044,'sill')
