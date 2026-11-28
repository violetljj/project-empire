"""Castle-age illuminated abbey and Lionheart charter school, after their M18 sheets."""

from math import ceil, cos, pi, sin, tau

from building_craft import Joinery, doorway, pennant
from gen_guilds import panel
from gen_royal import bell
from gen_wave4_civic import coursed_roof, rose
from landmark6_carving import cloth, hoop, stairs
from m9c_eco_helpers import _civic_window
from royal_masonry import battlement, clipped, place, spun


PAINT = {
    'abbey_lime': ('cebb96','stone'), 'abbey_sand': ('dbc6a1','stone'),
    'abbey_fawn': ('bba783','masonry'), 'abbey_rail': ('b27d62','masonry'),
    'lion_gray': ('a39e93','granite'), 'lion_light': ('bdb7a9','stone'),
    'lion_umber': ('908c85','stone'), 'slate_ash': ('607078','shingle'),
    'garden': ('637346','earth'), 'laurel': ('6c8054','bark'),
    'rose_ruby': ('a94335','glassruby'), 'rose_lapis': ('50808b','glassblue'),
    'lapis': ('405976','shingle'), 'roofsun': ('536e88','shingle'),
    'plaza': ('cbb89c','stone'),
}
LIME = ('abbey_lime','abbey_sand','abbey_lime','abbey_fawn','abbey_lime')
GRAY = ('lion_gray','lion_light','lion_gray','lion_umber','lion_gray')
SLATE = ('slateblue','roofsun','slateblue','slate_ash','lapis')
RED = ('clay','claylit','clay','claydark','clay')


def courses(g, point, width, height, tones, pitch=.113):
    """Running bond. Each header has eight bevelled arrises and a chipped top corner."""
    rows=max(1,round(height/pitch))
    cols=max(2,round(width/(pitch*2.05)))
    for row in range(rows):
        cuts=[0]+[(i+row%2*.5)/cols for i in range(cols+1) if 0<i+row%2*.5<cols]+[1]
        z0,z1=height*row/rows+.0016,height*(row+1)/rows-.0016
        for col,(a,b) in enumerate(zip(cuts,cuts[1:])):
            u0,u1=a+.0013/width,b-.0013/width
            chip=(.005+.003*(.5+.5*sin(col*7+row*3)))/width
            coords=((u0+chip,z0),(u1-chip,z0),(u1,z0+.006),(u1,z1-.006),
                    (u1-chip,z1),(u0+chip,z1),(u0,z1-.008),(u0,z0+.006))
            # Tile backs sit on the mortared core and never reach a silhouette.
            face=[point(u,z,0) for u,z in coords]
            front=[point((u0+u1)/2+(u-(u0+u1)/2)*.969,
                         (z0+z1)/2+(z-(z0+z1)/2)*.926,.009) for u,z in coords]
            g.solid(face+front,[(i,(i+1)%8,8+(i+1)%8,8+i) for i in range(8)]+[tuple(range(8,16))],
                    tones[(col*7+row*3+int(col*row/5))%len(tones)])


def dressed_wall(g,x,y,z,w,d,h,stone=LIME,pitch=.12):
    g.box(x,y,z,w,d,h,'mortar')
    for width,cx,cy,dx,dy in ((w,x,y-d/2,1,0),(d,x+w/2,y,0,1),
                              (w,x,y+d/2,-1,0),(d,x-w/2,y,0,-1)):
        def point(t,up,out):
            return (cx+(t-.5)*width*dx+dy*(out+.002),cy+(t-.5)*width*dy-dx*(out+.002),z+up)
        courses(g,point,width,h,stone,pitch)


