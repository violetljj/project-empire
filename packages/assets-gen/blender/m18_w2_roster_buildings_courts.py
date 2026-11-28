"""Heraldic tournament lists and the felt-walled royal ordo."""

from math import cos, floor, pi, sin, tau

from building_craft import Joinery
from royal_masonry import clipped, crest_banner, place, spun


PAINT = {
    'list_sand': ('e2bb80', 'plaster'), 'hoofprint': ('cca675', 'plaster'),
    'heart_oak': ('755033', 'wood'), 'worn_oak': ('b58b5b', 'wood'),
    'smoked_oak': ('553b2a', 'wood'), 'pale_oak': ('cda871', 'wood'),
    'split_larch': ('927456', 'bark'), 'endcut': ('bd9671', 'endgrain'),
    'red_velvet': ('af4647', 'silk'), 'warm_ivory': ('f0dfba', 'cloth'),
    'ox_velvet': ('753133', 'silk'), 'gilding': ('e9bd64', 'gilt_bronze'),
    'cream_felt': ('ecdcbe', 'cloth'), 'pale_felt': ('f3e7ce', 'cloth'),
    'felt_seam': ('be9f79', 'leather'), 'indigo': ('243d5b', 'silk'),
    'saddle': ('7a472e', 'leather'), 'bronze_pin': ('b9884c', 'bronze'),
    'horse_ivory': ('efe2bf', 'hair'), 'horse_dark': ('503f36', 'hair'),
    'black_iron': ('45484a', 'cast_iron'),
}


def skin(g, rows, tags):
    """Continuous woven surface with prescribed outward winding and pigment per gore."""
    offset = len(g.verts)
    from mathutils import Vector
    g.verts.extend(Vector(p) for row in rows for p in row)
    width = len(rows[0])
    for j in range(len(rows)-1):
        for i in range(width-1):
            k = offset+j*width+i
            g.faces.append((k,k+1,k+1+width,k+width))
            g.materials.append(tags[i % len(tags)])


def line(g, points, diam, tag, sides=6):
    for a,b in zip(points,points[1:]):
        g.stick(a,b,diam,tag,n=sides)


def lily(g,x,y,z,w,h):
    """The three leaves and bound foot of a fleur-de-lis in relief."""
    outlines = [
        [(0,0),(-.13,.32),(-.17,.67),(0,1),(.17,.67),(.13,.32)],
        [(-.04,.22),(-.19,.40),(-.40,.45),(-.49,.32),(-.44,.59),(-.29,.67),(-.15,.59)],
        [(.04,.22),(.19,.40),(.40,.45),(.49,.32),(.44,.59),(.29,.67),(.15,.59)],
    ]
    for points in outlines:
        g.front([(x+u*w,z+v*h) for u,v in points],y,.006,'gilding')
    g.box(x,y,z+h*.22,w*.44,.013,h*.075,'gilding')


def finial(g,x,y,z,s=1):
    profile=[(0,.025),(.024,.04),(.041,.041),(.058,.022),(.077,.024),
             (.10,.042),(.123,.033),(.157,.002)]
    spun(g,x,y,[(z+h*s,r*s) for h,r in profile],12,['gilding']*7)


def court_fence(g):
    """Carved oak bays with alternating saltire and gilded quatrefoil tracery."""
    p=Joinery()
    for z,w,h in ((.047,.075,.057),(.113,.054,.029),(.299,.067,.044)):
        p.bevel_box(0,0,z,2.69,w,h,'heart_oak',.011)
    for i in range(9):
        x=-1.32+i*.33
        p.bevel_box(x,0,.044,.064,.091,.319,'heart_oak',.013)
        spun(p,x,0,[(.335,.048),(.359,.049),(.367,.028),(.380,.026),(.393,.041),
             (.417,.046),(.44,.034),(.448,.012)],10,
             ['worn_oak','gilding','smoked_oak','heart_oak','worn_oak','worn_oak','pale_oak'])
        if i==8:
            continue
        mid=x+.165
        for side in (-1,1):
            p.stick((mid-side*.131,0,.14),(mid+side*.131,0,.297),.029,'pale_oak',n=4)
        if i%2:
            lobes=[]
            for j in range(32):
                a=j*tau/32
                radius=.058*(.78+.22*cos(4*a))
                lobes.append((mid+radius*cos(a),.216+radius*sin(a)))
            p.front(lobes,-.027,.054,'warm_ivory')
    for a in range(4):
        yaw=a*pi/2
        place(g,p,1.326*sin(yaw),-1.326*cos(yaw),0,yaw)


