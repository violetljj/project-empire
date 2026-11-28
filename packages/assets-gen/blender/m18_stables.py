"""The knight's hayloft and the royal stud, built around four working box stalls."""
from math import cos, pi, sin, tau

from building_craft import Joinery
from gen_m10_castle_quarter import cobbles, leaded_light
from gen_wave2_timber import breeze
from gen_wave3_stable import hay, resident, tack_saddle, trough
from hero_figures import COLORS as HORSE_PAINT
from royal_masonry import clipped, crest_banner, lancet, masonry_face, opening, place, spun


PAINT = {
    **{k: HORSE_PAINT[k] for k in ('hide', 'welt', 'beard', 'eye', 'gilt', 'chestnut',
                                    'mane', 'ebony', 'quill', 'sorrel')},
    'mewsGrey': ('c7c4b6', 'fur'), 'nostril': ('332a27', 'leather'),
    'kilnRed': ('a35d3c', 'shingle'), 'kilnBuff': ('b7774a', 'shingle'),
    'kilnUmber': ('94513a', 'shingle'), 'studSlate': ('525f70', 'shingle'),
    'blueSlate': ('657080', 'shingle'), 'smokeglass': ('686858', 'amber'),
    'creamstone': ('dbccad', 'stone'), 'ashlar': ('c4b398', 'masonry'),
    'mossstone': ('a7a58e', 'masonry'), 'mortar': ('958976', 'masonry'),
    'honeyash': ('c6b397', 'stone'), 'dusk': ('554942', 'stone'),
    'slateblue': ('515e70', 'shingle'), 'lead': ('69737b', 'steel'),
    'glass': ('bb9861', 'amber'), 'water': ('657f78', 'armour'),
    'foam': ('a1b3aa', 'stone'), 'bronze': ('af8451', 'bronze'),
    'bone': ('cfc3a8', 'cloth'), 'cord': ('bf995e', 'rope'),
}