def hip(g,x,y,z,r,h,n,rows,cols,tones):
    """Faceted turret roof. Stepped, overlapping slates taper towards a gilt crown."""
    spun(g,x,y,[(z-.048,r*.92),(z-.026,r),(z,r),(z+h,.012)],n,
         ['mortar','slateblue',tones[0]],pi/n)
    for side in range(n):
        a,b=(side+.5)*tau/n,(side+1.5)*tau/n
        def surface(t,v,lift):
            scale=r*(1-t)+.012*t+lift*.36+.016*(1-t)**5
            return (x+scale*((1-v)*cos(a)+v*cos(b)),y+scale*((1-v)*sin(a)+v*sin(b)),z+t*h+lift)
        for j in range(rows):
            c=max(1,ceil(cols*(1-j/rows)))
            cuts=[0]+[(k+.5*(j%2))/c for k in range(c+1) if 0<k+.5*(j%2)<c]+[1]
            for k,(p,q) in enumerate(zip(cuts,cuts[1:])):
                t,u=j/rows,(j+1)/rows
                low=[surface(t,p,.014),surface(t-.006,(p+q)/2,.014),surface(t,q,.014)]
                v=low+[surface(u,q,.004),surface(u,p,.004)]+[(a,b,c-.013) for a,b,c in low]
                g.solid(v,[(0,1,2,3,4),(0,5,6,1),(1,6,7,2),(2,7,3),(4,5,0)],
                        tones[(j*13+k*7+side*3)%len(tones)])
        g.stick(surface(0,0,.016),surface(.991,0,.006),.018,'lead',.009,n=5)
    spun(g,x,y,[(z+h-.028,.022),(z+h,.038),(z+h+.036,.025),(z+h+.12,.003)],10,
         ['bronze','gilt','giltlit'])


def gable(g,x,y,z,w,d,rise,tones,rows,cols,yaw=0):
    shell=Joinery()
    shell.front([(-w/2,z-.037),(w/2,z-.037),(0,z+rise-.017)],-d/2+.016,d-.032,'abbey_lime')
    place(g,shell,x,y,yaw=yaw)
    coursed_roof(g,x,y,z,w,d,rise,rows,cols,tones,'lead' if tones==SLATE else 'claylit',
                 yaw=yaw,pantile=tones==RED)


def moulding(g,x,y,z,width,radius,spring,rise,depth,stone):
    """Concentric archivolt cut into real tapered voussoirs with raised face bevels."""
    for i in range(17):
        a,b=(i+.012)*pi/17,(i+.988)*pi/17
        def stone_ring(outer,t):
            return [(x+(radius+rr)*cos(th),y+t,z+spring+(rise+rr)*sin(th))
                    for th,rr in ((a,outer),(b,outer),(b,width-outer),(a,width-outer))]
        g.rings([stone_ring(.004,0),stone_ring(0,.007),stone_ring(0,depth)],stone[i%len(stone)])
    for side in (-1,1):
        px=x+side*(radius+width*.5)
        spun(g,px,y+depth/2,[(z,width*.77),(z+.05,width*.77),(z+.066,width*.54),
             (z+spring-.074,width*.48),(z+spring-.045,width*.55),(z+spring,width*.75)],10,
             ['mortar',stone[1],stone[0],stone[1],stone[0]])


def street_arch(g,x,y,z,width,depth,spring,r,rise,top,tints):
    for side in (-1,1):
        g.box(x+side*(width*.5+r)/2,y+depth/2,z,width*.5-r,depth,top-z,tints[0])
    for j in range(12):
        a,b=j*pi/12,(j+1)*pi/12
        u,v=x+r*cos(a),x+r*cos(b)
        h,k=spring+rise*sin(a),spring+rise*sin(b)
        g.front([(u,h),(v,k),(v,top),(u,top)],y,depth,tints[0])
    moulding(g,x,y-.019,z,min(.038,(width/2-r)*.66),r,spring-z,rise,.044,tints)