def canopy(g,x,half,peak):
    """Four-sided striped pavilion with belly in each sewn triangular panel."""
    eave,cy,depth=1.16,.84,.462
    panels=4
    strips=4
    def pt(u,t):
        k=floor(u)%4
        a=u-floor(u)
        xy=[(-1+2*a,-1),(1,-1+2*a),(1-2*a,1),(-1,1-2*a)][k]
        belly=.025*sin(pi*(u*panels % 1))*sin(pi*t)
        taper=1-.983*t+belly
        return x+xy[0]*half*taper,cy+xy[1]*depth*taper,eave+(peak-eave)*t-.042*sin(pi*t)
    count=4*panels*strips
    rows=[[pt(i*4/count,j/8) for i in range(count+1)] for j in range(9)]
    skin(g,rows,['red_velvet']*strips+['warm_ivory']*strips)
    for side in range(4):
        # Soft scalloped valance and narrow gold piping sit below the eaves.
        drop=lambda u:.082+.018*max(0,cos(tau*u*8))**.5
        steps=48
        def hem(u,t):
            px,py,_=pt(side+u,0)
            return px,py,eave-t*drop(u)
        skin(g,[[hem(i/steps,t) for i in range(steps+1)] for t in (1,.94,.15,0)],
             ['ox_velvet'])
        skin(g,[[(px,py,z-.001) for px,py,z in [hem(i/steps,t) for i in range(steps+1)]]
                for t in (1.10,1.01)],['gilding'])
        a,b=pt(side,0),pt(side+1,0)
        g.stick(a,b,.020,'pale_oak',n=6)
    for a in range(4):
        px,py,_=pt(a,0)
        spun(g,px,py,[(.405,.035),(.49,.039),(.52,.030),(1.033,.021),
                      (1.054,.041),(1.092,.039),(1.12,.026),(1.164,.049)],
             10,['heart_oak','worn_oak','heart_oak','gilding','worn_oak','gilding','heart_oak'])
    # Tie-back drapes reveal the dark rear wall and the seats.
    for side in (-1,1):
        def swag(u,t):
            h=.20*(1-u)**1.55+.04*sin(pi*u)
            return (x+side*half*(1-.94*u),cy-depth+.014-.027*cos(u*5*pi)*t,
                    eave-.07-t*h)
        rows=[[swag(i/24,t) for i in range(25)] for t in (0,.25,.65,1)]
        skin(g,rows if side<0 else rows[::-1],['ox_velvet','red_velvet','ox_velvet'])
        line(g,[swag(i/12,1) for i in range(13)],.013,'gilding')
    crest_banner(g,x,cy-depth-.014,eave-.024,half*.80,.37 if half>.44 else .27)
    finial(g,x,cy,peak,.83 if half<.44 else 1.04)


def jousting_arena(g):
    clipped(g,0,0,0,2.755,2.755,.079,'list_sand',.037)
    court_fence(g)
    # Short upright forks hold the continuous tilt rail between both sand runs.
    for i in range(11):
        x=-1.177+i*.2354
        g.bevel_box(x,-.431,.075,.039,.054,.185,'pale_oak',.006)
        g.box(x,-.431,.213,.059,.066,.039,'black_iron')
    g.bevel_box(0,-.431,.251,2.418,.054,.048,'worn_oak',.012)
    # Sand depressions in the two running lanes; each crescent shows two heel ends.
    for side in (-1,1):
        for i in range(24):
            x=-1.12+i*.096+.022*sin(i*4.1)
            y=-.43+side*.38+.044*cos(i*1.6)
            arc=[(x+.022*cos(a*.27),y+.030*sin(a*.27)) for a in range(-8,9)]
            arc.extend((x+.014*cos(a*.27),y+.019*sin(a*.27)) for a in range(8,-9,-1))
            g.horizontal(arc,.0794,.0015,'hoofprint')
    # Tiered planking and the dark recessed gallery behind the royal spectators.
    for row in range(5):
        yy=.242+row*.165
        z=.084+row*.079
        g.box(0,yy,z-.004,2.50,.166,.080,'heart_oak')
        for j in range(7):
            g.bevel_box((j-3)*.354,yy,z+.078,.347,.158,.021,
                        ('worn_oak','pale_oak','worn_oak','heart_oak')[(j+row)%4],.005)
        for x in (-1.18,-.8,-.44,0,.44,.8,1.18):
            g.box(x,yy-.086,z,.033,.026,.076,'smoked_oak')
    for i in range(35):
        g.bevel_box((i-17)*.072,1.20,.466,.071,.049,.678,
                    ('heart_oak','worn_oak','smoked_oak')[i%3],.005)
    for x in (-.90,0,.90):
        for j in range(3):
            w=.60 if x else .78
            yy=.642+j*.139
            g.bevel_box(x,yy,.37+j*.068,w,.088,.040,'pale_oak',.011)
            for s in (-1,1):
                g.box(x+s*w*.40,yy,.27+j*.068,.032,.050,.107,'heart_oak')
    for x,half,peak in ((-.854,.408,1.68),(0,.446,1.88),(.854,.408,1.68)):
        canopy(g,x,half,peak)
    for s in (-1,1):
        for y,top in ((-1.322,1.26),(1.264,1.77)):
            x=s*1.308
            spun(g,x,y,[(.05,.068),(.14,.071),(.20,.044),(.50,.030),(top-.09,.018),
                        (top-.06,.029),(top,.021)],12,
                 ['heart_oak','worn_oak','smoked_oak','heart_oak','gilding','bronze_pin'])
            crest_banner(g,x-s*.137,y,top-.055,.213,.45)
            lily(g,x-s*.137,y-.070,top-.32,.098,.13)
            finial(g,x,y,top,.82)


