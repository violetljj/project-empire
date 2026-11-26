"""Sculpted chestnut destrier. The original head, tail and eight leg pivots remain rigid."""

from math import cos, pi, sin, tau
from hero_figures import OPEN, drape


def barrel(b):
    # At the shoulder the high withers taper to a narrow crest. The ribcage drops
    # low behind the elbow, then tucks up sharply into the flank below the loin.
    stations = [
        # y, breadth, spine, greatest girth, underside
        (-.336,.059,.552,.483,.394),
        (-.270,.139,.634,.485,.346),(-.210,.166,.673,.503,.319),
        (-.150,.181,.686,.503,.306),(-.076,.181,.658,.480,.308),
        (.004,.175,.643,.483,.324),(.082,.157,.640,.499,.350),
        (.143,.143,.650,.515,.381),(.208,.166,.662,.514,.371),
        (.267,.172,.661,.517,.365),(.321,.152,.639,.500,.379),
        (.365,.098,.601,.493,.414),(.385,.042,.551,.490,.452)]
    contour = [(0,1),(.55,.89),(.92,.49),(1,0),(.88,-.52),
               (.51,-.88),(0,-1),(-.51,-.88),(-.88,-.52),(-1,0),(-.92,.49),(-.55,.89)]
    rings = []
    for y,w,back,side,belly in stations:
        rings.append([(u*w,y,side+v*((back-side) if v>0 else (side-belly))) for u,v in contour])
    b.sections(rings,'chestnut')


def barding(b):
    # All transverse stations follow the actual withers and ribcage. The curved
    # lower corners expose the shoulder and stifle and leave the belly free.
    stations = [(-.217,.668,.173,.445),(-.180,.671,.184,.398),(-.131,.664,.188,.379),
                (-.069,.656,.188,.374),(-.007,.648,.184,.374),(.055,.647,.175,.380),
                (.114,.650,.183,.388),(.167,.657,.193,.397),(.218,.670,.201,.415),
                (.267,.667,.202,.454)]
    for side in (-1,1):
        rows = [[] for _ in range(5)]
        for i,(y,back,w,hem) in enumerate(stations):
            ripple = .004*cos(i*1.84)
            end = (max(0,(y-.16)/.107)**2 - max(0,(-.13-y)/.087)**2)
            for row,corner,(width,z) in zip(rows,(-.023,-.008,0,-.019,-.034),((.014,back+.008),(w*.70,back-.017),
                    (w*.99,back-.079),(w+.008+ripple,hem+.018),(w+.009+ripple,hem))):
                row.append((side*width,y+end*corner,z))
        # Wind each side outwards so the cloth and its woven hem are visible in game.
        outward = [list(reversed(row)) for row in rows] if side > 0 else rows
        drape(b,outward[:-1],'team')
        drape(b,outward[-2:],'ochre')

        # Inlaid lozenges repeat the shield device along the exposed rear quarter.
        for i in (7,8):
            ax,ay,az = rows[2][i]
            bx,by,bz = rows[3][i]
            x,y,z = (ax+bx)*.5+side*.008,(ay+by)*.5,(az+bz)*.5
            points = [(x-side*.002,y,z+.034),(x,y+.017,z),
                      (x+side*.002,y,z-.034),(x,y-.017,z)]
            b.solid(points,[(0,1,2,3) if side < 0 else (3,2,1,0)],'quill')

    b.loft([(0,-.003,.624,.150,.155),(0,-.007,.651,.135,.153),
            (0,-.002,.666,.096,.125)],'welt',12,(False,True))
    for y,z in ((-.114,.670),(.121,.674)):
        b.loft([(0,y,z-.037,.112,.041),(0,y,z+.008,.101,.030),
                (0,y,z+.019,.077,.020)],'hide',9,(False,True))


def cheek_detail(b,side,x,y,z,dy,dz,kind):
    # Both contours taper at each end. A sliver of lit upper lid surrounds the
    # black aperture and makes the eye readable without a projecting eyeball.
    contour = [(-.98,-.16),(-.60,.47),(.18,.81),(.86,.54),(1,-.05),(.37,-.47),(-.45,-.47)]
    slope = .49 if kind=='nostril' else 0
    out = [(side*(x+a*dy*slope),y+a*dy,z+c*dz) for a,c in contour]
    inn = [(side*(x+.0038+.82*a*dy*slope),y+.82*a*dy,z+.82*c*dz) for a,c in contour]
    b.sections([out,inn],'sorrel' if kind=='eye' else 'beard',OPEN)
    hub = (side*(x+.0043),y,z)
    b.solid([hub]+inn,[(0,k+1,(k+1)%7+1) for k in range(7)],'ebony')
    if kind=='eye':
        b.jewel((side*(x+.0058),y-.006,z+.003),(.002,.004,.003),'quill')