def cloister(g,x,y,length,yaw,bays):
    wing=Joinery()
    w=length/bays
    for i in range(bays):
        px=(i+.5)*w-length/2
        street_arch(wing,px,0,.125,w,.082,.508,w*.405,.168,.756,('abbey_lime','suncut','abbey_rail'))
    for i in range(bays+1):
        px=i*w-length/2
        spun(wing,px,.042,[(.123,.051),(.160,.049),(.177,.035),(.444,.029),
              (.473,.039),(.490,.054),(.522,.055)],10,['suncut','ashlar','abbey_sand','ashlar','suncut','carved'])
    clipped(wing,0,.042,.753,length+.076,.143,.038,'carved',.009)
    # Narrow sheltered walk with a ceramic roof falling away from the garden.
    gable(wing,0,.105,.800,.282,length+.09,.099,RED,3,bays*4,pi/2)
    place(g,wing,x,y,yaw=yaw)


def herb_bed(g,x,y,w,d):
    clipped(g,x,y,.100,w,d,.080,'suncut',.015)
    clipped(g,x,y,.177,w-.026,d-.026,.015,'garden',.013)
    for i in range(8):
        cx=x+(i/7-.5)*(w-.08)
        cy=y+.018*sin(i*7)
        for j in range(5):
            a=tau*j/5+i
            leaf=[(cx,cy,.187),(cx+.045*cos(a)-.014*sin(a),cy+.032*sin(a)+.014*cos(a),.218),
                  (cx+.063*cos(a),cy+.049*sin(a),.246+.011*sin(i*4+j)),
                  (cx+.033*cos(a)+.015*sin(a),cy+.027*sin(a)-.015*cos(a),.225)]
            panel(g,leaf,(0,0,1),'laurel')


def polygon_wall(g,x,y,z,r,h,n,stone,pitch):
    spun(g,x,y,[(z,r),(z+h,r)],n,['mortar'],pi/n)
    for i in range(n):
        a,b=(i+.5)*tau/n,(i+1.5)*tau/n
        def point(t,up,out):
            return (x+(r+out+.001)*((1-t)*cos(a)+t*cos(b)),
                    y+(r+out+.001)*((1-t)*sin(a)+t*sin(b)),z+up)
        courses(g,point,2*r*sin(pi/n),h,stone,pitch)


def lantern(g,x,y,z):
    polygon_wall(g,x,y,z,.455,.359,8,LIME,.113)
    spun(g,x,y,[(z+.304,.449),(z+.325,.486),(z+.376,.481),(z+.397,.455)],8,
         ['abbey_rail','abbey_sand','suncut'],pi/8)
    for i in range(8):
        yaw=tau*i/8
        bay=Joinery()
        street_arch(bay,0,0,0,.350,.087,.320,.119,.137,.525,('abbey_sand','suncut','abbey_rail'))
        for s in (-1,1):
            spun(bay,.142*s,.01,[(.007,.033),(.049,.033),(.072,.024),(.266,.021),
                                  (.284,.029),(.317,.034)],9,['ashlar','suncut','abbey_lime','suncut','carved'])
        place(g,bay,x+.420*sin(yaw),y-.420*cos(yaw),z+.39,yaw)
    g.stick((x-.32,y,z+.817),(x+.32,y,z+.817),.048,'wood')
    bell(g,x,y,z+.610,.118)
    spun(g,x,y,[(z+.891,.442),(z+.918,.485),(z+.950,.496)],8,['suncut','abbey_rail'],pi/8)
    hip(g,x,y,z+.944,.526,.415,8,8,5,SLATE)