def pitched(g, x, y, eave, w, d, rise, rows, cols, royal=False, yaw=0):
    """Tiles with a convex leading edge, overlapped joints and boxed eaves. Ridge along X."""
    roof = Joinery()
    shades = ('studSlate','blueSlate','studSlate','slateblue') if royal else ('kilnRed','kilnBuff','kilnUmber','kilnRed')
    for side in (-1, 1):
        def point(u, t, h):
            height = 1 - t if not royal else (1-.36*t if t < .56 else 1.82*(1-t))
            return (u*w, side*t*d/2, eave+rise*height+h)
        # A continuous boarded deck closes the underside beneath the sculpted courses.
        breaks = (0,.56,1) if royal else (0,1)
        for a,b in zip(breaks,breaks[1:]):
            skin = [point(u,t,0) for u,t in ((-.5,a),(.5,a),(.5,b),(-.5,b))]
            roof.rings([[(u,v,z-.045) for u,v,z in skin],skin],'dark')
            if royal:
                for end in (-1,1):
                    p,q=point(end*.478,a,-.034),point(end*.478,b,-.034)
                    points=[(p[0],p[1],eave-.044),(q[0],q[1],eave-.044),q,p]
                    roof.solid(points,[(0,1,2,3)],'creamstone')
        for row in range(rows):
            a,b = row/rows,(row+1)/rows
            marks = [-.5]+[i/cols-.5 for i in range(1,cols)]+[.5]
            if royal and row%2:
                marks = [-.5]+[(i+.5)/cols-.5 for i in range(cols)]+[.5]
            for j,(u,v) in enumerate(zip(marks,marks[1:])):
                u,v = u+.001,v-.001
                center = (u+v)/2
                edge = .002 if royal else .024
                top = [point(s,a,h) for s,h in ((u,.004),(center,.004+edge),(v,.004))]
                toe = [point(s,b+t,h) for s,t,h in ((u,0,.010),(center,.006,.010+edge),(v,0,.010))]
                lower = [(px,py,pz-.013) for px,py,pz in toe]
                roof.solid(top+toe+lower,[(0,1,4,3),(1,2,5,4),(3,4,7,6),(4,5,8,7),
                                         (0,3,6),(2,8,5)],shades[(row*17+j*11+j//5)%4])
        for u in (-.5,.5):
            for a,b in zip(breaks,breaks[1:]):
                roof.stick(point(u,a,0),point(u,b,0),.035,'creamstone' if royal else 'wood',n=5)
    for j in range(max(3,cols//2)):
        a = (j/max(3,cols//2)-.5)*w
        roof.stick((a,0,eave+rise+.012),(a+w/max(3,cols//2),0,eave+rise+.012),
                   .047,'brass' if royal else 'kilnBuff',n=10)
    place(g,roof,x,y,yaw=yaw)


def walk_wall(g, width, height, x,y, rows, angle):
    panel = Joinery()
    panel.box(0,.023,0,width,.047,height,'mortar')
    masonry_face(panel,width,height,rows)
    place(g,panel,x,y,.083,angle)


def horseshoe(g,x,y,z,r,mat):
    # A forged U, widened heels and inset nail holes down the front of the shoe.
    points = [(x+r*cos(a),y,z+r*sin(a)) for a in [pi*.81+i*pi*1.38/16 for i in range(17)]]
    for a,b in zip(points,points[1:]):
        g.stick(a,b,r*.225,mat,n=6,squash=.65)
    for i in (1,3,5,11,13,15):
        px,py,pz = points[i]
        g.stick((px,py-.012,pz),(px,py-.018,pz),r*.08,'iron',n=6)


def stalls(g, xs, span, royal):
    y,z = -.13,.084
    for k,x in enumerate(xs):
        r = span*.405
        opening(g,x,y,z,r,.485,.27,span*.080,.115,royal)
        for i in range(7):
            u=x+(i-3)*r*2/7
            g.bevel_box(u,y+.047,z+.018,r*2/7-.003,.042,.36+.003*cos(i),'oak' if i%3 else 'wood',.004)
        for h in (.142,.423):
            g.box(x,y+.016,h,r*2,.026,.038,'dark')
            for s in (-1,1):
                g.box(x+s*r*.71,y-.003,h+.011,r*.54,.011,.018,'iron')
        g.stick((x-r*.88,y+.015,.17),(x+r*.88,y+.015,.425),.027,'wood')
        for side in (-1,1):
            g.box(x+side*(r+.032),y+.48,.084,.048,.82,.47,'oak')
        g.box(x,1.18,.083,span-.022,.052,.89,'dark')
        if k in ((0,3) if royal else (1,2)):
            h=Joinery()
            resident(h,0,0,0,.12 if k%2 else -.16,.85)
            if not royal and k==2:
                h.materials=['mewsGrey' if tag=='chestnut' else tag for tag in h.materials]
            place(g,h,x,.216,-.012)
        if royal:
            g.stick((x,y-.006,.33),(x,y-.029,.33),.035,'brass',n=8)
    # Real masonry spandrels fill the crescents between the arches and the cornice.
    for x in xs:
        r=span*.405
        prev=None
        for i in range(11):
            a=pi*i/10
            c=cos(a)
            bend=sin(a) if not royal else max(0,2.25-(abs(c)+.5)**2)**.5 / 2**.5
            point=(x+(r+span*.079)*c,z+.485+(.27+span*.079)*bend)
            if prev:
                g.front([prev,point,(point[0],1.015),(prev[0],1.015)],y+.022,.083,'ashlar')
            prev=point


def forecourt(g, royal):
    clipped(g,0,0,0,2.84,2.84,.083,'honeyash' if royal else 'soil',.09)
    if royal:
        cobbles(g,0,-.75,2.66,1.27,17,9)
    else:
        clipped(g,0,-.69,.058,2.68,1.35,.028,'path',.075)
        # Loose stems follow the edge of the working yard, leaving a worn centre.
        for i in range(103):
            x=1.23*sin(i*2.17)
            y=-.31-.91*((i*31)%103)/103
            if abs(x)<.52 and y<-.48: continue
            g.stick((x,y,.089),(x+.036*sin(2*i),y+.062*cos(i),.094),.006,'straw',n=3)
    def boundary(width):
        f=Joinery()
        n=max(1,round(width/.48))
        if royal:
            f.box(0,0,.084,width,.091,.085,'ashlar')
            f.box(0,0,.301,width+.018,.112,.047,'creamstone')
            for i in range(n*2):
                u=(i+.5)*width/(n*2)-width/2
                radius=width/(n*4)-.014
                opening(f,u,-.033,.155,radius,.034,.116,.018,.064,True)
        else:
            for z in (.149,.287):
                f.box(0,0,z,width,.049,.046,'oak')
        for j in range(n+1):
            xx=(j/n-.5)*width
            if royal:
                clipped(f,xx,0,.083,.113,.129,.264,'ashlar',.009)
                clipped(f,xx,0,.337,.139,.143,.036,'creamstone',.008)
                spun(f,xx,0,[(.367,.038),(.393,.030),(.410,.044),(.444,.028),(.458,.004)],8,['brass']*4)
            else:
                f.bevel_box(xx,0,.082,.075,.076,.32,'wood',.010)
                for z in (.17,.305):
                    f.stick((xx,-.035,z),(xx,-.043,z),.015,'iron',n=6)
        return f
    for side in (-1,1):
        place(g,boundary(.90),side*.897,-1.326)
        place(g,boundary(1.25),side*1.345,-.713,yaw=side*pi/2)
    if royal:
        for side in (-1,1):
            leaf=Joinery()
            for z in (.142,.333):
                leaf.stick((0,0,z),(.38,0,z),.021,'iron')
            for n in range(7):
                x=.017+n*.056
                h=.389+.049*cos(n*pi/3)
                leaf.stick((x,0,.101),(x,0,h),.012,'iron',n=5)
                leaf.pillar(x,0,h,.018,.001,.039,'brass',5)
            horseshoe(leaf,.19,-.010,.246,.073,'brass')
            place(g,leaf,side*.433,-1.319,yaw=pi*.22 if side<0 else pi*.78)
    else:
        # Closed paddock gate with crossed rails and two broad hinge straps.
        for z in (.126,.303): g.box(0,-1.327,z,.802,.045,.037,'oak')
        for side in (-1,1):
            g.stick((side*.375,-1.329,.16),(-side*.375,-1.33,.301),.029,'oak')
            g.box(side*.378,-1.326,.112,.052,.066,.25,'wood')
        for z in (.138,.317): g.box(-.325,-1.358,z,.168,.015,.022,'iron')


def hayloft(g):
    fy=-.315
    g.box(0,fy+.23,1.021,.857,.460,.072,'wood')
    for i in range(11): g.box((i-5)*.079,fy+.17,1.086,.073,.39,.022,'oak')
    for xx in (-.413,.413):
        g.box(xx,fy+.04,1.066,.069,.099,.544,'wood')
        g.stick((xx,fy+.22,.884),(xx,fy,1.063),.047,'wood')
    hay(g,-.178,fy+.083,1.111,.40,.28,.155,.07)
    hay(g,.151,fy+.086,1.112,.32,.27,.194,-.09)
    for i in range(30):
        x=(i/30-.5)*.70
        g.stick((x,fy+.02,1.167+.035*sin(i)),(x+.012*cos(i*4),fy-.04,1.061+.028*sin(i)),.007,'wheat',n=3)
    g.front([(-.451,1.57),(.451,1.57),(0,2.051)],fy,.06,'dark')
    for i in range(13):
        x=(i-6)*.062
        g.box(x,fy-.004,1.57,.059,.026,.455-.93*abs(x),'wood' if i%3 else 'oak')
    for s in (-1,1): g.stick((s*.462,fy-.030,1.563),(0,fy-.030,2.065),.055,'oak')
    g.box(0,fy,1.55,.915,.091,.070,'wood')
    horseshoe(g,0,fy-.041,1.727,.104,'metal')
    pitched(g,0,.073,1.576,.842,.995,.48,5,10,yaw=pi/2)
    g.stick((0,fy,1.963),(0,fy,2.342),.020,'oak',n=8)
    breeze(g,0,fy,2.345,.363,.099)


def castle(g):
    forecourt(g,False)
    stalls(g,[-.99,-.33,.33,.99],.66,False)
    walk_wall(g,2.68,.951,0,1.25,7,pi)
    for side in (-1,1):
        xx=side*1.32
        walk_wall(g,1.37,.956,xx,.548,7,side*pi/2)
        face=Joinery()
        face.front([(-.69,1.02),(.69,1.02),(0,1.74)],-.006,.062,'plaster')
        for y in (-.617,.617): face.stick((y,-.05,.098),(y,-.05,1.064),.073,'wood')
        for y in (-.63,.63):
            face.stick((y,-.048,.49),(y*.37,-.048,1.022),.06,'oak')
            face.stick((y,-.048,1.03),(0,-.048,1.714),.068,'wood')
        face.box(0,-.036,1.012,1.32,.080,.058,'wood')
        for i in range(5): face.box((i-2)*.077,-.056,1.075,.073,.047,.357,'oak' if i%2 else 'wood')
        for z in (1.12,1.381): face.box(0,-.086,z,.404,.018,.031,'iron')
        place(g,face,xx,.548,yaw=side*pi/2)
    g.box(0,-.09,.988,2.69,.125,.106,'wood')
    pitched(g,0,.551,1.066,2.779,1.526,.738,10,30)
    hayloft(g)
    for x in (-1.003,-.608): tack_saddle(g,x,-.621,.467)
    trough(g,.656,-.82)


def lantern_cap(g,x,y,z):
    # Eight gold ridge ribs trace the curved silhouette; each slate follows its facet.
    steps=11
    def radius(t): return .471*(1-t)**1.42+.014
    def at(i,t,offset=0):
        a=pi/8+i*tau/8
        r=radius(t)+offset
        return (x+r*cos(a),y+r*sin(a),z+.777*t)
    for side in range(8):
        for j in range(steps):
            lo,hi=j/steps,(j+1)/steps
            under=[at(side,lo,-.004),at(side+1,lo,-.004),at(side+1,hi,-.004),at(side,hi,-.004)]
            g.solid(under,[(0,1,2,3)],'studSlate')
            a,b=at(side,lo,.009),at(side+1,lo,.009)
            c,d=at(side,hi),at(side+1,hi)
            n=max(1,round(7*radius(lo)/.485))
            def mix(p,q,t): return tuple(v+(w-v)*t for v,w in zip(p,q))
            for i in range(n):
                l,r=(i+.011)/n,(i+.989)/n
                strip=[mix(a,b,l),mix(a,b,r),mix(c,d,r),mix(c,d,l)]
                g.solid(strip+[(px,py,pz-.012) for px,py,pz in strip[:2]],[(0,1,2,3),(0,4,5,1)],
                        ('blueSlate','studSlate','slateblue','studSlate')[(side+2*i+j)%4])
            g.stick(at(side,lo,.013),at(side,hi,.013),.021,'brass',n=6)
    spun(g,x,y,[(z+.754,.039),(z+.791,.027),(z+.818,.046),(z+.866,.017),
                (z+.894,.028),(z+.95,.003)],10,['brass']*5)


def pavilion(g):
    fy=-.198
    for sign in (-1,1):
        g.box(sign*.378,.531,.087,.101,1.417,.974,'ashlar')
    for y in (fy,1.134):
        opening(g,0,y,.083,.308,.564,.258,.067,.139,True)
        clipped(g,0,y+.061,.955,.889,.153,.065,'creamstone',.011)
    g.box(0,.523,.998,.844,1.414,1.152,'ashlar')
    for side in (-1,1):
        for yy in (fy+.021,1.195):
            for off in (-.021,.021):
                spun(g,side*.416+off,yy,[(.088,.047),(.154,.055),(.197,.035),(.927,.032),
                     (.964,.048),(1.035,.035),(2.067,.029),(2.135,.045)],8,
                     ['creamstone','ashlar','creamstone','ashlar','creamstone','creamstone','brass'])
        for row in (1.035,1.573):
            part=Joinery()
            for y in (-.39,0,.39): lancet(part,y,0,row,.218,.454,glow=False)
            place(g,part,side*.424,.52,yaw=side*pi/2)
    for z in (1.017,1.533,2.07):
        clipped(g,0,.520,z,.914,1.487,.071,'creamstone',.017)
    for faceY,yaw in ((fy-.003,0),(1.242,pi)):
        facade=Joinery()
        for h in (1.110,1.631):
            for i in (-1,0,1): lancet(facade,i*.226,-.030,h,.195,.389,glow=False)
        gable=[(-.377,2.071),(.377,2.071),(0,2.563)]
        facade.front(gable,-.050,.150,'creamstone')
        for s in (-1,1): facade.stick((s*.395,-.068,2.065),(0,-.068,2.576),.049,'creamstone')
        horseshoe(facade,0,-.092,2.24,.145,'brass')
        # Sculpted horse's profile and lifted ears at the centre of the stud's coat of arms.
        relief=[(-.081,.073),(-.067,.124),(-.034,.091),(-.005,.127),(.010,.097),(.082,.06),
                (.103,.012),(.099,-.049),(.118,-.097),(-.040,-.098),(-.024,-.045),
                (-.045,-.016),(-.105,-.049),(-.125,-.020),(-.118,-.005)]
        facade.front([(x,2.236+h) for x,h in relief],-.110,.023,'lightstone')
        place(g,facade,0,faceY,yaw=yaw)
    # Raised octagonal lantern sits on the square stone gatehouse.
    roof = Joinery()
    spun(roof,0,0,[(2.115,.475),(2.171,.449),(2.242,.453),(2.264,.487)],8,
         ['creamstone','ashlar','creamstone'],pi/8)
    lantern_cap(roof,0,0,2.254)
    for vertex in roof.verts:
        vertex.y *= 1.55
    place(g,roof,0,.52)
    for side in (-1,1):
        crest_banner(g,side*.449,fy-.085,1.706,.161,.618)
        for y in (fy+.013,1.222):
            spun(g,side*.418,y,[(2.123,.043),(2.183,.036),(2.197,.047),(2.283,.019),(2.337,.003)],
                 8,['creamstone','brass','creamstone','brass'])


def royal_stud(g):
    forecourt(g,True)
    width=.507
    xs=[-1.154,-.647,.647,1.154]
    stalls(g,xs,width,True)
    for side in (-1,1):
        x=side*.912
        walk_wall(g,1.038,.94,x,1.244,7,pi)
        walk_wall(g,1.369,.94,side*1.369,.55,7,side*pi/2)
        for y in (.218,.862):
            pane=Joinery()
            lancet(pane,0,0,.254,.259,.498,glow=False)
            place(g,pane,side*1.386,y,yaw=side*pi/2)
        clipped(g,x,.546,.944,1.060,1.453,.085,'creamstone',.016)
        pitched(g,x,.547,1.019,1.064,1.474,.473,8,12,True)
        # Dormer with a real front recess and a triangular stone pediment.
        g.box(x,-.108,1.139,.223,.311,.215,'creamstone')
        g.front([(x-.142,1.34),(x+.142,1.34),(x,1.501)],-.272,.216,'creamstone')
        leaded_light(g,x,-.276,1.151,.168,.177)
        for s in (-1,1): g.stick((x+s*.141,-.281,1.345),(x,-.281,1.506),.022,'brass')
        for e in (-1,1):
            xx=x+e*.474
            g.bevel_box(xx,1.014,1.19,.087,.094,.304,'creamstone',.008)
            clipped(g,xx,1.014,1.459,.127,.137,.04,'creamstone',.008)
        for i in range(9):
            xx=x+(i-4)*.105
            g.pillar(xx,.547,1.483,.016,.001,.063 if i%2 else .090,'brass',6)
    pavilion(g)
    trough(g,0,-.735)


def stable(g, imperial=False):
    if imperial:
        royal_stud(g)
    else:
        castle(g)
