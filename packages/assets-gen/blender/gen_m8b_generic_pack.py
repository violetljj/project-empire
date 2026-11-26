"""M8B generic buildings and units, exported directly into the model library."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from building_craft import Joinery
from hero_royal import PROFILE as BUILDING_SURFACES
from pbr_craft import finish_pbr
from royal_masonry import remove_buried_faces, royal_palette


# Civic architecture

def _stave_silo(g, x, y, radius, eave):
    from math import cos, sin, tau
    from royal_masonry import spun

    # The capstones overhang the piers, leaving a visible air gap beneath the bin.
    for dx in (-.52, .52):
        for dy in (-.52, .52):
            px, py = x + dx*radius, y + dy*radius
            spun(g, px, py, [(.055,.097),(.105,.085),(.202,.062),(.213,.114),(.259,.100)],
                 7, ['mossstone','ashlar','mortar','creamstone'])
    bottom = .31
    spun(g,x,y,[(.252,.86*radius),(.28,radius),(.313,radius)],14,['wood','dark'])
    spun(g,x,y,[(bottom,.94*radius),(eave,.976*radius)],14,['dark'])
    for i in range(14):
        a, b = tau*(i+.02)/14, tau*(i+.98)/14
        stave = [(x+r*cos(t),y+r*sin(t),z) for z,r in
                 [(bottom,.965*radius),(eave,radius)] for t in (a,b)]
        g.solid(stave,[(0,1,3,2)],('oak','sap','oak','wood','oak')[i%5])
    for z in (bottom+.040, bottom+.30, eave-.05):
        r = radius*(.97+.03*(z-bottom)/(eave-bottom))
        spun(g,x,y,[(z,r+.012),(z+.025,r+.012)],14,['bronze'])
    # Separate shingle courses sweep from a flared drip edge to the lantern.
    h = radius*1.14
    spun(g,x,y,[(eave-.034,radius*1.16),(eave,radius*1.25),(eave+h,.067)],
         14,['wood','rush'])
    for row in range(4):
        f0, f1 = row/4,(row+1)/4
        def roof_point(a, f, lift):
            r = radius*(1.25*(1-f)+.14*f)+lift
            return (x+r*cos(a),y+r*sin(a),eave+h*f+lift*.5)
        for j in range(14):
            a,b = tau*(j+.45*(row%2))/14,tau*(j+.99+.45*(row%2))/14
            top = [roof_point(a,f1,.008),roof_point(b,f1,.008),roof_point(b,f0,.019),
                   roof_point((a+b)/2,f0-.032,.021),roof_point(a,f0,.019)]
            g.solid(top+[roof_point(t,f0-.015,.002) for t in (b,(a+b)/2,a)],
                    [(0,4,3,2,1),(2,3,6,5),(3,4,7,6)],('straw','rush','wheat','straw')[(2*row+j)%4])
    spun(g,x,y,[(eave+h-.013,.071),(eave+h+.027,.064),(eave+h+.066,.032),
                (eave+h+.109,.010)],8,['wood','brass','brass'])


def _open_grain_sack(g, x, y, r, h):
    from math import cos, sin, tau
    from royal_masonry import spun

    z = .070
    spun(g,x,y,[(z,.60*r),(z+.27*h,.96*r),(z+.58*h,r),(z+.86*h,.75*r),
                (z+.93*h,.83*r),(z+h,.76*r),(z+.93*h,.65*r)],
         9,['linen','linen','linen','rush','linen','wood'],x+.17)
    spun(g,x,y,[(z+.90*h,.66*r),(z+.96*h,.55*r),(z+.99*h,.023)],9,['straw','wheat'])
    for i in range(6):
        a = tau*i/6+.35
        g.pillar(x+.42*r*cos(a),y+.42*r*sin(a),z+.94*h,.018,.008,.011,'wheat',5)


def granary(g):
    from math import cos, sin, tau
    from building_craft import Joinery
    from gen_wave4_farm import sheaf
    from gen_wave6_barracks_palisade import earthwork, fieldstone
    from royal_masonry import crest_banner

    earthwork(g,1.96,1.94,.064,('mossstone','slate','stone'),'path')
    _stave_silo(g,-.385,.241,.404,1.28)
    _stave_silo(g,.410,.395,.294,1.012)
    # Cantilevered receiving shed with a sloped plank roof; goods remain visible on the apron.
    for x in (-.735,.36):
        for y,z in ((-.488,.651),(-.085,.856)):
            g.stick((x,y,.057),(x,y,z),.058,'wood')
            g.stick((x,y,z-.18),(x+(.14 if x<0 else -.14),y,z-.02),.039,'oak')
        g.stick((x,-.53,.643),(x,-.035,.886),.077,'wood')
    g.stick((-.79,-.493,.663),(.43,-.493,.663),.061,'oak')
    for i in range(10):
        x = -.815+.143*i
        top = [(x,-.564,.680),(x+.143,-.564,.677),(x+.143,-.018,.931),(x,-.018,.934)]
        g.rings([top,[(a,b,c-.024) for a,b,c in top]],('oak','sap','oak','wood')[i%4])
    for x in (-.57,-.04):
        crest_banner(g,x,-.568,.662,.194,.17)
    for x,y,r,h in [(-.54,-.702,.134,.25),(-.29,-.604,.117,.27),(-.13,-.781,.105,.21)]:
        _open_grain_sack(g,x,y,r,h)
    for x,y,size,lean in ((.36,-.68,1.25,.05),(.61,-.55,1.45,-.04),(.69,-.285,1.12,-.05)):
        bundle = Joinery()
        sheaf(bundle,x,y,size,lean)
        pigments = dict(rope='wood',rye='rush',honey='straw',ochre='rush',silk='wheat')
        g.materials.extend(pigments.get(k,k) for k in bundle.materials)
        start = len(g.verts)
        g.verts.extend(bundle.verts)
        g.faces.extend(tuple(start+i for i in face) for face in bundle.faces)
        for j in range(7):
            a = tau*j/7+.4
            p = (x+lean+.064*cos(a),y+.050*sin(a),.062+.26*size)
            q = (p[0]+.043*cos(a),p[1]+.034*sin(a),p[2]+.128*size)
            g.stick(p,q,.022,'wheat',.006,n=4)
    # Split-lath ladder behind the bins gives the rear elevation a point of access.
    for x in (-.36,-.13):
        g.stick((x,.859,.065),(x,.624,1.22),.034,'oak',n=5)
    for i in range(8):
        y,z=.839-.026*i,.165+.126*i
        g.stick((-.38,y,z),(-.11,y,z),.026,'sap',n=5)
    for i in range(11):
        a = tau*i/11+.10
        fieldstone(g,.85*cos(a),.835*sin(a),.027,.081,.061,.059,a,'mossstone' if i%2 else 'stone')


def _guild_sign(g, x, y, z):
    from math import cos, sin, tau
    from gen_guilds import circular_section

    # An open twelve-tooth wheel is legible against the gable plaster and through its spokes.
    circular_section(g,(x,y,z),.196,.143,.045,24,'brass')
    for j in range(12):
        a = tau*j/12
        outline = [(x+r*cos(a+d),z+r*sin(a+d)) for r,d in
                   ((.186,-.145),(.231,-.088),(.231,.088),(.186,.145))]
        g.front(outline,y-.023,.047,'brass')
    for j in range(3):
        a=tau*j/6
        u,v=.154*cos(a),.154*sin(a)
        g.stick((x-u,y,z-v),(x+u,y,z+v),.025,'bronze')
    g.stick((x,y-.036,z),(x,y+.055,z),.081,'brass',n=8)


def guild_hall(g):
    from math import pi
    from building_craft import Joinery, doorway
    from gen_wave3_houses import casement, slate_roof
    from gen_wave4_civic import crate, plaza
    from gen_wave6_barracks_palisade import earthwork
    from royal_masonry import clipped, crest_banner, masonry_face, opening, place, roof_panels, spun

    earthwork(g,2.94,2.92,.085,('slate','mossstone','stone'),'path')
    plaza(g,0,-.84,2.43,.95,7,4)
    # The chamber oversails a three-bay loggia; a forward cross gable houses the guild seal.
    x,y=-.07,.345
    clipped(g,x,y+.12,.083,2.00,1.12,.16,'mossstone')
    g.box(x,y+.12,.236,1.98,1.105,.74,'mortar')
    for xx,yy,w,a in ((x-.99,y+.12,1.105,-pi/2),(x+.99,y+.12,1.105,pi/2),
                      (x,y+.6725,1.98,pi)):
        wall=Joinery()
        masonry_face(wall,w,.675,5)
        casement(wall,0,-.038,.17,.288,.303)
        place(g,wall,xx,yy,.236,a)
    for j in (-1,0,1):
        px=x+j*.711
        opening(g,px,-.554,.09,.273,.49,.277,.074,.147)
        g.stick((px-.32,-.48,.875),(px-.32,-.069,.875),.088,'wood')
    doorway(g,x,-.10,.115,.53,.686)
    for j in (-1,1):
        casement(g,x+j*.655,-.106,.34,.295,.363)
    clipped(g,x,.247,.891,2.28,1.66,.13,'wood')
    g.box(x,.247,.998,2.219,1.587,.635,'plaster')
    for dx,dy,w,angle,bays in ((x,-.556,2.22,0,6),(x,1.048,2.22,pi,6),
                                (x+1.118,.247,1.59,pi/2,4),(x-1.118,.247,1.59,-pi/2,4)):
        face=Joinery()
        for z in (1.040,1.526,1.61):
            face.box(0,0,z,w+.06,.065,.052,'wood')
        for k in range(bays+1):
            u=w*(k/bays-.5)
            face.box(u,-.02,1.005,.052,.062,.62,'wood')
            if k<bays:
                mid=u+w/(2*bays)
                if k%2==1:
                    casement(face,mid,-.05,1.139,.247,.318)
                    for sign in (-1,1):
                        face.stick((mid-.085,-.103,1.24+sign*.072),(mid+.085,-.103,1.24-sign*.072),
                                   .009,'iron')
                else:
                    face.stick((u,-.028,1.064),(u+w/bays,-.028,1.535),.038,'oak')
        place(g,face,dx,dy,0,angle)
    roof_panels(g,x,.247,1.655,2.47,1.82,.728,'tile')
    # Two sooted chimney pots share a brick stack above the workshop hearth.
    clipped(g,-.795,.606,1.81,.313,.245,.607,'ashlar',.029)
    for course in range(4):
        clipped(g,-.795,.606,2.12+.078*course,.326,.252,.030,'stone',.012)
    clipped(g,-.795,.606,2.410,.345,.270,.058,'creamstone',.016)
    for xx,h in ((-.866,.19),(-.721,.135)):
        spun(g,xx,.606,[(2.46,.056),(2.487,.063),(2.46+h-.035,.046),
                        (2.46+h-.024,.061),(2.46+h,.059)],8,['tile','red','tile','ember'])
        g.pillar(xx,.606,2.46+h,.045,.045,.002,'dusk',8,angle=0)
    cx=.24
    g.front([(cx-.433,1.607),(cx+.433,1.607),(cx,2.206)],-.716,.483,'plaster')
    slate_roof(g,cx,-.423,1.630,.971,.724,.645)
    for s in (-1,1):
        g.stick((cx+s*.41,-.733,1.65),(cx,-.733,2.211),.043,'oak')
    _guild_sign(g,cx,-.765,1.842)
    crest_banner(g,x-.82,-.592,1.521,.235,.463)
    # Trestle workbench, three joined planks, mallet, folio and rolled dyed cloth.
    bx,by=.64,-.995
    for s in (-1,1):
        for t in (-1,1):
            g.stick((bx+s*.34,by+t*.16,.09),(bx+s*.27,by+t*.07,.39),.047,'wood')
    g.stick((bx-.31,by,.245),(bx+.31,by,.245),.046,'wood')
    for j in range(3):
        g.box(bx,by+(j-1)*.093,.382,.81,.090,.048,'oak' if j==1 else 'sap')
    g.box(bx+.185,by,.433,.159,.119,.011,'linen')
    g.stick((bx-.093,by-.062,.445),(bx+.003,by+.053,.445),.021,'wood',n=5)
    g.stick((bx-.133,by-.034,.452),(bx-.061,by-.088,.452),.043,'bronze',n=6)
    crate(g,-.90,-.960,.094,.446,.389,.30)
    crate(g,-.485,-1.13,.094,.289,.262,.215)
    for j,col in enumerate(('team','linen','oxblood')):
        xx=-1.02+.095*j
        g.stick((xx,-1.153,.387),(xx,-.804,.387),.095,col,n=10)
        g.stick((xx,-1.163,.387),(xx,-1.151,.387),.040,'wood',n=8)


# Military architecture

def arsenal(g):
    from math import pi
    from building_craft import Joinery, barrel, doorway
    from gen_royal import square_flag
    from gen_wave4_workshops import stone_ball
    from gen_wave6_barracks_palisade import earthwork
    from hero_royal import lamp
    from royal_masonry import clipped, crest_banner, masonry_face, opening, place, roof_panels, spun

    earthwork(g, 2.91, 2.89, .09, ('soil', 'mossstone', 'stone'), 'path')
    x, y, w, d = -.37, .51, 1.57, 1.23
    clipped(g, x, y, .085, w+.10, d+.10, .14, 'mossstone')
    g.box(x, y, .19, w, d, 1.04, 'mortar')
    for i, (xx, yy, span) in enumerate(((x,y-d/2,w),(x+w/2,y,d),(x,y+d/2,w),(x-w/2,y,d))):
        wall = Joinery()
        masonry_face(wall, span, 1.04, 6)
        if i in (2,3):
            opening(wall, 0,-.055,.46,.133,.242,.135,.035,.047)
            wall.front([(-.132,.46),(.132,.46),(.132,.704),(0,.837),(-.132,.704)],-.033,.023,'dusk')
            for bar in (-.070,0,.070):
                wall.box(bar,-.058,.467,.016,.018,.319,'iron')
        place(g, wall, xx, yy, .19, i*pi/2)
    roof_panels(g,x,y,1.208,1.79,1.46,.488,'tile')
    doorway(g,-.69,-.154,.22,.43,.749)
    opening(g,-.69,-.232,.212,.227,.512,.229,.052,.084)
    lamp(g,-1.055,-.217,.782)
    crest_banner(g,-.041,-.159,1.163,.267,.573)

    # A deep brick forge mouth, riveted iron hood and two unequal flues.
    x,y=.704,.358
    clipped(g,x,y,.092,.902,.790,.905,'mortar')
    for i,(xx,yy,span) in enumerate(((x,y-.395,.878),(x+.451,y,.762),(x,y+.395,.878))):
        wall=Joinery()
        masonry_face(wall,span,.86,5)
        place(g,wall,xx,yy,.12,i*pi/2)
    opening(g,x,-.126,.153,.295,.316,.303,.083,.096)
    g.front([(x-.293,.153),(x+.293,.153),(x+.293,.462),(x+.214,.675),(x,.758),
             (x-.214,.675),(x-.293,.462)],-.067,.035,'glass')
    for j in range(-3,4):
        g.box(x+j*.074,-.095,.154,.024,.023,.581-.030*abs(j)**2,'iron')
    g.box(x,-.106,.427,.559,.036,.033,'iron')
    for xx,yy,lo,hi,r in ((x,y,.93,2.13,.192),(1.026,.724,.93,1.56,.119)):
        spun(g,xx,yy,[(lo,r*1.88),(lo+.087,r*1.88),(lo+.340,r*.92),
                       (hi-.085,r*.81),(hi-.065,r),(hi,r),(hi+.008,r*.76)],
             12,['iron','slate','iron','iron','metal','iron'])
        g.pillar(xx,yy,hi+.007,r*.755,r*.755,.002,'dusk',12,angle=0)
        for h in (lo+.361,hi-.17):
            g.pillar(xx,yy,h,r*.97,r*.97,.030,'bronze',12,angle=0)

    # A hanging foundry sign and a cast bronze presentation piece sit in the open yard.
    for xx in (.48,1.126):
        g.stick((xx,-.576,.095),(xx,-.55,1.079),.092,'wood')
        g.stick((xx,-.850,.102),(xx,-.55,.725),.067,'oak')
        g.stick((xx,-.55,.821),(.803,-.55,1.074),.055,'oak')
    g.stick((.398,-.55,1.081),(1.213,-.55,1.081),.107,'oak')
    g.stick((.789,-.55,1.075),(.789,-.55,.739),.023,'iron',n=6)
    g.pillar(.789,-.55,.59,.111,.088,.152,'bronze',8)
    flag=Joinery()
    square_flag(flag,0,0,0,.512,.384)
    flag.materials=['oxblood' if m=='team' else m for m in flag.materials]
    place(g,flag,1.124,-.55,1.074)

    exhibit=Joinery()
    for xx in (-.341,.262):
        exhibit.box(xx,0,.093,.121,.441,.112,'oak')
        for s in (-1,1):
            exhibit.stick((xx,s*.179,.162),(xx,s*.108,.375),.079,'wood')
    bronze=Joinery()
    spun(bronze,0,0,[(0,.066),(.060,.119),(.132,.166),(.214,.172),(.248,.145),
          (.429,.137),(.451,.152),(.479,.149),(.496,.130),(.857,.101),(.894,.138),
          (.968,.141),(.977,.090)],14,
         ['bronze','bronze','brass','bronze','bronze','brass','brass',
          'bronze','bronze','brass','bronze','brass'])
    bronze.pillar(0,0,.977,.089,.089,.002,'dusk',14,angle=0)
    for v in bronze.verts:
        v.x,v.y,v.z = v.z-.472,v.x,.435+v.y+.071*v.z
    place(exhibit,bronze,0,0)
    place(g,exhibit,-.523,-.803,yaw=-.29)
    for j,(xx,yy) in enumerate(((-1.085,-.409),(-1.21,-.681),(.266,-1.075))):
        barrel(g,xx,yy,.094,.125+.017*(j==0),.294,'dark')
    for j,(xx,yy) in enumerate(((.858,-.932),(1.058,-.939),(.953,-1.087),(.960,-.984))):
        stone_ball(g,xx,yy,.186+(.122 if j==3 else 0),.102,j)


def keep_tower(g):
    from math import pi
    from building_craft import Joinery, doorway
    from gen_royal import square_flag
    from gen_wave6_barracks_palisade import earthwork
    from royal_masonry import battlement, clipped, crest_banner, masonry_face, opening, place, roof_panels

    earthwork(g,1.95,1.94,.072,('mossstone','soil','stone'),'path')
    for z,w,h,mat in ((.065,1.537,.118,'mossstone'),(.171,1.440,.127,'ashlar'),
                      (.280,1.377,.062,'creamstone')):
        clipped(g,0,0,z,w,w,h,mat,.078)
    g.box(0,0,.325,1.302,1.302,1.557,'mortar')
    for side in range(4):
        wall=Joinery()
        masonry_face(wall,1.292,1.552,9)
        # Splayed stone reveals pinch to a narrow crosslet at the rear.
        for level in (.369,.966):
            for xx in (-.355,.355):
                sill=.110 if level<.5 else .092
                z,h=level,.294
                wall.front([(xx-sill,z),(xx+sill,z),(xx+sill,z+h-.074),
                            (xx,z+h),(xx-sill,z+h-.074)],-.034,.023,'dusk')
                for s in (-1,1):
                    wall.front([(xx+s*sill,z),(xx+s*.018,z+.051),
                                (xx+s*.018,z+h-.061),(xx+s*sill,z+h-.074)],-.04,.023,'stone')
                wall.box(xx,-.049,z+h*.51,.091,.012,.026,'dusk')
                wall.box(xx,-.046,z-.014,2*sill+.036,.094,.035,'creamstone')
        for xx in (-.575,0,.575):
            # Corbels step out from the face into the overhanging battlements.
            for k in range(3):
                wall.box(xx,-.022-k*.025,1.384+k*.066,.096+.032*k,.113+k*.074,.078,
                         'creamstone' if k==2 else 'ashlar')
        wall.box(0,-.089,1.563,1.43,.122,.129,'ashlar')
        wall.box(0,-.110,1.671,1.45,.139,.042,'creamstone')
        battlement(wall,0,-.105,1.705,1.005,.128,4)
        yaw=pi*side/2
        px,py=((0,-.651),(.651,0),(0,.651),(-.651,0))[side]
        place(g,wall,px,py,.328,yaw)
    for sx in (-1,1):
        for sy in (-1,1):
            cx,cy=sx*.654,sy*.654
            loops=[]
            for z,r in ((1.588,.076),(1.695,.116),(1.763,.191),(1.837,.203),(2.146,.196)):
                cut=r*.39
                ring=[(-r+cut,-r),(r-cut,-r),(r,-r+cut),(r,r-cut),
                      (r-cut,r),(-r+cut,r),(-r,r-cut),(-r,-r+cut)]
                loops.append([(cx+a,cy+b,z) for a,b in ring])
            g.rings(loops,['mortar']+['stone']*8+['ashlar']*8+['creamstone']*8+['ashlar']*8+['slate'])
            for dx in (-1,1):
                for dy in (-1,1):
                    clipped(g,cx+dx*.118,cy+dy*.118,2.129,.141,.141,.171,'ashlar',.029)
                    clipped(g,cx+dx*.118,cy+dy*.118,2.285,.149,.149,.031,'creamstone',.023)
    doorway(g,0,-.682,.189,.348,.708)
    opening(g,0,-.757,.192,.177,.489,.208,.053,.067)
    for k in range(2):
        clipped(g,0,-.875+k*.082,.073,.52-k*.06,.160,.047*(k+1),'ashlar',.025)
    crest_banner(g,0,-.693,1.645,.278,.554)
    clipped(g,0,0,1.868,1.257,1.257,.176,'slate')
    g.box(0,0,2.024,.859,.831,.184,'ashlar')
    roof_panels(g,0,0,2.169,1.157,1.085,.657,'slate')
    square_flag(g,-.037,0,2.797,.428,.473)


# Foot units

from math import cos, sin, tau
from mathutils import Vector
from hero_figures import OPEN, braid, drape, pigments
from infantry_costumes import BOW, CAT, GUARD, WOLF, feather
from gen_wave6_foot_elites import DYES, GRIPS, SURFACES, champion_face, habit, limbs


def foot_helmet(head, style):
    # The visor line stays above the sculpted eyes. The kettle hat curls up
    # fore and aft, whereas the sallet extends over the nape.
    if style == 'petard':
        head.loft([(0,.002,.684,.102,.099),(0,.005,.716,.097,.095),
                   (0,.011,.752,.072,.075),(0,.013,.770,.034,.043)],'hide',12)
        head.loft([(0,.003,.685,.104,.101),(0,.003,.703,.105,.102)],'welt',12,OPEN)
        for side in (-1,1):
            head.loft([(side*.081,.022,.594,.021,.036),(side*.089,.014,.627,.027,.044),
                       (side*.085,.008,.689,.027,.049)],'hide',7)
            braid(head,[(side*.015,-.068,.746),(side*.051,-.057,.745),
                        (side*.071,.001,.747),(side*.054,.065,.733)],.004,'ochre')
        return
    kettle = style == 'hand_cannoneer'
    levels = ((.094,.095,.684),(.153,.137,.678),(.156,.141,.687),(.101,.104,.706),
              (.083,.088,.737),(.045,.061,.761),(.012,.031,.774)) if kettle else (
              (.102,.118,.641),(.109,.120,.669),(.115,.116,.690),(.100,.099,.707),
              (.091,.092,.730),(.053,.075,.751),(.012,.046,.757))
    rings = []
    for i,(w,d,h) in enumerate(levels):
        ring = []
        for j in range(16):
            a = j*tau/16
            rise = .033*abs(sin(a))**2 if kettle else .045*max(0,-sin(a))-.015*max(0,sin(a))
            ring.append((w*cos(a),d*sin(a)+.011,h+rise*max(0,1-i/4)))
        rings.append(ring)
    head.sections(rings[:2],'steelblue',(False,False))
    head.sections(rings[1:3],'gilt' if kettle else 'silver',OPEN)
    head.sections(rings[2:],'pewter' if kettle else 'steelblue',(False,True))
    braid(head,[(0,-.078,.711),(0,-.060,.747),(0,.004,.776),
                (0,.058,.762),(0,.092,.725)],.005,'gilt' if kettle else 'pewter')


def pavise(body):
    # Five curved staves form a peaked shield with a raised central spine.
    def point(u,t,lip=0):
        x = .172*u*(.78+.22*sin(t*1.9))
        return (x,.126+.057*(1-abs(u))+.016*t+lip,
                .203+t*.478+.028*abs(u)*(1-t)+.047*(1-u*u)*t)
    for i in range(5):
        u,v = -.99+.4*i, -.608+.4*i
        u,v = max(-1,u),min(1,v)
        outline = [point(u,0),point(v,0),point(v,.54),point(v,1),point(u,1),point(u,.54)]
        body.plate(outline,(0,.015,0),'bark' if i%2 else 'wood')
        for low,high,tag in ((.13,.18,'bronze'),(.41,.64,'team'),(.65,.68,'gilt'),(.96,1,'welt')):
            offset = .10*(1-abs((u+v)/2)) if low==.41 or low==.65 else 0
            body.plate([point(u,low+offset,.009),point(v,low+offset,.009),
                        point(v,high+offset,.009),point(u,high+offset,.009)],(0,.003,0),tag)
    for u in (-.84,.84):
        for t in (.16,.40,.91):
            body.jewel(point(u,t,.012),(.008,.005,.008),'gilt')


def foot_ranged(mesh, style, anatomy):
    hand = mesh.brush('Fore.R')
    rear,front = (Vector(h) for h in GRIPS[anatomy])
    forward = (front-rear).normalized()
    side = Vector((forward.y,-forward.x,0)).normalized()
    up = Vector((0,0,1))
    if style == 'heavy_crossbowman':
        pavise(mesh.brush('Chest'))
        end = rear+forward*.330
        hand.rod(rear-forward*.096,end,.021,.025,'wood',7)
        for sign in (-1,1):
            pts = [end+side*sign*v-forward*w for v,w in ((0,0),(.065,.005),(.118,.030),(.170,.075))]
            for j,(a,b) in enumerate(zip(pts,pts[1:])):
                hand.rod(a,b,.018-j*.003,.015-j*.003,'silver' if j!=1 else 'steelblue',6,OPEN)
            hand.rod(pts[-1],rear+forward*.186,.004,.003,'quill',4,OPEN)
        for t in (.02,.25,.31):
            hand.rod(rear+forward*t,rear+forward*(t+.012),.026,.026,'bronze',7,OPEN)
        for sign in (-1,1):
            braid(mesh.brush('Chest'),[(sign*.038,-.091,.397),(sign*.059,-.099,.458),
                  (sign*.095,-.089,.511),(sign*.099,-.067,.540)],.005,'silver')
        return
    hand.rod(rear-forward*.117,front,.029,.024,'wood',8)
    axis = rear+up*.021
    for a,b,r0,r1,tag in ((.012,.047,.032,.038,'bronze'),(.047,.122,.038,.031,'bronze'),
                          (.122,.312,.032,.028,'gold'),(.312,.368,.028,.033,'bronze'),
                          (.368,.385,.034,.034,'gilt')):
        hand.rod(axis+forward*a,axis+forward*b,r0,r1,tag,10,(False,True))
    hand.rod(axis+forward*.385,axis+forward*.386,.022,.021,'pitch',10,(False,True))
    ember = rear+Vector((.045,-.042,.077))
    braid(hand,[rear+Vector((.05,-.024,.02)),rear+Vector((.075,-.045,.055)),ember],.005,'reed')
    hand.jewel(ember,(.008,.008,.010),'ember')
    body = mesh.brush('Chest')
    for sign in (-1,1):
        points=[(sign*x,y,z) for x,y,z in ((-.102,-.068,.550),(-.047,-.098,.503),
                                            (.003,-.107,.469),(.050,-.095,.427),(.092,-.065,.385))]
        drape(body,[[(x-.012,y-.004,z) for x,y,z in points],[(x+.012,y-.004,z) for x,y,z in points]],'welt')
    for i in range(4):
        x,y,z=-.082+i*.044,-.107+.018*abs(i-1.5),.520-i*.030
        body.rod((x,y,z),(x+.006,y-.004,z-.041),.009,.014,'wood',6)
        body.jewel((x,y-.010,z),(.012,.009,.007),'bronze')


def sapper_cask(body):
    # The barrel lies across both palms. Staves taper toward the recessed end grain.
    def ring(x,r):
        return [(x,-.164+r*cos(i*tau/12),.454+r*sin(i*tau/12)) for i in range(12)]
    rings=[ring(x,r) for x,r in ((-.167,.092),(-.145,.112),(-.067,.126),(.060,.126),(.142,.112),(.164,.091))]
    for idx in range(12):
        j=(idx+1)%12
        drape(body,[[row[idx],row[j]] for row in rings],('wood','bark','hide')[idx%3])
    for end in (rings[0],rings[-1]):
        body.solid(end,[tuple(range(12))],'wood')
    for x,r in ((-.146,.114),(-.078,.126),(.076,.126),(.143,.113)):
        body.sections([ring(x-.008,r),ring(x-.006,r+.004),
                       ring(x+.006,r+.004),ring(x+.008,r)],'steelblue',OPEN)
        body.jewel((x,-.168-r,.461),(.005,.004,.008),'gilt')
    braid(body,[(-.014,-.178,.576),(.008,-.180,.602),(.034,-.165,.620),
                (.059,-.170,.614)],.007,'reed')
    for x,y,z,r in ((.060,-.170,.616,.012),(.067,-.174,.633,.005),(.050,-.173,.641,.004)):
        body.jewel((x,y,z),(r,r*.75,r*1.4),'ember')


def eagle_plumage(mesh):
    from infantry_regalia import jacquard_shield, painted_club
    h,body = mesh.brush('Head'),mesh.brush('Chest')
    h.loft([(0,.009,.681,.098,.096),(0,.012,.703,.103,.103),
            (0,.021,.734,.089,.087),(0,.031,.747,.061,.058)],'teal',12)
    h.loft([(0,.008,.682,.102,.099),(0,.008,.696,.105,.100)],'gold',12,OPEN)
    beak = [(-.053,-.084,.721),(.053,-.084,.721),(.036,-.117,.705),
            (0,-.139,.671),(-.036,-.117,.705),(0,-.116,.733)]
    h.solid(beak,[(0,1,5),(1,2,5),(2,3,5),(3,4,5),(4,0,5),(0,4,3,2,1)],'gilt')
    for i in range(13):
        t=(i-6)/6
        root=Vector((.070*t,.035,.710))
        tip=Vector((.156*t,.104+.031*abs(t),.803+.089*(1-t*t)))
        feather(h,root,tip,.020,'teal' if i%3 else 'plume')
        feather(h,root.lerp(tip,.72),tip,.010,'gilt' if i%3==0 else 'jade')
    for sign in (-1,1):
        for i in range(8):
            t=i/7
            origin=Vector((sign*(.034+.088*t),.077,.536-.018*t))
            tip=Vector((sign*(.112+.154*t),.135+.018*sin(t*3),.322+.241*t+.085*t*t))
            feather(body,origin,tip,.027,'teal' if i%2 else 'jade')
            feather(body,origin.lerp(tip,.71),tip,.016,'plume' if i%3 else 'gilt')
        braid(body,[(sign*.035,.106,.405),(sign*.085,.117,.459),(sign*.142,.113,.520),
                    (sign*.194,.124,.548)],.008,'ochre')
    painted_club(mesh.brush('Fore.R'),GRIPS[CAT][0])
    jacquard_shield(mesh.brush('Fore.L'),GRIPS[CAT][1],True)


def build_foot(kind):
    from common_utils import make_pbr_material
    from gen_elite_infantry import perform
    from pbr_craft import finish_pbr
    from unit_mesh import UnitMesh
    anatomy={'heavy_crossbowman':BOW,'hand_cannoneer':GUARD,'petard':WOLF,'eagle_scout':CAT}[kind]
    mesh = UnitMesh(kind)
    pigments(mesh)
    limbs(mesh,anatomy)
    body=mesh.brush('Chest')
    habit(body,anatomy)
    head=champion_face(mesh,anatomy)
    # Dye the underlying garment before adding its insignia and props.
    dyes={'heavy_crossbowman':{'madder':'pewter','steelblue':'team'},
          'hand_cannoneer':{'silver':'hide','pewter':'welt'},
          'petard':{'steelblue':'ochre','indigo':'fern'},
          'eagle_scout':{'leopard':'teal'}}[kind]
    mesh.face_materials=[dyes.get(tag,tag) for tag in mesh.face_materials]
    if kind=='eagle_scout':
        eagle_plumage(mesh)
    else:
        foot_helmet(head,kind)
        if kind=='petard':
            sapper_cask(body)
        else:
            foot_ranged(mesh,kind,anatomy)
    extra=DYES.copy()
    if kind=='eagle_scout':
        extra.update(tan=('a87350','skin'),cheek=('c79068','skin'))
    for tag in set(mesh.face_materials).intersection(extra):
        code,_ = extra[tag]
        rgb=[int(code[i:i+2],16)/255 for i in (0,2,4)]
        linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
        mesh.palette[tag]=make_pbr_material('M8B '+tag,(*linear,1))
    emission={}
    if 'ember' in mesh.face_materials:
        emission['ember']=make_pbr_material('MAT_WICK_EMBER',(1,.21,.032,1),
            emission_color=(1,.15,.012,1),emission_strength=.72)
        mesh.palette['ember']=emission['ember']
    if kind in ('petard','eagle_scout'):
        for p in [*mesh.vertices,*(origin for origin,_ in mesh.bones.values())]:
            p.y-=.17*max(0,p.z-.32)
            p.x*=1.08 if kind=='petard' else .97
    rig=mesh.assemble()
    obj=next(child for child in rig.children if child.type=='MESH')
    profiles=SURFACES | {'ember':'ember'}
    finish_pbr(obj,[profiles[tag] for tag in mesh.face_materials],emissive_materials=emission)
    perform(rig,GUARD if kind=='petard' else anatomy)
    if kind=='petard':
        sapper_motion(rig)


def sapper_motion(rig):
    import bpy
    from math import radians
    from mathutils import Matrix
    # Weight shifts through the knees and chest together: both hands stay on the cask.
    rig.animation_data.action=bpy.data.actions['attack']
    for frame,load,push in ((1,0,0),(8,.5,0),(15,1,0),(18,.22,1),(22,0,.90),(27,0,.35),(35,0,0)):
        for joint,angle in (('Chest',26*load-18*push),('Head',-12*load+10*push),
                            ('Thigh.R',-19*load+8*push),('Shin.R',28*load),
                            ('Thigh.L',-11*load-6*push),('Shin.L',16*load)):
            bone=rig.pose.bones[joint]
            bone.rotation_euler=(radians(angle),0,0)
            bone.keyframe_insert(data_path='rotation_euler',frame=frame,group=joint)
        root=rig.pose.bones['Root']
        root.location=(0,-.055*push,-.008*load)
        root.keyframe_insert(data_path='location',frame=frame,group='Root')
    rig.animation_data.action=None
    for bone in rig.pose.bones:
        bone.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


# Mounted units

def field_saddle(mesh, seat_base, width, camel):
    """Cut a stepped blanket around each flank, with a woven border following its folds."""
    from math import cos, pi
    from hero_figures import OPEN, braid

    b = mesh.brush('Withers')
    for side in (-1, 1):
        rows = [[], [], [], [], []]
        for j in range(9):
            t = (j - 4) / 4
            y = .015 + (.244 if camel else .186) * t
            lean = .015 * t * t
            x = width * (1 - .11 * t * t)
            hem = seat_base - (.126 if camel else .091) + .068 * t*t + .013*cos(j*pi)
            rows[0].append((side*.024, y, seat_base+.18-lean))
            rows[1].append((side*x*.83, y, seat_base+.153-lean))
            rows[2].append((side*(x+.031), y, seat_base+.048))
            rows[3].append((side*(x+.040), y, hem+.028))
            rows[4].append((side*(x+.039), y, hem))
        for a, c, pigment in zip(rows, rows[1:], ('welt','team','team','madder' if camel else 'oat')):
            b.fabric([a,c], pigment, side>0)
        for j in (1, 3, 5, 7):
            x, y, z = rows[3][j]
            p = [(x+side*.004, y+dy, z+dz) for dy,dz in
                 ((-.026,.041),(0,.066),(.026,.041),(0,.015))]
            b.plate(p, (side*.002,0,0), 'oat' if camel else 'welt')
            if camel:
                b.rod((x,y,z-.022),(x+side*.006,y,z-.073),.007,.014,'ochre',5,OPEN)
        braid(b, [(side*.093,-.074,seat_base+.174),(side*(width+.006),-.069,seat_base+.084),
                  (side*(width+.045),-.046,seat_base-.036),(side*.146,-.025,seat_base-.121)], .009,'welt')
        if not camel:
            # Short floating leather breast scales leave the entire neck in view.
            for j in range(5):
                y = -.272+.043*j
                x = side*(.132+.011*j)
                z = seat_base+.069-.008*j
                b.plate([(x,y-.022,z),(x+side*.016,y+.023,z+.014),
                         (x+side*.026,y+.033,z-.063),(x+side*.012,y,z-.085),
                         (x+side*.004,y-.020,z-.052)],(side*.007,0,0),'hide' if j%2 else 'welt')
                b.jewel((x+side*.018,y+.004,z-.012),(.006,.009,.007),'gilt')
    b.loft([(0,.002,seat_base+.137,.13,.141),(0,.004,seat_base+.176,.105,.122)],'hide',10)


def desert_roundel(mesh, seat):
    from math import sin, cos, tau
    from hero_figures import OPEN

    fore = mesh.brush('Fore.L', seat)
    def ring(radius, depth, count=16):
        return [(.194+radius*cos(a),-.159+.35*radius*cos(a)-depth,.19+radius*sin(a))
                for a in (tau*i/count for i in range(count))]
    for radius, outer, depth, rise, pigment in ((.034,.103,.045,.023,'hide'),(.103,.115,.023,.015,'brass'),
                                                (.115,.115,.015,0,'welt'),(.115,.028,0,.010,'leather')):
        fore.sections([ring(radius,depth),ring(outer,rise)],pigment,OPEN)
    fore.rod((.194,-.195,.19),(.194,-.219,.19),.037,.016,'gilt',10)
    for j in range(8):
        a = tau*j/8
        fore.jewel((.194+.081*cos(a),-.188+.028*cos(a),.19+.081*sin(a)),(.009,.005,.009),'brass')


def camel_pace(rig):
    """Change the horse's diagonal trot to a lateral pace with a gentle saddle roll."""
    from math import cos, pi, radians, sin
    import bpy
    from mathutils import Matrix

    rig.animation_data.action = bpy.data.actions['walk']
    for i in range(9):
        frame = 1 + 3*i
        phase = i*pi/4
        for side, offset in (('R',0),('L',pi)):
            for station, lag in (('Front',0),('Hind',.26)):
                leg = station+'.'+side
                t = phase+offset+lag
                for bone, pitch in ((leg,22*sin(t)), (leg+'.lower',(29 if station=='Front' else -26)*max(0,cos(t)))):
                    joint = rig.pose.bones[bone]
                    joint.rotation_euler = (radians(pitch),0,0)
                    joint.keyframe_insert(data_path='rotation_euler', frame=frame, group=bone)
        for name, pitch, roll in (('Chest',-1.8*sin(2*phase),-2.8*cos(phase)),
                                  ('HorseHead',2.1*sin(2*phase),1.3*cos(phase))):
            joint = rig.pose.bones[name]
            joint.rotation_euler = (radians(pitch),radians(roll),0)
            joint.keyframe_insert(data_path='rotation_euler',frame=frame,group=name)
    rig.animation_data.action = None
    for joint in rig.pose.bones:
        joint.matrix_basis = Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def build_mounted(kind):
    from gen_wave6_mounted_elites import PROFILE, camel, horse, paint, rider
    from gen_mounted_elites import PaintedMount, mounted_attack, weapons
    from hero_figures import OPEN, braid
    from mathutils import Vector
    from pbr_craft import finish_pbr
    from unit_motion import animate_unit

    is_camel = kind == 'camel_rider'
    dress = 'imperial_camel' if is_camel else 'cavalry_archer'
    mesh = PaintedMount(kind)
    paint(mesh,dress)
    mesh.bone('Root',(0,0,0))
    z,width = camel(mesh) if is_camel else horse(mesh,'steppe_mangudai')
    seat = z+.158
    field_saddle(mesh,z,width,is_camel)
    rider(mesh,dress,seat)
    if is_camel:
        desert_roundel(mesh,seat)
        chest = mesh.brush('Chest',seat)
        chest.fabric([[(-.087,-.091,.286),(-.053,-.098,.285)],
                      [(.013,-.108,.207),(.045,-.107,.209)],
                      [(.078,-.066,.145),(.098,-.051,.152)]], 'hide')
    else:
        head = mesh.brush('Head',seat)
        head.loft([(0,0,.437,.100,.086),(0,.004,.459,.106,.097),
                   (0,.009,.474,.099,.089)],'fur',14,OPEN)
        head.loft([(0,.006,.469,.100,.089),(0,.011,.503,.081,.071),
                   (-.006,.023,.547,.046,.046),(-.018,.037,.583,.011,.014)],'hide',14)
        braid(head,[(0,-.084,.473),(0,-.058,.509),(-.007,-.022,.547),(-.018,.03,.583)],.004,'oat')
    cut = len(mesh.groups['Chest'])
    weapons(mesh,dress,seat)
    if not is_camel:
        # The archer rides with an accessible hip quiver slung backwards on his right.
        for idx in mesh.groups['Chest'][cut:]:
            v = mesh.vertices[idx]
            h = v.z - seat
            v += Vector((-.036,.014+.26*h,-.148))
    rig = mesh.assemble()
    model = next(obj for obj in rig.children if obj.type=='MESH')
    finish_pbr(model, [PROFILE[tag] for tag in mesh.face_materials])
    animate_unit(rig,'knight',True)
    mounted_attack(rig,dress)
    if is_camel:
        camel_pace(rig)