def build_eco(g):
    x,y=-.39,-.148
    clipped(g,0,0,.076,2.69,2.63,.046,'creamstone',.038)
    dressed_wall(g,x,y,.125,1.040,1.93,1.365,LIME,.119)
    gable(g,x,y,1.497,1.126,2.024,.413,SLATE,10,19)
    dressed_wall(g,x,.57,.126,1.828,.553,1.323,LIME,.124)
    gable(g,x,.57,1.457,.659,1.909,.378,SLATE,7,16,pi/2)
    for s in (-1,1):
        wall=x+s*.916
        _civic_window(g,wall+s*.015,.57,.573,.267,.605,s*pi/2,('glasshoney','glassruby'))
        for zz,hh in ((.270,.034),(1.267,.036),(1.415,.052)):
            clipped(g,wall,.57,zz,.071,.579,hh,'abbey_rail' if zz==1.267 else 'suncut',.007)
        for yy in (.347,.794):
            clipped(g,wall+s*.020,yy,.128,.087,.083,1.286,'abbey_sand',.011)
    for yy in (-.82,-.41,.005,.458):
        for s in (-1,1):
            xx=x+.531*s
            _civic_window(g,xx,yy,.921,.204,.402,s*pi/2,('glasshoney','glassruby'))
            clipped(g,xx,yy+.155,.202,.114,.082,1.210,'suncut',.010)
    fy=y-1.93/2
    stairs(g,x,-1.354,.077,.775,5,.053,.040)
    doorway(g,x,fy-.023,.254,.424,.648)
    for i in range(3):
        moulding(g,x,fy-.102+i*.029,.264,.038,.215+i*.039,.381,.239+i*.036,.069,LIME)
    rose(g,x,fy-.051,1.358,.248)
    for s in (-1,1):
        tx=x+s*.443
        clipped(g,tx,fy-.008,.120,.152,.202,1.349,'abbey_lime',.012)
        for j in range(4):
            clipped(g,tx,fy-.015,.202+j*.314,.165,.217,.053,'abbey_rail' if j%2 else 'carved',.009)
        cloth(g,tx,fy-.124,.594,.161,.433)
        g.pillar(tx,fy-.015,1.479,.108,.013,.173,'suncut',4,pi/4)
    # Stepped eastern apse projects past the transept below the crossing lantern.
    for z,r,h in ((.124,.391,.617),(.776,.320,.356)):
        polygon_wall(g,x,.939,z,r,h,10,LIME,.112)
        hip(g,x,.939,z+h,r+.038,.164,10,3,3,SLATE)
    lantern(g,x,.490,1.595)
    cloister(g,.701,-.804,1.089,0,4)
    cloister(g,1.221,-.267,1.098,pi/2,4)
    herb_bed(g,.710,-.467,.743,.131)
    herb_bed(g,.704,.121,.740,.119)
    spun(g,.702,-.161,[(.119,.165),(.152,.162),(.171,.136),(.257,.136),(.277,.160),(.310,.154),
                         (.310,.104),(.262,.104)],10,['ashlar','carved','abbey_lime','suncut','abbey_sand','suncut','mortar'])
    g.pillar(.702,-.161,.261,.104,.104,.003,'dusk',10)
    for py in (-.80,-.36,.08):
        _civic_window(g,x-.532,py,.352,.231,.379,-pi/2,('glassruby','glasshoney'))


def lion_face(g,x,y,z,r):
    """Cast medallion: swept locks around the cheeks, raised brow and a split muzzle."""
    def boss(cx,cz,rx,rz,proj,mat):
        rings=[[(x+r*(cx+rx*f*cos(t*tau/12)),y-d*r,z+r*(cz+rz*f*sin(t*tau/12)))
                for t in range(12)] for f,d in ((1,.03),(.93,proj*.67),(.64,proj),(.16,proj*1.08))]
        g.rings(rings,mat)
    g.stick((x,y+.051,z),(x,y+.008,z),r*2.01,'bronze',n=24)
    hoop(g,(x,y,z),(1,0,0),(0,0,1),r*1.045,r*.058,'giltlit',24)
    for i in range(16):
        a=i*tau/16
        def lock(rad,angle,depth):
            return (x+r*rad*cos(angle),y-r*depth,z+r*rad*sin(angle))
        p=[lock(.38,a-.19,.12),lock(.81,a-.24,.06),lock(.99,a-.12,.06),
           lock(.70,a+.13,.12),lock(.56,a+.01,.45)]
        g.solid(p,[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],'gilt' if i%4 else 'bronze')
    boss(0,.02,.51,.59,.39,'gilt')
    for s in (-1,1):
        boss(s*.405,.395,.173,.199,.37,'giltlit')
        boss(s*.193,.130,.161,.087,.46,'giltlit')
        boss(s*.183,.094,.074,.042,.49,'dusk')
        boss(s*.164,-.197,.217,.171,.56,'giltlit')
    boss(0,-.093,.147,.090,.63,'bronze')
    boss(0,-.386,.130,.103,.40,'gilt')