def crest(b):
    # One mane hugs the arch from poll to withers. The lower hem splits into
    # short sweeping locks rather than a row of independent tufts.
    guide = [(-.356,.869),(-.340,.882),(-.320,.882),(-.289,.867),
             (-.260,.835),(-.236,.800),(-.208,.759),(-.178,.720),
             (-.151,.690),(-.124,.674),(-.098,.666)]
    rows = [[] for _ in range(4)]
    for i,(y,z) in enumerate(guide):
        weight = sin(pi*i/(len(guide)-1))**.55
        scallop = (.011 if i%2 else -.006)*weight
        for row,point in zip(rows, ((-.025*weight-.004,y-.002,z-.018),
                (-.005,y,z+.010*weight),(.022*weight+.005,y+.002,z),
                (.055*weight+.012,y+.029*weight,z-.080*weight+scallop-.012))):
            row.append(point)
    drape(b,rows,'mane')
    b.solid([(-.043,-.356,.853),(.040,-.356,.862),(.003,-.395,.852),
             (-.022,-.425,.832),(-.005,-.393,.873)],[(0,1,4),(0,4,3),(4,2,3),(1,2,4)],'mane')


def horse_head(b):
    # Neck in horizontal sections from chest to poll. Separately shaped throat
    # and crest give a convex dorsal arch, a hollow throatlatch and a full base.
    rings=[]
    for z,front,rear,w in ((.422,-.285,-.097,.082),(.466,-.333,-.108,.099),
            (.581,-.357,-.117,.130),(.633,-.344,-.133,.119),
            (.689,-.329,-.155,.099),(.739,-.312,-.190,.087),(.786,-.325,-.222,.076),
            (.852,-.369,-.290,.062),(.863,-.356,-.313,.047)):
        cy=(front+rear)/2
        rings.append([(w*cos(a)*(1-.12*sin(a)),cy+(rear-cy)*sin(a),z)
                      for a in (tau*i/10 for i in range(10))])
    b.sections(rings,'chestnut',OPEN)
    # Forehead tapers into the nasal bone; the far end opens out again at the
    # softer muzzle. Cross-sections define the jaw pocket under the eye.
    rings=[]
    for y,w,top,girth,bottom in ((-.591,.035,.662,.645,.623),
             (-.578,.054,.682,.655,.615),(-.551,.064,.707,.671,.622),
             (-.525,.059,.730,.691,.650),(-.490,.053,.759,.717,.679),
             (-.453,.057,.789,.749,.700),(-.424,.071,.825,.768,.708),
             (-.397,.080,.856,.789,.710),(-.366,.083,.870,.799,.731),
             (-.334,.073,.868,.807,.751),(-.315,.052,.846,.806,.774)):
        loop = []
        for i in range(10):
            a=tau*i/10
            v=sin(a)
            loop.append((w*cos(a)*(1+.10*v),y,girth+v*((top-girth) if v>0 else (girth-bottom))))
        rings.append(loop)
    b.sections(rings,'chestnut')
    for side in (-1,1):
        # A narrow cup curls around the dark inner ear; each tip has its own tilt.
        ear = [(side*.050,-.329,.848,.025,.031),(side*.054,-.329,.872,.025,.029),
               (side*.059,-.330,.899,.023,.023),(side*(.074 if side<0 else .066),-.329,.933,.009,.012),
               (side*(.080 if side<0 else .068),-.332,.946,.002,.003)]
        b.loft(ear,'chestnut',8,(False,True))
        b.solid([(side*.047,-.355,.875),(side*.067,-.345,.918),(side*.064,-.350,.885),
                 (side*.057,-.356,.877)],[(0,1,3),(1,2,3)],'beard')
        cheek_detail(b,side,.078,-.403,.814,.017,.010,'eye')
        cheek_detail(b,side,.058,-.571,.664,.014,.012,'nostril')
        # Bridle is stitched flat against the cheek, with its bit at the mouth corner.
        strap = [(side*.060,-.345,.856),(side*.080,-.377,.810),
                 (side*.075,-.408,.772),(side*.059,-.465,.724),(side*.061,-.531,.668)]
        drape(b,[[(x+side*.002,y-.005,z+.002) for x,y,z in strap],
                 [(x+side*.002,y+.005,z-.003) for x,y,z in strap]],'welt')
        lip = [(side*.051,-.573,.644),(side*.059,-.553,.644),(side*.060,-.531,.656)]
        drape(b,[lip,[(x,y,z+.0025) for x,y,z in lip]],'beard')
        b.jewel((side*.064,-.533,.659),(.006,.010,.010),'gilt')
        b.rod((side*.064,-.530,.657),(side*.115,-.32,.663),.0038,.0048,'welt',5,OPEN)
    # Quiet leather noseband follows the muzzle instead of masking its taper.
    strip=[]
    for y,z in ((-.519,.687),(-.511,.697)):
        strip.append([(.061*cos(i*tau/10),y,z+.040*sin(i*tau/10)) for i in range(10)])
    b.sections(strip,'welt',OPEN)
    crest(b)