# Direct export entry point

BUILDINGS = ('granary', 'guild_hall', 'arsenal', 'keep_tower')
FOOT = ('heavy_crossbowman', 'hand_cannoneer', 'petard', 'eagle_scout')
MOUNTED = ('camel_rider', 'nomad_horse_archer')


def build_structure(kind):
    recipe, tiles = {
        'granary': (granary, 2), 'guild_hall': (guild_hall, 3),
        'arsenal': (arsenal, 3), 'keep_tower': (keep_tower, 2),
    }[kind]
    geometry = Joinery()
    recipe(geometry)
    remove_buried_faces(geometry)
    # Leave the same nine-centimetre placement margin on all four edges.
    x, y, z = zip(*geometry.verts)
    cx, cy, ground = (min(x) + max(x)) / 2, (min(y) + max(y)) / 2, min(z)
    sx, sy = (tiles - .18) / (max(x) - min(x)), (tiles - .18) / (max(y) - min(y))
    for point in geometry.verts:
        point.x, point.y, point.z = (point.x - cx) * sx, (point.y - cy) * sy, point.z - ground
    palette = royal_palette()
    palette['cord'] = palette['linen']
    model = geometry.object(kind, palette, ao=True)
    # The guild's leaded windows use the softer amber of the royal glass palette.
    surfaces = (('glass' if tag == 'glass' else BUILDING_SURFACES[tag])
                for tag in geometry.materials)
    finish_pbr(model, surfaces, emissive_materials={'glass': palette['glass'][0]})


def export_asset(directory, kind):
    reset_scene()
    flags = {'export_tangents': True, 'export_vertex_color': 'ACTIVE'}
    if kind in BUILDINGS:
        build_structure(kind)
        folder = 'buildings'
    else:
        (build_foot if kind in FOOT else build_mounted)(kind)
        flags.update(rigid_parts=True, export_animation_mode='ACTIONS',
                     export_skins=True, export_force_sampling=True)
        folder = 'units'
    export_glb(str(directory / folder / (kind + '.glb')), **flags)


if __name__ == '__main__':
    output, only = generator_args()
    for asset in selected_assets(BUILDINGS + FOOT + MOUNTED, only, key=str):
        export_asset(output, asset)