def ger(g,x,y,r,h,royal):
    """Felt panels, bound seams, textile diamonds and an exposed clerestory crown."""
    floor_z=.080
    n=24 if royal else 12
    wall=floor_z+h*.535
    def point(u,t,bias=0):
        angle=u*tau
        # Felt rounds gently between the spoke seams at the roof's steeper pitch.
        radius=r*(1-.757*t+.024*sin(pi*t)+.010*sin(pi*(u*n%1))*sin(pi*t))+bias
        return x+radius*cos(angle),y+radius*sin(angle),wall+h*(.30*t+.012*sin(pi*t))
    rings=[(.0,.985),(.042,1.005),(.085,1.005),(.105,.990),(.433,.979),
           (.448,1.001),(.463,1.005),(.503,1.007),(.529,1.016),(.538,1.003)]
    spun(g,x,y,[(floor_z+up*h,rad*r) for up,rad in rings],n*3,
         ['saddle','indigo','gilding','cream_felt','gilding','indigo','team','gilding','cream_felt'])
    segs=n*4
    skin(g,[[point(i/segs,j/6) for i in range(segs+1)] for j in range(7)],
         ['cream_felt']*10+['pale_felt']*10)
    for i in range(n):
        a=i/n
        line(g,[point(a,j/6,.003*r) for j in range(7)],.008*r,'felt_seam',5)
    crown=floor_z+h*.834
    spun(g,x,y,[(crown+u*h,q*r) for u,q in ((0,.26),(.019,.27),(.033,.249),(.098,.206),
          (.107,.215),(.128,.199),(.162,.068),(.176,.057),(.188,.011))],n+8,
          ['gilding','bronze_pin','black_iron','gilding','gilding','indigo','gilding','gilding'])
    for i in range(n if royal else 10):
        a=i*tau/(n if royal else 10)
        g.stick((x+.25*r*cos(a),y+.25*r*sin(a),crown+.029*h),
                (x+.209*r*cos(a),y+.209*r*sin(a),crown+.105*h),.014*r,'gilding')
    # Appliqued wall diamonds follow the barrel, with an actual inner knot in relief.
    motifs=12 if royal else 7
    for i in range(motifs):
        a=tau*(i+.5)/motifs
        def wallpt(u,v,lift):
            b=a+u/motifs
            rad=r*(.990+lift)
            return x+rad*cos(b),y+rad*sin(b),floor_z+h*(.262+v*.128)
        if royal:
            uv=[(-1.12,0),(0,-1.06),(1.12,0),(0,1.06)]
            shape=[wallpt(u,v,.001) for u,v in uv]
            g.solid(shape,[(0,1,2,3)],'indigo')
            for scale in (1,.66,.29):
                pts=[wallpt(u*scale,v*scale,.009) for u,v in uv]
                line(g,pts+[pts[0]],.012*r,'gilding',5)
        scallops=2 if royal else 1
        for j in range(scallops):
            u=(j+0.5)/scallops-.5
            def border(t,v):
                b=a+(u+t/scallops)*tau/motifs
                return x+r*1.012*cos(b),y+r*1.012*sin(b),floor_z+h*v
            line(g,[border(-.5,.511),border(-.26,.485),border(0,.477),border(.26,.485),
                    border(.5,.511)],.009*r,'gilding',5)