def tower(g,x,y,r,height):
    z=.132
    def rad(h):
        return r*(1.105-.105*min(1,h/.41))
    spun(g,x,y,[(z,rad(0)),(z+.41,rad(.41)),(height,r)],32,['mortar','mortar'])
    def face(t,h,out):
        a=t*tau
        return (x+(rad(h)+out+.001)*cos(a),y+(rad(h)+out+.001)*sin(a),z+h)
    courses(g,face,tau*r,height-z,GRAY,.109)
    for base,rr in ((.158,r*1.095),(.416,r*1.028),(1.221,r)):
        spun(g,x,y,[(base,rr),(base+.016,rr+.013),(base+.053,rr+.014),(base+.062,rr)],
             24,['lion_light','ashlar','lion_gray'])
    for i in range(14):
        a=tau*i/14
        part=Joinery()
        for j in range(3):
            clipped(part,0,-j*.019,height-.155+j*.051,.075+j*.005,.079+j*.037,.053,
                    ('lion_gray','lion_light','ashlar')[j],.010)
        place(g,part,x+r*sin(a),y-r*cos(a),yaw=a)
    spun(g,x,y,[(height-.029,r+.09),(height+.010,r+.09),(height+.035,r+.06),
                (height+.245,r+.058),(height+.263,r+.088)],32,
         ['ashlar','lion_light','lion_gray','lion_light'])
    for i in range(14):
        a=tau*i/14
        patch=Joinery()
        patch.front([(-.032,0),(.032,0),(.032,.064),(0,.091),(-.032,.064)],-.006,.008,'dusk')
        place(g,patch,x+(r+.061)*sin(a),y-(r+.061)*cos(a),height+.053,a)
    hip(g,x,y,height+.261,r+.120,.757,10,10,5,SLATE)
    for a in (-pi*.47,pi*.45,pi*.93):
        _civic_window(g,x+(r+.012)*sin(a),y-(r+.012)*cos(a),.784,.107,.309,a,('amber',))


def wall_walk(g,x,y,span,yaw):
    p=Joinery()
    dressed_wall(p,0,.01,.128,span,.126,.547,GRAY,.108)
    clipped(p,0,.010,.666,span+.025,.164,.052,'ashlar',.010)
    for i in range(7):
        xx=(i/6-.5)*(span-.06)
        clipped(p,xx,-.054,.129,.086,.145,.537,'lion_light',.013)
        for yy in (-.052,.066):
            p.stick((xx,yy,.691),(xx,yy,.943),.033,'oak')
        if i<6:
            end=xx+(span-.06)/6
            p.stick((xx,-.058,.711),(end,-.058,.913),.027,'oak')
            mid=(xx+end)/2
            p.front([(mid-.024,.334),(mid+.024,.334),(mid+.024,.475),
                     (mid,.512),(mid-.024,.475)],-.070,.010,'dusk')
            shield=Joinery()
            shield.front([(-.032,.047),(.032,.047),(.028,-.007),(0,-.043),(-.028,-.007)],0,.010,'team')
            place(p,shield,(xx+end)/2,-.088,.875)
    for s in (-1,1):
        p.box(0,s*.064,.922,span+.029,.039,.037,'oak')
    place(g,p,x,y,yaw=yaw)


