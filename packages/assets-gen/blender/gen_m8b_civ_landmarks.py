"""Eight unique civilization landmarks. Blender front is -Y. One metre is one tile."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mathutils import Vector
from building_craft import Joinery, doorway, palette
from civ6_details import archrow, banner, face, front_disc, stair
from common_utils import export_glb, make_pbr_material, reset_scene
from gen_courts import paintbox, tube
from gen_guilds import GuildGeometry, guild_palette
from gen_wave6_civ_houses import DYES, PROFILES
from gen_wave6_royal_ages import COLORS, SURFACE
from generator_cli import generator_args, selected_assets
from landmark6_carving import cloth, turn
from pbr_craft import finish_pbr
from royal_masonry import clipped, opening, place, spun


def build(directory, only=None):
    recipes = [(chapter_house,3,'silt'), (ovoo_pasture,2,'verge'), (imperial_academy,3,'paving'),
               (caravanserai_palace,3,'sand'), (mead_hall,3,'verge'), (aqueduct_cistern,2,'silt'),
               (sun_pyramid,3,'verge'), (steam_foundry,3,'silt')]
    profiles = SURFACE | PROFILES | {
        'silt':'earth', 'verge':'earth', 'paving':'stone', 'sand':'earth', 'lichen':'earth',
        'roof_blue':'shingle', 'blue_lip':'shingle', 'smoke':'stone', 'brick':'masonry',
        'glass_red':'glass_red', 'glass_blue':'glass_blue', 'glass_amber':'amber',
        'cinder':'granite', 'boiler':'armour', 'water':'water', 'fire_glow':'flame',
    }
    colors = COLORS | DYES | {'blue_lip':'596d81','roof_blue':'374963','brick':'9b4a38',
                              'cinder':'413e40','boiler':'495356'}
    for recipe,tiles,soil in selected_assets(recipes,only,key=lambda entry:entry[0].__name__):
        name = recipe.__name__
        reset_scene()
        g = GuildGeometry()
        stone_verge(g,tiles,soil,len(name))
        recipe(g)
        g.cull_interior()
        obj = g.object(name, guild_palette() | paintbox() | palette(colors), ao=True)
        coatings = {}
        used = [profiles[ink] for ink in g.materials]
        for ink,rgb,strength in [('flame',(1,.23,.026,1),1.45),('lamp_silk',(1,.16,.045,1),.72),
                                 ('glass_red',(.88,.09,.041,1),.76),('glass_blue',(.14,.37,.78,1),.46)]:
            if ink in used:
                coatings[ink] = make_pbr_material('MAT_'+ink.upper(),rgb,.4,emission_color=rgb,emission_strength=strength)
        if 'water' in used:
            coatings['water'] = make_pbr_material('MAT_POOL_WATER',(.069,.49,.54,1),roughness=.12,metallic=.22,specular_ior=.66)
        finish_pbr(obj,used,emissive_materials=coatings)
        obj.data.calc_loop_triangles()
        triangles = len(obj.data.loop_triangles)
        ceiling = 6500 if tiles==2 else 8500
        if triangles > ceiling:
            raise ValueError(f'{name}: {triangles} triangles exceed {ceiling}')
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
        print(f'{name}: {triangles} triangles',flush=True)


def stone_verge(g, tiles, soil, seed):
    # The broadest ring is at ground level. Split stone shoulders, a sloping
    # rim and a gap in the flagstones mark the threshold without a square lip.
    rim = [(-.84,-.96),(-.44,-1),(-.12,-.98),(.31,-.96),(.72,-.98),(.96,-.79),
           (1,-.43),(.97,-.12),(.99,.36),(.92,.79),(.70,.98),(.27,.96),
           (-.12,1),(-.55,.98),(-.83,.90),(-.97,.71),(-.96,.37),(-1,-.07),(-.98,-.60)]
    def ring(r, h, rough):
        return [(r*x,r*y,h+rough*cos(i*2.13+seed)) for i,(x,y) in enumerate(rim)]
    r = tiles/2
    g.rings([ring(r,0,0),ring(r-.018,.032,.007),ring(r-.093,.075,0)],
            ['silt'] + ['mossstone' if i%4==0 else soil for i in range(len(rim))] + [soil]*(len(rim)+1))
    for i,(x,y) in enumerate(rim):
        if y < -.8 and abs(x)<.5: continue
        a,b = (r-.074)*x, (r-.074)*y
        spun(g,a,b,[(.030,.063),(.063,.073),(.081+.018*sin(i+seed),.044)],
             5,['mossstone','stone' if i%3 else 'lichen'],i*1.32)


def chapter_house(g):
    from gen_guilds import gable, rose_window, side_window, slate_nave_roof
    x, front = -.38, -.90
    clipped(g,x,.12,.071,1.46,2.15,.16,'mossstone')
    clipped(g,x,.12,.216,1.32,2.04,1.03,'ashlar')
    gable(g,x,.12,1.24,1.32,2.04,.84,'limestone')
    slate_nave_roof(g,x,.12,1.25,1.48,2.22,.88)
    for sign in (-1,1):
        for y in (-.81,-.18,.46,1.04):
            xx=x+sign*.646
            clipped(g,xx,y,.078,.23,.18,.42,'mortar',.025)
            g.stick((xx+sign*.05,y,.43),(xx,y,1.27),.139,'limestone',.084)
        cloth(g,x+sign*.48,front-.035,.48,.20,.49)
    for y in (-.53,.13,.76):
        side_window(g,x+.654,y,.48,.28,.65)
    g.front([(x-.20,.14),(x+.20,.14),(x+.20,.61),(x,.85),(x-.20,.61)],
            front-.011,.033,'dark')
    opening(g,x,front-.15,.139,.235,.42,.28,.076,.118,True)
    stair(g,x,-1.33,.077,.65,4,.093,.025)
    rose_window(g,x,front-.043,1.30,.287)
    for y,z,scale in ((-.69,2.12,1),(.97,2.12,.63)):
        spun(g,x,y,[(z,.083),(z+.075*scale,.10),(z+.21*scale,.026)],8,['bronze','gold'])
        g.box(x,y,z+.17*scale,.043*scale,.042*scale,.30*scale,'gold')
        g.box(x,y,z+.345*scale,.21*scale,.042*scale,.043*scale,'gold')
    # A separate, open mews: the stalls and the rack read through its arcade.
    archrow(g,1.17,.22,.074,3,.52,.48,.15,side=True)
    for y in (-.62,-.10,.42,.95):
        g.box(.71,y,.078,.66,.047,.43,'oak')
        g.stick((.39,y,.51),(1.23,y,.51),.044,'sap')
    g.rings([[(xx,yy,z) for xx,z in ((.27,1.24),(1.33,.94),(1.33,.88),(.27,1.18))]
             for yy in (-.72,1.13)],'roof_blue')
    for j in range(5):
        xx=.31+j*.237
        g.stick((xx,-.74,1.243-(xx-.27)*.283),(xx,1.14,1.243-(xx-.27)*.283),.025,'lead')
    shield=[(.28,.79),(.52,.79),(.50,.62),(.40,.52),(.30,.62)]
    g.front(shield,-.75,.031,'team')
    g.box(.40,-.761,.60,.025,.014,.16,'gold'); g.box(.40,-.761,.69,.116,.014,.025,'gold')
    for y in (-1.20,-.965):
        g.stick((.61,y,.079),(1.10,y,.079),.065,'wood')
    g.box(.87,-1.08,.29,.49,.065,.047,'oak')
    for i in range(5):
        a=.65+.096*i
        g.stick((a,-1.15,.091),(a+.043,-1.07,.76+.046*(i%2)),.023,'oak')
        g.pillar(a+.043,-1.07,.75+.046*(i%2),.032,.003,.114,'metal',5)


def ovoo_pasture(g):
    from gen_steppe import wool_tent
    from gen_wave3_stable import hay
    cx, cy = .09, .07
    wool_tent(g, -.52, .49, .31)
    hay(g, -.54, -.29, .078, .31, .21, .17, -.27)
    # The cairn is dry-stacked in shrinking, staggered rings of individual river stones.
    for layer, (n,r,z) in enumerate(((10,.29,.077),(9,.25,.18),(8,.20,.283),(6,.142,.385),(4,.08,.49))):
        for i in range(n):
            a = tau*i/n + layer*1.79
            w = .115 + .019*sin(3*a+layer)
            x, y = cx + r*cos(a), cy + r*sin(a)
            rings = [[(x+s*w*cos(b), y+s*w*.79*sin(b), z+dz+.014*sin(b+a))
                      for b in (a+j*tau/6 for j in range(6))]
                     for s,dz in ((.91,0),(1,.062),(.61,.123))]
            g.rings(rings, ('stone','ashlar','slate','mossstone')[(layer+i)%4])
    g.stick((cx,cy,.09),(cx,cy,1.52),.056,'mahogany',.036,n=7)
    g.stick((cx-.15,cy,1.39),(cx+.15,cy,1.39),.034,'brass',n=6)
    for i in (-1,0,1):
        x = cx + i*.12
        spun(g,x,cy,[(1.13+.044*abs(i),.009),(1.24,.040),(1.345,.024),(1.385,.013)],7,['dark','hide','bone'])
    turn(g,cx,cy,[(1.46,.025),(1.51,.049),(1.59,.006)],'brass',8)
    # A drooping cord is the actual top seam of each row of wind-horse pennants.
    dyes = ('team','madder','saffron','cyan','bone')
    for k,(x,y,h) in enumerate(((-.75,.10,.32),(-.25,-.72,.39),(.75,-.41,.46),(.68,.66,.56))):
        def line(t):
            return Vector((cx+(x-cx)*t,cy+(y-cy)*t,1.27+(h-1.27)*t-.085*sin(pi*t)))
        g.stick((x,y,.071),(x,y,h+.06),.039,'oak',.028,n=6)
        tube(g,[line(j/6) for j in range(7)],.008,'cord',4)
        for j in range(5):
            p, q = line(.075+j*.177), line(.209+j*.177)
            lower = Vector((.041,.033,-.118+.012*cos(j+k)))
            face(g,[p,q,q+lower,p+lower+Vector((.035,0,-.018))],dyes[(j+k)%5],(y-cy,cx-x,.1))
    fence = [(.02+.80*cos(a),-.04+.76*sin(a)) for a in (-1.90+i*.34 for i in range(11))]
    for i,(x,y) in enumerate(fence):
        g.stick((x,y,.072),(x,y,.39+.026*sin(i)),.056,'oak',.045,n=7)
        if i:
            for z in (.183,.315):
                g.stick((*fence[i-1],z),(x,y,z),.038,'wood',n=5)
    clipped(g,-.45,-.56,.077,.42,.16,.105,'oak',.022)
    g.box(-.45,-.56,.182,.36,.093,.006,'water')


def imperial_academy(g):
    from gen_age_landmarks import gilded_instrument
    from gen_courts import lantern
    cy = .10
    corner = lambda i: Vector((cos(tau*(i+.5)/8),sin(tau*(i+.5)/8),0))
    spun(g,0,cy,[(.074,1.16),(.16,1.22),(.39,1.16),(.44,1.22)],8,['basalt','ashlar','lightstone'])
    stair(g,0,-1.41,.075,.80,6,.105,.060)
    for z,r,eave in ((.438,.89,1.09),(1.385,.61,1.88)):
        # The interior wall leaves a continuous covered gallery behind the cinnabar columns.
        turn(g,0,cy,[(z,r*.73),(eave,r*.73)],'lacquer',8)
        for i in range(8):
            v, w = corner(i), corner(i+1)
            x, y = r*v.x,cy+r*v.y
            spun(g,x,y,[(z,.083),(z+.077,.077),(z+.103,.056),(eave-.08,.053),(eave,.100)],
                 8,['paving','brass','cinnabar','jade'])
            g.stick((x,y,eave-.076),(r*w.x,cy+r*w.y,eave-.076),.080,'team')
            mid = (v+w)*(.5*r*.74)
            for t in (-.11,0,.11):
                p = mid+(w-v)*t*r
                g.stick((p.x,cy+p.y,z+.11),(p.x,cy+p.y,eave-.13),.022,'saffron')
        # Six flutes per facet bend into the eight upturned hip ridges.
        for i in range(8):
            def tile(t,s):
                v = corner(i).lerp(corner(i+1),t)
                lift = .138*(2*t-1)**4*(1-s)**2
                radius = r*(1.36-.70*s)
                return (radius*v.x,cy+radius*v.y,eave+.045+.258*s*s+lift)
            for j in range(6):
                for row in range(3):
                    t,u = j/6,(j+1)/6
                    face(g,[tile(t,row/3),tile(u,row/3),tile(u,(row+1)/3),tile(t,(row+1)/3)],
                         ('jade','celadon','celadon')[(i+j+row)%3],(0,0,1))
                tube(g,[tile(j/6,s) for s in (0,.33,.67,1)],.019 if j==0 else .008,'gilt' if j==0 else 'cyan',4)
    spun(g,0,cy,[(2.15,.46),(2.20,.49),(2.24,.43),(2.27,.31)],8,['basalt','brass','cyan'])
    gilded_instrument(g,0,cy,2.70,.48)
    for s in (-1,1):
        lantern(g,s*.45,cy-.825,1.06,.77)
        g.stick((s*.78,-.79,.09),(s*.78,-.79,.93),.035,'cinnabar',n=6)
        banner(g,s*.78,-.80,.90,.22,.33)
        x, y = s*.60,-1.13
        clipped(g,x,y,.075,.26,.30,.115,'basalt')
        spun(g,x,y,[(.19,.11),(.28,.10),(.34,.086),(.39,.075)],8,['lightstone','stone','lightstone'])
        turn(g,x,y-.034,[(.345,.054),(.39,.125),(.47,.12),(.52,.063)],'stone',9)
        g.bevel_box(x,y-.12,.367,.115,.095,.074,'lightstone',.02)
        for dx in (-.065,.065):
            g.pillar(x+dx,y-.012,.467,.042,.026,.079,'lightstone',5)
            g.bevel_box(x+dx,y-.10,.19,.077,.091,.061,'lightstone',.016)


def caravanserai_palace(g):
    from gen_caravanserai import mosaic, spice_stall
    from gen_courts import arcade, awning, bulb, vase
    from gen_wave4_plants import coconut_palm
    # Horseshoe arcades turn inward around the trading yard. The central iwan
    # opens straight down the tiled processional axis and up into the dome.
    for x in (-.91, 0, .91):
        arcade(g,x,.26,.075,.72,.85,.19)
    g.box(0,1.06,.075,2.60,.15,.88,'adobe')
    clipped(g,0,.67,.955,2.68,1.03,.095,'sand_light')
    clipped(g,0,.67,1.05,2.63,1.0,.047,'glaze')
    for side in (-1,1):
        for y in (-.69,-.075):
            arcade(g,side*1.04,y,.075,.51,.58,.145,90)
        g.box(side*1.22,.72,.075,.18,.86,.88,'adobe')
        clipped(g,side*1.15,-.25,.695,.46,1.70,.074,'terrace')
        g.box(side*1.33,-.25,.075,.09,1.67,.625,'adobe')
        g.box(side*1.15,-.25,.765,.439,1.66,.045,'enamel')
    spun(g,0,.64,[(1.095,.46),(1.15,.52),(1.34,.52),(1.38,.55)],12,
         ['sand_light','enamel','pale_gold'],pi/12)
    start=len(g.materials)
    bulb(g,0,.64,1.36,.62,.77)
    gilt={'ocean':'honey_gold','glaze':'pale_gold','enamel':'gold'}
    g.materials[start:]=[gilt.get(tag,tag) for tag in g.materials[start:]]
    for i in range(17):
        x=(i-8)*.148
        g.front([(x-.050,1.013),(x,1.047),(x+.050,1.013),(x,.981)],.148,.008,
                'enamel' if i%2 else 'ocean')
    for side,colors in ((-1,['madder','ivory','team','ivory','madder']),(1,['team','saffron','team','saffron','team'])):
        x=side*.90
        awning(g,x,-.64,.80,.71,.60,.20,colors)
        if side < 0:
            start=len(g.materials)
            spice_stall(g,x,-1.04)
            dyes={'cedar':'pinewood','dyed_clay':'tile','basket':'wood','paprika':'cinnabar','turmeric':'saffron','pepper':'coffee'}
            g.materials[start:]=[dyes.get(tag,tag) for tag in g.materials[start:]]
        else:
            clipped(g,x,-1.02,.075,.68,.33,.19,'oak')
            for j,tint in enumerate(('wine','indigo','saffron','team','madder')):
                px=x+(j-2)*.114
                g.stick((px,-1.18,.314),(px,-.91,.314),.112,tint,n=9)
                g.stick((px,-1.184,.314),(px,-1.18,.314),.034,'pinewood',n=7)
    mosaic(g,0,-.37,.084,.37,'glaze')
    for x,y,r in ((.48,-.78,.105),(.56,-.55,.083),(-.46,-.85,.092)):
        vase(g,x,y,.075,r,r*1.95,'glaze' if x>.5 else 'tile')
    palm=Joinery()
    coconut_palm(palm)
    palm.verts=[v*.66 for v in palm.verts]
    foliage={'fir':'leaf','palm':'leaf','fern':'leaf','jade':'jade','heart':'leaf_lit','lime':'leaf_lit','rachis':'leaf','petiole':'leaf_lit'}
    palm.materials=[foliage.get(tag,'oak' if tag in ('trunk','scar','coir','bract','cut') else 'saffron') for tag in palm.materials]
    place(g,palm,-.81,-.48,.075,2.18)


def mead_hall(g):
    from gen_new_civs import dragon
    from gen_wave5_highlands import fire, northern_roof, shield
    clipped(g,0,.06,.075,2.12,2.27,.10,'slate')
    g.box(0,.06,.175,1.51,2.12,.80,'pinewood')
    for end in (-1,1):
        y=.06+end*1.06
        g.front([(-.759,.95),(.759,.95),(0,1.90)],y-.028,.056,'tar')
        for j in range(-5,6):
            g.box(j*.132,y+end*.033,.96,.117,.042,.90-abs(j)*.153,'oak' if j%3 else 'wood')
        for s in (-1,1):
            g.stick((s*.74,y+end*.06,.96),(-s*.09,y+end*.06,2.04),.083,'carving',.047)
        dragon(g,0,.06+end*1.116,1.99,1.14,end)
    northern_roof(g,.06,.87,1.99,2.23,1.06,6,13)
    # The gallery follows the hull's swollen midship section, like the shield rail of a longship.
    for s in (-1,1):
        rail=[(s*(.92+.15*(1-t*t)),.06+t*.99,.50+.085*t*t) for t in (-1,-.5,0,.5,1)]
        tube(g,rail,.056,'oak',7)
        for x,y,z in rail:
            g.stick((x,y,.175),(x,y,.85),.069,'pinewood',.051,n=6)
            g.stick((x,y,.62),(s*.79,y,.92),.055,'carving')
        for j in range(7):
            t=(j-3)/3
            shield(g,s*(.947+.15*(1-t*t)),.06+.88*t,.56+.084*t*t,.112,s,
                   ('team','sea','oxblood')[j%3])
    doorway(g,0,-1.037,.175,.54,.68)
    stair(g,0,-1.415,.075,.61,3,.086,.035)
    banner(g,0,-1.043,1.53,.28,.42)
    for s in (-1,1):
        x=s*.655
        spun(g,x,-1.20,[(.075,.10),(.17,.11),(.22,.078),(.52,.089),(.57,.105),(.65,.10),
                         (.69,.071),(.79,.083),(.84,.057)],8,['slate','oak','pinewood','brass','carving','oak','wood','carving'])
        for side in (-1,1):
            g.front([(x+side*.013,.79),(x+side*.079,.806),(x+side*.083,.911)],-1.234,.058,'oak')
        g.front([(x-.065,.755),(x,.778),(x+.065,.755),(x,.684)],-1.287,.072,'carving')
    fire(g,-.98,-1.11,.075,.177,True)
    for x,z in ((.90,.139),(1.02,.139),(.96,.249)):
        g.stick((x,-1.29,z),(x,-1.02,z),.132,'oak',n=8)


def aqueduct_cistern(g):
    from gen_wave5_southern import tessera_ring
    # Three tall arches bear five smaller ones; both rows carry an actual open tank.
    for y in (-.22,.51):
        archrow(g,0,y,.075,3,.51,.325,.155)
        clipped(g,0,y,.685,1.73,.23,.07,'porphyry')
        archrow(g,0,y,.754,5,.314,.17,.115)
        for side in (-1,1):
            x=side*.766
            spun(g,x,y,[(.082,.093),(.15,.097),(.18,.070),(.359,.057),(.405,.083),(.428,.10)],
                 8,['lightstone','brass','porphyry','brass','lightstone'])
    clipped(g,0,.145,1.135,1.82,1.06,.092,'lightstone')
    clipped(g,0,.145,1.225,1.76,1.00,.052,'porphyry')
    clipped(g,0,.145,1.27,1.65,.91,.023,'water')
    # Broken arcs at the overflow interrupt the mirror without whitening the whole pool.
    for r in (.105,.178,.276):
        for start in (.23,1.80):
            pts=[(-.255+(r+dr)*cos(a),-.27+(r+dr)*sin(a)*.69,1.294)
                 for t,dr in ((0,0),(.49,.006),(1,0),(.49,-.006)) for a in (start+.82*t,)]
            face(g,pts,'foam',(0,0,1))
    for side in (-1,1):
        g.box(0,.145+side*.472,1.265,1.79,.074,.087,'limestone')
        g.box(side*.856,.145,1.265,.072,.90,.087,'limestone')
        g.box(0,.145+side*.489,1.310,1.79,.052,.016,'brass')
        for j in range(7):
            x=(j-3)*.242
            yy=.145+side*.502
            g.front([(x-.046,1.252),(x,1.272),(x+.046,1.252),(x,1.231)],yy-.004,.009,'brass')
    # A carved mask spills water into the octagonal public drawing basin below.
    x, y = -.255,-.66
    spun(g,x,y,[(.075,.235),(.115,.256),(.207,.272),(.235,.289)],12,['basalt','porphyry','limestone'])
    turn(g,x,y,[(.236,.250),(.242,.245)],'water',16)
    front_disc(g,x,-.388,1.202,.102,'lightstone')
    for s in (-1,1):
        front_disc(g,x+s*.047,-.401,1.215,.019,'gold',8)
    g.stick((x,-.374,1.181),(x,-.492,1.154),.086,'bronze',.069,n=8)
    tube(g,[(x,-.497,1.154),(x,-.563,1.121),(x,-.612,1.041),
            (x,-.652,.894),(x,-.687,.646),(x,-.709,.243)],.019,'water',7)
    tessera_ring(g,x,-.71,.244,.058,.068,18,('foam','water','water'))
    banner(g,.54,-.347,1.195,.267,.342)
    banner(g,-.59,.594,1.195,.248,.322)


def sun_pyramid(g):
    from gen_new_civs import batter_blocks, square_rings
    from gen_wave5_highlands import fire, fret, sun_disk
    y=.27
    for i,(w,d) in enumerate(((2.72,2.26),(2.10,1.64),(1.49,1.00))):
        z=.075+.36*i
        square_rings(g,0,y,z,w,d,.304,.093,'sand')
        batter_blocks(g,0,y,z,w,d,.304,.093,i)
        clipped(g,0,y,z+.281,w-.074,d-.074,.067,'jade',.048)
        clipped(g,0,y,z+.337,w-.045,d-.045,.023,'limestone',.048)
        for side in (-1,1):
            fret(g,side*(w-.074)/2,y,z+.261,d-.27,1 if side>0 else 3)
    stair(g,0,-1.39,.075,.78,15,.082,.072)
    # Feathered serpents descend the balustrade, ending in open, fanged jaws at the foot.
    for s in (-1,1):
        x=s*.47
        g.stick((x,-1.315,.20),(x,-.165,1.22),.143,'limestone')
        for j in range(10):
            t=j/10
            py=-1.26+1.11*t
            h=.25+1.00*t
            g.stick((x,py,h),(x+s*.093,py+.084,h+.102),.069,
                    'feather_lit' if j%2 else 'jade',.013,n=4)
        clipped(g,x,-1.257,.078,.219,.274,.109,'jade',.047)
        clipped(g,x,-1.246,.235,.237,.303,.106,'jade',.047)
        for offset in (-.067,.067):
            g.pillar(x+offset,-1.350,.166,.006,.024,.088,'ivory',5)
            g.pillar(x+offset,-1.208,.338,.027,.017,.021,'gold',7)
    top=1.155
    g.box(0,.49,top,1.06,.43,.46,'cinnabar')
    g.box(0,.268,top,.45,.017,.409,'basalt')
    for s in (-1,1):
        spun(g,s*.45,.045,[(top,.107),(1.225,.104),(1.251,.078),(1.52,.074),(1.566,.112),(1.62,.109)],
             8,['limestone','basalt','jade','gold','jade'])
        fire(g,s*.575,-.133,top,.106)
    clipped(g,0,.32,1.607,1.29,.83,.117,'limestone')
    square_rings(g,0,.35,1.719,1.18,.68,.166,.116,'cinnabar')
    clipped(g,0,.35,1.877,.98,.468,.056,'jade')
    sun_disk(g,0,.013,1.965,.25)
    for s in (-1,1):
        banner(g,s*.41,-.111,1.697,.20,.34)


def steam_foundry(g):
    from gen_guilds import circular_section, voussoirs, wheel
    x,y=-.48,.38
    spun(g,x,y,[(.075,.65),(.23,.69),(.41,.60),(.84,.57),(1.12,.64),(1.53,.52),
                (1.77,.36),(1.89,.35),(1.95,.40)],12,
         ['basalt','boiler','brick','brick','boiler','brick','brick','iron'],pi/12)
    for z,r in ((.41,.608),(.83,.585),(1.13,.652),(1.52,.534),(1.81,.374)):
        spun(g,x,y,[(z-.023,r),(z+.032,r)],12,['iron'],pi/12)
        for i in range(12):
            a=tau*i/12
            p=(x+r*.96*cos(a),y+r*.96*sin(a),z+.005)
            g.stick(p,(p[0]+.018*cos(a),p[1]+.018*sin(a),p[2]),.036,'brass',n=5)
    clipped(g,x,-.095,.075,.90,.65,.63,'brick')
    g.front([(x-.226,.16),(x+.226,.16),(x+.226,.40),(x+.14,.51),
             (x,.55),(x-.14,.51),(x-.226,.40)],-.425,.019,'flame')
    voussoirs(g,x,-.452,.33,.22,.067,.073)
    for j in range(-2,3): g.box(x+.077*j,-.437,.155,.021,.018,.32-.025*abs(j),'iron')
    # Linked drive wheels have actual open spokes and alternating, meshed teeth.
    for cx,z,r,count,phase in ((.49,.59,.421,18,.01),(1.065,.828,.20,9,pi/9)):
        clipped(g,cx,-.02,.075,.22,.30,z-.07,'boiler')
        circular_section(g,(cx,-.284,z),r,.76*r,.082,2*count,'bronze')
        for i in range(count):
            a=phase+tau*i/count
            tooth=[(cx+t*r*cos(a+b/count),z+t*r*sin(a+b/count))
                   for t,b in ((.965,-1.83),(1.09,-1.03),(1.09,1.03),(.965,1.83))]
            g.front(tooth,-.332,.092,'brass')
            if i%3==0: g.stick((cx,-.283,z),(cx+r*.80*cos(a),-.283,z+r*.80*sin(a)),r*.15,'bronze')
        g.stick((cx,-.368,z),(cx,-.010,z),r*.40,'iron',n=10)
        g.stick((cx,-.387,z),(cx,-.356,z),r*.27,'brass',n=8)
    g.box(.83,.64,.075,.72,.71,.41,'brick')
    spun(g,.83,.64,[(.47,.34),(.66,.32),(.73,.248),(1.56,.219),(2.35,.182),
                     (2.41,.218),(2.50,.218),(2.52,.17)],14,['boiler','iron','boiler','iron','bronze','boiler','cinder'])
    turn(g,.83,.64,[(2.512,.15),(2.522,.15)],'cinder',14)
    for z,r in ((.86,.254),(1.46,.239),(2.14,.210)):
        g.pillar(.83,.64,z,r,r,.038,'bronze',14)
    tube(g,[(x,y,1.98),(x,y,2.15),(-.34,y,2.24),(.081,y,2.24),(.20,y,2.11),
            (.20,y,1.24),(.30,.49,1.13),(.82,.64,1.12)],.088,'bronze',9)
    banner(g,x,-.215,1.40,.38,.41)
    # Tapping wagon under the furnace mouth, on sleepers running out through the yard.
    for i in range(7): g.box(x,-1.32+.153*i,.078,.59,.065,.045,'wood')
    for s in (-1,1):
        g.box(x+s*.193,-.858,.121,.028,1.052,.033,'iron')
        for yy in (-1.10,-.79): wheel(g,x+s*.194,yy,.218,.071,'side',8)
    g.rings([[(x+sx*w,-.945+sy*d,z) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
             for w,d,z in ((.16,.18,.245),(.212,.219,.43),(.173,.180,.446),(.134,.141,.31))],'boiler')
    for i in range(8):
        a=i*2.40
        turn(g,x+.115*cos(a),-.945+.127*sin(a),[(.325,.079),(.387,.087),(.442+.018*cos(i),.039)],'cinder',5,a)


if __name__ == '__main__':
    build(*generator_args())
