"""Western royal precincts. A timber market town grows into a coronation palace."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from building_craft import Joinery, barrel, doorway, palette
from common_utils import add_socket, export_glb, make_pbr_material, reset_scene
from gen_age_landmarks import wonder
from gen_guilds import GuildGeometry, panel
from gen_royal import arcade, gate_arch, square_flag, stone_hall, wooden_belfry
from generator_cli import generator_args, selected_assets
from hero_royal import PROFILE, lamp
from landmark6_carving import arch_rib, finial, hoop, turn
from pbr_craft import finish_pbr
from royal_masonry import battlement, clipped, crest_banner, lancet, place, roof_panels, turret


COLORS = {
    'ashlar':'b6a791', 'creamstone':'e5d2ae', 'mortar':'887f77', 'mossstone':'949277',
    'dusk':'433d38', 'slateblue':'485d75', 'lead':'586978', 'shale':'778a9a',
    'bronze':'a6753e', 'silt':'918571', 'verge':'85805e', 'lichen':'879264',
    'water':'458a91', 'foam':'a3c6bf', 'glass':'ffd489', 'cinnabar':'a7463f',
    'ash_blue':'46647d', 'gold':'dfae55', 'honey_gold':'c58c42', 'pale_gold':'edc674',
    'limestone':'e3d1b1', 'roof_blue':'495e72', 'paint_tile':'526579',
    'paint_glazed':'e8ae66', 'paint_lancet':'f8cb85', 'paint_portal':'695449',
    'paint_diaper':'435c69', 'paint_rose':'f7bd64', 'ruby':'e07f50', 'sapphire':'85abcd',
}
SURFACE = PROFILE | {
    'silt':'earth', 'verge':'earth', 'lichen':'leaf', 'water':'armour', 'foam':'marble',
    'limestone':'marble', 'glass':'amber', 'cinnabar':'plaster', 'ash_blue':'plaster',
    'gold':'gold','pale_gold':'gold','honey_gold':'gold','brass':'gold',
    'roof_blue':'shingle','paint_tile':'shingle','paint_glazed':'amber',
    'paint_lancet':'amber','paint_portal':'wood','paint_diaper':'cloth','paint_rose':'amber',
    'ruby':'ruby','sapphire':'sapphire',
}


def precinct(g, cobble_rows):
    # The lowest ring fans onto the ground. Missing corners, uneven shoulders
    # and detached stones interrupt the outline even when seen straight down.
    edge = [(-1.55,-1.76),(-1.05,-1.89),(-.54,-1.86),(-.09,-1.94),(.62,-1.90),
            (1.19,-1.77),(1.52,-1.73),(1.78,-1.43),(1.86,-.81),(1.80,-.32),
            (1.89,.23),(1.84,.96),(1.75,1.44),(1.42,1.72),(.84,1.79),(.16,1.85),
            (-.47,1.78),(-.98,1.83),(-1.59,1.65),(-1.78,1.31),(-1.82,.65),
            (-1.89,.14),(-1.82,-.52),(-1.88,-.99),(-1.78,-1.45)]
    rings = [[(x*s,y*s,h + (j%3)*jitter) for j,(x,y) in enumerate(edge)]
             for s,h,jitter in [(1.025,0,0),(1.005,.024,.005),(.967,.058,.002),(.94,.083,0)]]
    g.rings(rings,['silt'] + ['silt']*len(edge)+['verge']*len(edge)
            +['mossstone']*len(edge)+['silt'])
    # Setts at the approach fade into dirt at the ends of each workman's row.
    for row in range(cobble_rows):
        for col in range(9):
            x=(col-4)*.342+.076*(row%2)
            y=-1.67+row*.22
            j=col*13+row*7
            if abs(x)>1.22 and j%3==0:
                continue
            yaw=.085*sin(j)
            tile=Joinery()
            clipped(tile,0,0,0,.32+.018*sin(2*j),.20,.025+.006*cos(j),
                    ('ashlar','mossstone','lightstone')[j%3],.044)
            place(g,tile,x,y,.080,yaw)
    for i,(x,y) in enumerate(edge):
        if abs(x)<.78 and y<0:
            continue
        for j in range(3):
            a=i*2.4+j*1.68
            r=.046+.036*(.5+.5*cos(i-j))
            px=x*.99+r*cos(a); py=y*.99+r*sin(a)
            g.pillar(px,py,.012,r,r*.65,.031+.012*j,
                     'ashlar' if (i+j)%3 else 'mossstone',5,a)
            if (i+j)%3==0:
                panel(g,[(px-r,py,.027),(px,py-.014,.031),(px+r*.27,py-.006,.107),
                         (px-r*.49,py+.014,.076)],(0,-1,.6),'lichen')


def stairs(g,x,front,width,count,tread,riser,z=.09,fan=.06):
    for i in range(count):
        w=width-i*fan
        clipped(g,x,front+tread*i,z,w,tread+.067,(i+1)*riser,'ashlar',.048)
        clipped(g,x,front+tread*i-.013,z+(i+1)*riser-.018,w+.022,tread+.081,
                .028,'creamstone',.046)


def bonded_drum(g,x,y,z,radius,height,rows,stones):
    """Separate exposed blocks with corner bevels over a battered mortar core."""
    for row in range(rows):
        lower=z+height*row/rows
        r=radius*(1-.032*row/rows)
        for j in range(stones):
            a=tau*(j+.5*(row%2))/stones
            b=a+tau/stones
            pigment=('ashlar','lightstone','ashlar','mossstone','ashlar')[(3*j+row)%5]
            def arc(rad,level,margin):
                return [(x+rad*cos(t),y+rad*sin(t),level) for t in (a+margin,b-margin)]
            p=arc(r,lower,.014)+arc(r+.003,lower+height/rows-.024,.013)
            bevel=arc(r-.014,lower+height/rows-.009,.017)
            inward=arc(r-.041,lower,.016)
            g.solid(p+bevel+inward,[(0,1,3,2),(2,3,5,4),(0,2,4,6),(1,7,5,3)],
                    [pigment,'creamstone',pigment,pigment])


def fountain(g,x,y):
    turn(g,x,y,[(.09,.35),(.12,.382),(.158,.368),(.19,.310),(.279,.32),
                (.287,.34),(.312,.341),(.318,.304),(.241,.278)],'creamstone',20)
    g.pillar(x,y,.234,.294,.291,.016,'water',24)
    turn(g,x,y,[(.244,.103),(.28,.117),(.319,.078),(.412,.048),(.445,.104),
                (.459,.166),(.485,.184),(.503,.162),(.479,.09)],'bronze',16)
    for i in range(6):
        a=tau*i/6+.17
        stream=[(x+rad*cos(a),y+rad*sin(a),h)
                for rad,h in ((.108,.49),(.155,.52),(.199,.49),(.232,.414),(.261,.253))]
        for p,q in zip(stream,stream[1:]):
            g.stick(p,q,.013,'foam',n=5)
    turn(g,x,y,[(.476,.048),(.538,.057),(.601,.023),(.626,.005)],'brass',8)


def casements(g,x,y,z,count,bay,w,h,yaw=0):
    row=Joinery()
    for i in range(count):
        xx=(i-(count-1)/2)*bay
        lancet(row,xx,0,z,w,h)
        row.box(xx,-.026,z+h*.43,w*.64,.018,.021,'bronze')
    place(g,row,x,y,0,yaw)


def feudal(g):
    precinct(g,6)
    stone_hall(g,0,.56,.101,2.79,1.49,1.37,'slate',.85,True)
    fy=-.202
    for side in (-1,1):
        casements(g,side*.96,fy-.020,.55,2,.35,.250,.59)
        casements(g,side*1.406,.60,.51,3,.42,.24,.60,side*pi/2)
        for y in (.10,.99):
            g.stick((side*1.424,y-.19,.38),(side*1.424,y+.19,1.30),.061,'wood')
        clipped(g,side*.967,fy-.06,.38,.84,.09,.068,'oak')
    doorway(g,0,fy-.024,.108,.48,.83)
    # The village bell projects forward over its own covered open porch.
    for x in (-.445,.445):
        for y in (-.79,-.12):
            clipped(g,x,y,.092,.174,.184,.245,'ashlar')
            g.box(x,y,.331,.131,.139,.933,'oak')
            g.stick((x,y,1.01),(x*.51,y,1.244),.077,'wood')
    roof_panels(g,0,-.444,1.243,1.17,1.043,.406,'slate')
    clipped(g,0,-.266,1.56,.73,.60,.49,'plaster')
    for x in (-.315,0,.315):
        g.box(x,-.573,1.584,.055,.073,.443,'wood')
    wooden_belfry(g,0,-.264,2.038,.963,.701,'slate')
    square_flag(g,0,-.264,3.04,.313,.481)
    crest_banner(g,-.442,-.859,1.234,.219,.456)
    lamp(g,.446,-.903,1.072)
    stairs(g,0,-1.007,.787,3,.086,.035)
    fountain(g,-.906,-1.123)
    barrel(g,1.192,-.47,.103,.142,.31)
    barrel(g,1.452,-.358,.102,.114,.26)
    return (0,-.26,2.44),(0,.56,1.80)


def castle(g):
    precinct(g,6)
    clipped(g,0,.60,.09,3.22,1.96,.19,'mortar')
    clipped(g,0,.60,.266,3.17,1.92,.104,'creamstone')
    stone_hall(g,0,.64,.356,2.73,1.51,1.62,'slate',.92)
    casements(g,0,-.137,1.106,4,.588,.339,.672)
    casements(g,0,1.413,1.095,4,.588,.339,.648,pi)
    for side in (-1,1):
        x=side*1.265; y=-.559
        turret(g,x,y,.09,.424,1.837,'crenel')
        bonded_drum(g,x,y,.384,.432,1.115,6,12)
        # Paired corbels project past the shaft to support the fighting gallery.
        for j in range(10):
            yaw=tau*j/10
            bracket=Joinery()
            for dx in (-.030,.030):
                bracket.front([(dx-.022,1.495),(dx+.022,1.495),(dx+.032,1.71),
                               (dx-.032,1.71)],-.451,.085,'ashlar')
                clipped(bracket,dx,-.447,1.655,.075,.099,.052,'creamstone',.012)
            place(g,bracket,x,y,0,yaw)
        crest_banner(g,x,y-.441,1.664,.258,.667)
        casements(g,side*1.378,.637,1.116,2,.554,.279,.636,side*pi/2)
        clipped(g,side*.79,-.45,.109,.293,.524,1.125,'mortar')
        battlement(g,side*.752,-.50,1.220,.523,.30,2)
    top=gate_arch(g,0,-.847,.206,1.373,.677,.57,True)
    battlement(g,0,-.56,top,1.49,.266,5)
    arch_rib(g,0,-.86,.209,.865,1.129,thick=.056,depth=.039,mat='lightstone')
    stairs(g,0,-1.382,1.32,5,.113,.037)
    for side in (-1,1):
        lamp(g,side*.654,-.943,1.127)
        # Paired chimney pots crown a dressed, shouldered stack on the rear roof.
        cx=side*.965
        clipped(g,cx,1.079,2.06,.265,.241,.477,'ashlar')
        clipped(g,cx,1.079,2.524,.301,.277,.076,'creamstone')
        for dx in (-.074,.074):
            turn(g,cx+dx,1.079,[(2.588,.074),(2.627,.077),(2.639,.064),
                 (2.803,.062),(2.82,.080),(2.844,.077),(2.844,.044),
                 (2.795,.040)],'bronze',8)
    square_flag(g,.51,.634,2.802,.533,.561)
    return (1.265,-.56,1.94),(0,.64,2.13)


def onion(g,x,y,z,r,h):
    rings=[(0,.91),(.037,.993),(.071,1),(.126,.99),(.25,.958),(.38,.891),
           (.51,.798),(.63,.68),(.735,.536),(.83,.359),(.875,.20),(.886,.118)]
    for i,((k0,r0),(k1,r1)) in enumerate(zip(rings,rings[1:])):
        turn(g,x,y,[(z+h*k0,r*r0),(z+h*k1,r*r1)],
             ('gold','honey_gold','gold','pale_gold','gold','gold'),32,0,False)
    for j in range(12):
        a=tau*j/12
        rib=[(x+(r*rr+.007)*cos(a),y+(r*rr+.007)*sin(a),z+h*k) for k,rr in rings[2:]]
        for p,q in zip(rib,rib[1:]):
            g.stick(p,q,.018,'brass',n=4)
    turn(g,x,y,[(z+h*.87,r*.11),(z+h*.917,r*.148),(z+h*.96,r*.072),
                (z+h,r*.028)],'brass',12)


def palace_column(g,x,y,z,h):
    r=.106
    clipped(g,x,y,z,.268,.260,.091,'creamstone')
    turn(g,x,y,[(z+.074,r*1.16),(z+.106,r*1.22),(z+.136,r*.97),(z+.185,r),
                (z+h*.77,r*.87),(z+h*.845,r*.92),(z+h*.881,r*1.11),
                (z+h*.917,r*1.27),(z+h*.945,r*1.16)],'limestone',12)
    clipped(g,x,y,z+h*.929,.285,.279,h*.076,'creamstone',.028)
    for j in range(8):
        a=tau*j/8
        g.stick((x+r*.968*cos(a),y+r*.968*sin(a),z+.172),
                (x+r*.862*cos(a),y+r*.862*sin(a),z+h*.806),.016,'creamstone',n=4)


def imperial(g):
    precinct(g,5)
    clipped(g,0,.20,.088,3.43,2.54,.25,'ashlar',.11)
    clipped(g,0,.20,.328,3.40,2.49,.078,'creamstone',.105)
    stone_hall(g,0,.423,.400,2.761,1.598,1.347,'slate',.647)
    for side in (-1,1):
        for cy in (-.583,1.09):
            x=side*1.354
            turret(g,x,cy,.403,.235,1.23,'drum')
            turn(g,x,cy,[(1.799,.247),(1.839,.273),(1.934,.19),(2.13,.119),
                        (2.36,.046),(2.449,.021)],'slateblue',8)
            finial(g,x,cy,2.41,.211,.056)
        casements(g,side*1.393,.359,.823,3,.38,.211,.606,side*pi/2)
    doorway(g,0,-.396,.415,.621,.80)
    casements(g,0,1.237,.881,5,.462,.280,.659,pi)
    for x in (-1.044,-.522,0,.522,1.044):
        # Keep a clear central procession aisle between the columns.
        if x:
            palace_column(g,x,-.914,.401,.953)
    arcade(g,0,-.611,.409,3,.727)
    clipped(g,0,-.765,1.345,2.42,.601,.126,'limestone')
    roof_panels(g,0,-.737,1.466,2.50,.758,.396,'slate')
    stairs(g,0,-1.617,2.533,7,.11,.044,fan=.081)
    for side in (-1,1):
        lamp(g,side*.533,-1.022,1.249)
        crest_banner(g,side*1.35,-.838,1.624,.266,.692)
    x,y=0,.413
    turn(g,x,y,[(1.891,.69),(2.038,.759),(2.108,.748),(2.477,.736),
                (2.52,.777),(2.557,.754)],'limestone',20)
    for j in range(12):
        a=tau*j/12
        casements(g,x+.741*cos(a),y+.741*sin(a),2.133,1,0,.201,.307,a+pi/2)
    onion(g,x,y,2.545,.798,1.053)
    square_flag(g,x,y,3.555,.546,.725)
    return (0,.41,2.35),(0,.41,3.05)


def rose_glass(g):
    # Petals are individual leaded lights around a honey-coloured boss. Insets
    # are set forward of the old rose backing, behind the projecting stone order.
    y=-1.679; z=1.648
    def point(a,r,d=0):
        return (r*cos(a),y+d,z+r*sin(a))
    for j in range(12):
        a=tau*j/12
        outline=[point(a,.080),point(a-.153,.178),point(a-.174,.292),
                 point(a,.359),point(a+.174,.292),point(a+.153,.178)]
        panel(g,outline,(0,-1,0),'ruby' if j%3==0 else 'glass')
        for p,q in zip(outline,outline[1:]+outline[:1]):
            g.stick(p,q,.013,'bronze',n=4)
        outer=[point(a,.37),point(a+.205,.306),point(a+.372,.382),point(a+.26,.433)]
        panel(g,outer,(0,-1,0),'sapphire' if j%2 else 'glass')
    for r,w,k in ((.075,.017,'brass'),(.425,.012,'bronze'),(.478,.029,'creamstone')):
        hoop(g,(0,y-.008,z),(1,0,0),(0,0,1),r,w,k,36)


def cathedral(g):
    wonder(g)
    # Remove the legacy, full-width plot and paving slab before fitting the new
    # terrain. The cathedral's individual stone thresholds remain in place.
    for i,tag in enumerate(g.materials):
        if tag in ('soil','path','grass','paving'):
            g.materials[i]=None
    g.blocks=[block for block in g.blocks if g.materials[block[0]] is not None]
    precinct(g,2)
    clipped(g,0,.021,.081,3.47,3.52,.059,'mossstone',.142)
    stairs(g,0,-1.902,1.52,5,.083,.033,fan=.085)
    rose_glass(g)
    for side in (-1,1):
        x=side*1.016; y=-1.12
        turn(g,x,y,[(2.986,.194),(3.025,.255),(3.087,.248),(3.208,.201),
                    (3.467,.141),(3.727,.078),(3.938,.027)],'slateblue',8)
        for j in range(8):
            a=tau*j/8+pi/8
            g.stick((x+.248*cos(a),y+.248*sin(a),3.08),
                    (x+.027*cos(a),y+.027*sin(a),3.94),.024,'brass',n=4)
        finial(g,x,y,3.911,.252,.056)
        for by in (-.70,.09,.87):
            out=side*1.54
            for j in range(3):
                clipped(g,out,by,.413+j*.228,.209,.217,.052,'lightstone',.027)
        for b in (-.42,.38,1.10):
            casements(g,side*1.196,b,.264,2,.153,.136,.553,side*pi/2)
        for level in (.29,.95,1.59):
            # Leaded lights and a shared relief stringcourse culminate in the
            # open bell stage of each of the western towers.
            for dx in (-.135,.135):
                cx=x+dx; fy=y-.344
                g.stick((cx,fy,level),(cx,fy,level+.379),.012,'bronze',n=4)
                g.stick((cx-.079,fy,level+.191),(cx+.079,fy,level+.191),.012,'bronze',n=4)
                arch_rib(g,cx,fy+.016,level,.172,.45,thick=.023,depth=.022)
        lamp(g,side*.609,-1.732,.881)
        crest_banner(g,x,-1.509,1.395,.224,.465)
    # Radiating lancets wrap the polygonal chevet, visible above the rear terrace.
    for j in range(5):
        a=(j+2)*pi/8
        cx=.670*cos(a); cy=1.16+.670*sin(a)
        casements(g,cx,cy,.466,1,0,.189,.725,a+pi/2)
        ax=cx+.071*cos(a+.8); ay=cy+.071*sin(a+.8)
        turn(g,ax,ay,[(.13,.080),(.239,.101),(.267,.072),(1.156,.063),
                     (1.22,.089),(1.251,.072),(1.55,.013)],'lightstone',8)
    # The crossing rises above the two west spires. Its perforate lantern leaves
    # a band of sky between the gold dome and the needle.
    turn(g,0,.45,[(3.398,.141),(3.52,.180),(3.586,.173)],'brass',12)
    for j in range(8):
        a=tau*j/8
        g.stick(
            (.143*cos(a),.45+.143*sin(a),3.564),(.127*cos(a),.45+.127*sin(a),3.86),
            .044,'limestone',n=6)
    turn(g,0,.45,[(3.839,.177),(3.884,.193),(3.946,.153),(4.116,.105),
                  (4.36,.036),(4.55,.008)],'gold',12)
    g.stick((0,.45,4.49),(0,.45,4.735),.031,'brass',n=6)
    g.stick((-.073,.45,4.666),(.073,.45,4.666),.027,'brass',n=6)


RECIPES = [
    ('town_center_west_europe_feudal',feudal,8500,11000),
    ('town_center_west_europe_castle',castle,9500,12000),
    ('town_center_west_europe_imperial',imperial,10500,13500),
    ('wonder_west_europe_imperial',cathedral,11000,14200),
]


def geometry(recipe):
    g=GuildGeometry()
    g.inlays={}
    sockets=recipe(g)
    if sockets:
        add_socket('SOCKET_MUZZLE',sockets[0])
        add_socket('SOCKET_FIRE_01',sockets[1])
        add_socket('SOCKET_RALLY',(0,-1.87,.11))
    g.cull_interior()
    kept=[(f,k) for f,k in zip(g.faces,g.materials) if k is not None]
    g.faces,g.materials=map(list,zip(*kept))
    return g


def main(directory,only=None):
    directory.mkdir(exist_ok=True,parents=True)
    for name,recipe,low,high in selected_assets(RECIPES,only):
        reset_scene()
        g=geometry(recipe)
        obj=g.object(name,palette(COLORS),ao=True)
        stained={}
        if recipe is cathedral:
            for key,rgba in [('ruby',(1,.235,.055,1)),('sapphire',(.27,.53,.81,1))]:
                stained[key]=make_pbr_material('MAT_ROSE_'+key.upper(),rgba,roughness=.40,
                                               emission_color=rgba,emission_strength=.91)
        finish_pbr(obj,[SURFACE[k] for k in g.materials],emissive_materials=stained)
        obj.data.calc_loop_triangles()
        n=len(obj.data.loop_triangles)
        if not low<=n<=high:
            raise ValueError(f'{name}: {n} triangles outside [{low}, {high}]')
        print(f'{name}: {n} triangles',flush=True)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    main(*generator_args())