def build_mil(g):
    clipped(g,0,0,.076,2.68,2.62,.060,'lion_gray',.045)
    for i in range(6):
        for j in range(6):
            xx,yy=(i-2.5)*.269,(j-2.5)*.206-.053
            clipped(g,xx,yy,.135,.264,.201,.015,('dust','plaza','ashlar')[(i+j*3)%3],.008)
    for s in (-1,1):
        wall_walk(g,s*1.185,.044,1.802,s*pi/2)
    # Tall charter hall closes the rear court. Its warm clay roof divides the cobalt turrets.
    dressed_wall(g,0,.846,.133,2.223,.673,1.373,GRAY,.123)
    gable(g,0,.846,1.514,.820,2.357,.551,RED,9,20,pi/2)
    for s in (-1,1):
        _civic_window(g,s*1.128,.846,.723,.263,.548,s*pi/2,('glasshoney','glassblue'))
        for zz in (.559,1.398):
            clipped(g,s*1.113,.846,zz,.069,.689,.039,'lion_light',.009)
        for yy in (.543,1.149):
            clipped(g,s*1.115,yy,.137,.092,.088,1.357,'ashlar',.011)
    for yy,yaw in ((.498,0),(1.192,pi)):
        for i in range(5):
            xx=(i-2)*.391
            _civic_window(g,xx,yy,.685,.266,.655,yaw,('glasshoney','glassblue'))
            sill=Joinery()
            sill.front([(-.173,0),(.173,0),(0,.189)],-.012,.062,'lion_light')
            place(g,sill,xx,yy-.020*cos(yaw),1.292,yaw)
    for i in range(6):
        x=(i-2.5)*.391
        clipped(g,x,.468,.144,.113,.168,1.340,'lion_light',.014)
        g.pillar(x,.468,1.482,.096,.007,.211,'ashlar',4,pi/4)
    # Covered porch under the hall windows serves as the instructor's gallery.
    for i in range(7):
        x=(i-3)*.297
        g.stick((x,.322,.147),(x,.322,.667),.057,'oak',.048,n=6)
        for s in (-1,1):
            g.stick((x,.322,.441),(x+s*.126,.322,.628),.027,'oak')
    g.box(0,.408,.657,2.027,.303,.051,'oak')
    gable(g,0,.404,.718,.313,2.112,.099,RED,3,15,pi/2)
    street_arch(g,0,-.999,.135,1.374,.294,.691,.351,.355,1.235,GRAY[:3])
    for i in range(3):
        moulding(g,0,-1.078+i*.025,.140,.048,.355+i*.051,.555+i*.015,.362+i*.045,.056,GRAY)
    clipped(g,0,-.861,1.232,1.385,.341,.073,'lion_light',.014)
    battlement(g,0,-.976,1.294,1.359,.094,9)
    for i in range(-4,5):
        xx=i*.077
        low=.155+.018*(i%2)
        g.stick((xx,-.890,low),(xx,-.890,.683+.346*(1-(xx/.35)**2)**.5),.023,'iron')
    for j in range(5):
        g.box(0,-.890,.239+j*.145,.651,.022,.028,'iron')
    lion_face(g,0,-1.082,1.269,.145)
    for s in (-1,1):
        x=s*.835
        tower(g,x,-.853,.355,1.434)
        cloth(g,x,-1.222,.558,.246,.645,False)
        lion_face(g,x,-1.273,.911,.069)
    # Bell and banner over a rear lookout establish a third, lighter silhouette.
    x,y=-.869,.915
    polygon_wall(g,x,y,1.55,.173,.450,8,GRAY,.102)
    for i in range(8):
        a=tau*i/8
        g.pillar(x+.146*cos(a),y+.146*sin(a),1.982,.023,.021,.261,'ashlar',8)
    bell(g,x,y,2.002,.058)
    hip(g,x,y,2.238,.199,.162,8,3,3,RED)
    pennant(g,x,y,2.411,.235,.213)