def leg(mesh, side, station):
    front=station=='Front'
    name=station+('.L' if side>0 else '.R')
    x=side*.111
    y=-.190 if front else .194
    knee=y+(-.018 if front else .082)
    mesh.bone(name,(x,y,.453),'Withers')
    mesh.bone(name+'.lower',(x,knee,.246),name)
    upper,lower=mesh.brush(name),mesh.brush(name+'.lower')
    # Hind: thigh points forward to the stifle, gaskin sweeps back to the point
    # of hock. Fore: high scapula, elbow behind girth, knee below the shoulder.
    if front:
        top=[(.224,-.208,.030,.035),(.248,-.209,.041,.043),(.280,-.203,.037,.043),
             (.324,-.183,.041,.053),(.381,-.167,.051,.063),(.442,-.184,.059,.088),
             (.557,-.183,.048,.082),(.591,-.169,.032,.044)]
        shin=[(.052,-.201,.025,.033),(.077,-.180,.030,.037),(.098,-.174,.031,.034),
              (.122,-.180,.023,.029),(.218,-.204,.027,.032),
              (.247,-.210,.039,.040),(.268,-.205,.031,.032)]
        hoof_y=-.207
    else:
        top=[(.222,.274,.028,.035),(.244,.277,.037,.055),
             (.307,.232,.041,.049),(.349,.186,.052,.059),(.382,.157,.060,.064),
             (.421,.171,.071,.071),(.480,.209,.083,.092),(.538,.239,.075,.082),
             (.619,.228,.035,.043)]
        shin=[(.052,.207,.024,.032),(.077,.225,.031,.036),(.099,.232,.031,.036),
              (.126,.238,.023,.029),(.221,.271,.025,.031),
              (.245,.276,.035,.046),(.261,.272,.032,.041)]
        hoof_y=.201
    stance = (.023 if front else -.039) if side<0 else 0
    def levels(stations):
        return [(x+(side*.006 if z>.39 else 0),yy+stance*max(0,1-z/.244),z,w,d) for z,yy,w,d in stations]
    upper.loft(levels(top),'chestnut',7,(True,False))
    lower.loft(levels(shin),'chestnut',7,(False,True))
    # Slightly wider rounded toe, narrower heel, a sloping coronet and a level sole.
    foot=[]
    for z,dy,w,d in ((0,-.010,.039,.054),(.014,-.011,.040,.055),
                      (.059,.006,.029,.035),(.066,.008,.026,.031)):
        ring=[]
        for i in range(8):
            a=tau*i/8-pi/2
            ring.append((x+w*cos(a)*(1-.09*sin(a)),hoof_y+stance*(1-z/.244)+dy+d*sin(a),z))
        foot.append(ring)
    lower.sections(foot,'welt',(True,False))


def destrier(mesh):
    mesh.bone('Withers',(0,0,.474),'Root')
    mesh.bone('HorseHead',(0,-.218,.571),'Withers')
    mesh.bone('Tail',(0,.320,.502),'Withers')
    body=mesh.brush('Withers')
    barrel(body)
    horse_head(mesh.brush('HorseHead'))
    # A hair-heavy tail narrows from its dock, then opens into a single sweeping lock.
    tail=mesh.brush('Tail')
    rings=[]
    for x,y,z,w,d in ((-.031,.519,.169,.009,.018),
            (-.024,.480,.237,.038,.041),(-.020,.453,.294,.053,.051),
            (-.013,.422,.362,.059,.052),
            (0,.376,.492,.041,.040),(0,.349,.525,.033,.035),(0,.322,.537,.029,.028)):
        rings.append([(x+w*(1+.09*cos(3*a))*cos(a),y+d*(1+.09*cos(3*a))*sin(a),z)
                      for a in (tau*i/8 for i in range(8))])
    tail.sections(rings,'mane')
    for side in (-1,1):
        body.rod((side*.115,-.320,.663),(side*.111,-.245,.680),.0048,.0048,'welt',5,OPEN)
        body.rod((side*.111,-.245,.680),(side*.090,-.150,.803),.0048,.004,'welt',5,OPEN)
        for station in ('Front','Hind'):
            leg(mesh,side,station)
    barding(body)