def palace_door(g,x,y,base,w,h):
    for s in (-1,1):
        px=x+s*w*.224
        g.bevel_box(px,y,base,w*.445,.070,h,'smoked_oak',.014)
        for i in (-1,0,1):
            g.box(px+i*w*.124,y-.042,base+.012*h,.014,.027,h*.97,'heart_oak')
        for t in (.07,.5,.92):
            g.bevel_box(px,y-.05,base+h*t,w*.421,.026,.025,'bronze_pin',.006)
        for t in (.30,.70):
            def node(a,l):
                rad=(.71+.29*cos(4*a))*l
                return px+cos(a)*w*.125*rad,y-.068,base+h*(t+sin(a)*.151*rad)
            line(g,[node(j*tau/18,1) for j in range(19)],.012,'gilding',5)
            line(g,[node(j*tau/12,.51) for j in range(13)],.009,'gilding',5)
        for yy in (y-.016,y+.08):
            g.bevel_box(x+s*w*.52,yy,base,.067,.09,h+.018,'worn_oak',.009)
    g.bevel_box(x,y,base+h,w*1.18,.17,.052,'bronze_pin',.013)
    # Overdoor canopy with upswept gilt corner caps.
    def eave(u,v):
        return x+w*.67*u,y+v*.20,base+h+.069+.078*(1-abs(u))+.051*abs(u)**5-.032*(1-v*v)
    for i in range(14):
        u,v=-1+2*i/14,-1+2*(i+1)/14
        corners=[eave(u,-1),eave(v,-1),eave(v,.57),eave(u,.57)]
        g.rings([corners,[(a,b,c+.014) for a,b,c in corners]],'indigo')
    line(g,[eave(-1+i/8,-1) for i in range(17)],.018,'gilding')


def fort_wall(g,start,end,front=False):
    p=Joinery()
    length=end-start
    logs=round(length/.084)
    for j in range(logs):
        x=start+length*(j+.5)/logs
        r=length/logs*.53
        h=.438+.023*cos(j*3.9+start)
        spun(p,x,0,[(.051,r*.95),(.11,r*1.02),(h-.03,r),
                    (h-.013,r*.99),(h,r*.84)],8,
             ['saddle',('heart_oak','split_larch','worn_oak')[j%3],
              'endcut','endcut'],j*.41)
        if j%2==0:
            for z in (.135,.343):
                p.stick((x,-.048,z),(x,-.062,z),.020,'bronze_pin',.014,n=7)
    for z in (.111,.318):
        p.bevel_box((start+end)*.5,-.043,z,length,.027,.044,'black_iron',.006)
        p.box((start+end)*.5,.041,z,length,.04,.039,'heart_oak')
    if front:
        place(g,p,0,-1.335)
    else:
        for a in (1,2,3):
            yaw=a*pi/2
            place(g,p,1.335*sin(yaw),-1.335*cos(yaw),0,yaw)


def khan_ger_fort(g):
    clipped(g,0,0,0,2.758,2.758,.081,'dust',.044)
    fort_wall(g,-1.32,1.32)
    for a,b in ((-1.32,-.361),(.361,1.32)):
        fort_wall(g,a,b,front=True)
    ger(g,0,.227,.916,1.66,True)
    ger(g,-1.007,.915,.292,.645,False)
    ger(g,.993,-.666,.294,.635,False)
    palace_door(g,0,-.683,.084,.573,.76)
    palace_door(g,0,-1.327,.074,.62,.383)
    for s in (-1,1):
        x=s*.363
        g.bevel_box(x,-1.316,.078,.121,.114,.557,'smoked_oak',.018)
        g.bevel_box(x,-1.316,.61,.149,.141,.054,'bronze_pin',.015)
        crest_banner(g,x,-1.379,.564,.110,.32)
        finial(g,x,-1.316,.665,.90)
    # Tugh: white mane falling in uneven locks around the black core under a golden trident.
    x,y=-.89,-.647
    top=1.947
    spun(g,x,y,[(.077,.080),(.10,.092),(.137,.065),(.200,.042),(top-.24,.018),
                (top-.22,.068),(top-.176,.082),(top-.13,.063),(top-.1,.041),(top-.073,.020)],
         16,['smoked_oak','bronze_pin','gilding','heart_oak','gilding','indigo','gilding','gilding','bronze_pin'])
    for j in range(22):
        a=tau*j/22
        drop=.52+.146*cos(j*.71)**2
        loops=[]
        for t,rad,width in ((0,.034,.033),(.15,.045,.043),(.42,.061,.038),(.78,.067,.021),(1,.079,.002)):
            loops.append([(x+rad*cos(a)+width*cos(tau*k/7),y+rad*sin(a)+width*sin(tau*k/7),
                           top-.231-drop*t) for k in range(7)])
        g.rings(loops,'horse_dark' if j%6==1 else 'horse_ivory')
    for s in (-1,1):
        line(g,[(x,y,top-.10),(x+s*.046,y,top-.069),(x+s*.058,y,top-.029),
                (x+s*.052,y,top+.026)],.017,'gilding',8)
    finial(g,x,y,top-.097,.96)
