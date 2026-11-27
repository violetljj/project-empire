"""M9C western military precincts, modular fortifications and royal landmarks."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Matrix, Vector
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets


from math import cos, pi, sin
from building_craft import Joinery, barrel, doorway, fence, pennant, shield
from common_utils import add_socket
from gen_buildings import weapon_rack
from gen_royal import bell
from gen_wave3_houses import casement, reed_roof, slate_roof
from gen_wave3_yards import effigy, quiver, straw_roundel
from gen_wave6_barracks_palisade import earthwork, fieldstone
from hero_royal import PROFILE, lamp
from pbr_craft import finish_pbr
from royal_masonry import clipped, crest_banner, masonry_face, opening, place, remove_buried_faces, royal_palette


def yard_ground(g, fenced=True):
    earthwork(g,2.86,2.86,.083,('soil','mossstone','soil','lichen'),'path')
    for i in range(16):
        x,y=1.28*cos(i*pi/8),1.27*sin(i*pi/8)
        fieldstone(g,x,y,.038,.067,.050,.052,i,('ashlar','mossstone','soil')[i%3])
    if fenced:
        for s in (-1,1):
            fence(g,(s*1.27,-1.16),(s*1.27,.07),4,.31)
            fence(g,(s*1.27,-1.16),(s*.42,-1.16),3,.31)
            crest_banner(g,s*.84,-1.197,.369,.269,.194)


def yard_finish(g,name):
    remove_buried_faces(g)
    paints=royal_palette()
    paints['cord']=paints['linen']
    obj=g.object(name,paints,ao=True)
    finish_pbr(obj,[PROFILE[tag] for tag in g.materials])
    add_socket('SOCKET_RALLY',(0,-1.22,.09))


def yard_roof(g,x,y,z,width,depth,rise,thatch=False):
    # Long ridge runs across the drill court. Warm copings alternate with darker clay lips.
    roof=Joinery()
    if thatch:
        reed_roof(roof,0,0,0)
        roof.verts=[Vector((a*depth/1.354,b*width/1.374,c*rise/.478)) for a,b,c in roof.verts]
    else:
        slate_roof(roof,0,0,0,depth,width,rise)
        clay={'slateblue':'tile','lead':'red','shale':'ember'}
        roof.materials=[clay.get(k,k) for k in roof.materials]
    place(g,roof,x,y,z,pi/2)


def drill_hall(g,dark):
    w,d,y=2.36,1.10,.57
    base,split,eave=(.09,.26,.81) if dark else (.09,.73,1.24)
    g.box(0,y,base,w,d,split-base,'mortar')
    g.box(0,y,split,w,d,eave-split,'oak' if dark else 'plaster')
    for i in range(4):
        yaw=i*pi/2
        span,depth=(w,d) if i%2==0 else (d,w)
        p=Joinery()
        masonry_face(p,span,split-base,2 if dark else 4)
        for k in range(7 if i%2==0 else 4):
            pitch=span/(6 if i%2==0 else 3)
            x=k*pitch-span/2
            p.box(x,-.020,split-base,.057,.063,eave-split,'wood')
            if k*pitch<span-.001 and (not dark or i%2):
                a,b=(x,x+pitch) if k%2==0 else (x+pitch,x)
                p.stick((a,-.025,split-base+.035),(b,-.025,eave-base-.035),.042,'wood')
        for z in (split,eave-.03):
            p.box(0,-.020,z-base,span+.044,.077,.055,'wood')
        if i%2:
            p.front([(-span/2,eave-base),(span/2,eave-base),(0,eave-base+.60)],-.015,.039,'oak' if dark else 'plaster')
            for a in (-1,1):
                p.stick((a*span*.47,-.040,eave-base),(0,-.040,eave-base+.61),.064,'wood')
            p.box(0,-.041,eave-base,.052,.050,.59,'wood')
        else:
            for x in ((-.80,.05,.79) if dark else (-.84,-.32,.32,.84)):
                casement(p,x,-.042,split-base+.075,.175,.22)
        place(g,p,sin(yaw)*depth*.5,y-cos(yaw)*depth*.5,base,yaw)
    yard_roof(g,0,y,eave,2.63,1.36,.64,dark)


def dark_barracks():
    g=Joinery()
    yard_ground(g); drill_hall(g,True)
    x=-.73
    doorway(g,x,.011,.114,.45,.70)
    for s in (-1,1):
        g.stick((x+s*.34,-.46,.091),(x+s*.34,-.46,.82),.087,'oak',n=8)
        g.pillar(x+s*.34,-.46,.232,.053,.054,.101,'team',8)
        g.stick((x+s*.34,-.46,.77),(x,-.46,1.17),.066,'wood')
    porch=Joinery()
    reed_roof(porch,0,0,0)
    porch.verts=[Vector((a*.64,b*.60,c*.79)) for a,b,c in porch.verts]
    place(g,porch,x,-.23,.80)
    crest_banner(g,x,-.624,1.11,.237,.316)
    for j in range(3):
        clipped(g,x,-.68+.106*j,.08,.60-.024*j,.135,.032*(j+1),'ashlar',.024)
    effigy(g,.77,-.66); weapon_rack(g,.27,-.20); shield(g,-.11,-.349,.11,.25,.35)
    barrel(g,-1.03,.012,.09,.098,.25)
    yard_finish(g,'barracks_west_europe_dark')


def feudal_barracks():
    g=Joinery()
    yard_ground(g); drill_hall(g,False)
    for s in (-1,1):
        for z in (1.73,1.87,2.00):
            clipped(g,s*1.04,.56,z,.159,.179,.142,'mortar' if z==1.87 else 'ashlar',.014)
        clipped(g,s*1.04,.56,2.12,.197,.208,.057,'creamstone',.018)
        shield(g,s*.51,-.035,.37,.242,.33)
        casement(g,s*.907,-.026,.226,.172,.27)
        lamp(g,s*.37,-.335,.68)
    doorway(g,0,.012,.128,.43,.78)
    opening(g,0,-.359,.109,.231,.48,.24,.067,.339)
    g.front([(-.345,.86),(.345,.86),(0,1.13)],-.372,.335,'creamstone')
    porch=Joinery()
    slate_roof(porch,0,-.156,.867,.734,.512,.304)
    porch.materials=[{'slateblue':'tile','shale':'ember','lead':'red'}.get(k,k) for k in porch.materials]
    place(g,porch,0,0)
    for i in range(3):
        clipped(g,0,-.613+.089*i,.079,.689-.04*i,.125,.036*(i+1),'creamstone',.021)
    crest_banner(g,0,-.387,1.39,.263,.361)
    for sx in (-1,1):
        for sy in (-1,1):
            g.box(sx*.095,.56+sy*.089,1.85,.034,.034,.345,'oak')
    bell(g,0,.56,1.974,.081)
    g.pillar(0,.56,2.177,.183,.019,.204,'slateblue',4,pi/4)
    g.pillar(0,.56,2.38,.018,.003,.067,'brass',6)
    effigy(g,-.76,-.77); weapon_rack(g,.86,-.20); barrel(g,-.67,-.18,.09,.091,.243)
    yard_finish(g,'barracks_west_europe_feudal')


def archers_yard():
    g=Joinery()
    yard_ground(g,False)
    for i in range(5):
        x=(i-2)*.566
        for y in (-.37,.88):
            clipped(g,x,y,.07,.160,.151,.17,'mossstone',.018)
            g.box(x,y,.222,.090,.094,.945,'oak')
            g.box(x,y,.231,.099,.101,.075,'team')
            for s in (-1,1):
                if abs(x+s*.21)<1.18:
                    g.stick((x,y,.938),(x+s*.227,y,1.145),.062,'wood')
    for y in (-.37,.88):
        g.box(0,y,1.112,2.43,.117,.091,'wood')
    # Long rods alternately cross the uprights, describing wicker at the open rear of every bay.
    for i in range(4):
        start=-1.12+i*.565
        for j in range(6):
            g.stick((start+.098*j,.856,.116),(start+.098*j,.856,1.14),.025,'wood',n=5)
        for row in range(12):
            woven=[]
            for j in range(7):
                x=start+j*.095
                y=.856+.021*(-1)**(j+row)
                z=.151+row*.082+.009*sin(j*2+row)
                woven.append([(x,y-.014,z-.009),(x,y+.014,z-.009),(x,y,z+.017)])
            g.rings(woven,'sap' if row%4 else 'oak')
    yard_roof(g,0,.255,1.174,2.65,1.60,.53)
    for i,x in enumerate((-.37,.235,.842)):
        target=Joinery()
        straw_roundel(target,x,-.215,.74,.052*(i-1))
        target.materials=['team' if k=='linen' else 'wheat' if k=='straw' else k for k in target.materials]
        place(g,target,0,0)
    for s in (-1,1):
        crest_banner(g,s*1.13,-.43,1.074,.205,.39)
        pennant(g,s*1.10,.255,1.66,.245,.212)
    quiver(g,1.095,-.541)
    for xx in (-1.04,-.70):
        for yy in (-.50,-.26):
            g.box(xx,yy,.09,.047,.047,.248,'wood')
    clipped(g,-.868,-.38,.335,.507,.316,.049,'oak',.014)
    for i in range(3):
        x=-.83+i*.080
        pts=[(x+.105*sin(j*pi/5),.205,.192+j*.138) for j in range(6)]
        for a,b in zip(pts,pts[1:]):
            g.stick(a,b,.018,'oak',n=5)
        g.stick(pts[0],pts[-1],.007,'cord',n=4)
    yard_finish(g,'archery_range_west_europe_feudal')


def shop_roof(g,x,y,z,width,depth,rise,*,across=False,clay=True):
    roof=Joinery()
    slate_roof(roof,0,0,z,width,depth,rise)
    if clay:
        roof.materials=[{'lead':'tile','shale':'red','slateblue':'ember' if i%17==0 else 'tile'}.get(k,k) for i,k in enumerate(roof.materials)]
    place(g,roof,x,y,yaw=pi/2 if across else 0)


def shop_shed(g,x,y,z,w,d,rise,yaw=0,clay=True):
    from gen_wave3_camps import shed_roof
    roof=Joinery()
    shed_roof(roof,0,0,w,d,z,rise,3,9)
    tones=('tile','red','tile','wood') if clay else ('slateblue','shale','lead','wood')
    recolor=dict(zip(('shakes','shake_lit','shake_dark','split'),tones),adze='oak')
    roof.materials=[recolor.get(k,k) for k in roof.materials]
    place(g,roof,x,y,yaw=yaw)


def shop_shell(g,x,y,w,d,z,h):
    g.box(x,y,z,w,d,h,'mortar')
    for xx,yy,length,yaw in ((x,y-d/2,w,0),(x+w/2,y,d,pi/2),(x,y+d/2,w,pi),(x-w/2,y,d,-pi/2)):
        if length < .18:  # A single narrow stone reveal already has a solid face.
            continue
        panel=Joinery()
        masonry_face(panel,length,h,max(2,round(h/.16)))
        place(g,panel,xx,yy,z,yaw)


def shop_yard():
    from gen_wave4_civic import plaza
    g=Joinery()
    earthwork(g,2.83,2.83,.084,('mossstone','slate','soil'),'path')
    plaza(g,0,-.88,2.44,.85,8,4)
    return g


def shop_finish(g,name):
    from building_craft import palette
    paints=palette({'ashlar':'bfae94','creamstone':'dcceb7','mortar':'897e73','mossstone':'8e8c78','dusk':'282626',
                    'slateblue':'495160','shale':'68717e','lead':'525b68','bronze':'ab782e','cord':'bb9968',
                    'hide':'815230','welt':'5a392b','strawshade':'a97936','water':'667c70','foam':'a0b5a2','glass':'f6bd76'})
    remove_buried_faces(g)
    mat=PROFILE|{'hide':'leather','welt':'leather','water':'armour','foam':'stone'}
    obj=g.object(name,paints,ao=True)
    finish_pbr(obj,[mat[k] for k in g.materials])


def stables():
    from gen_wave3_stable import tack_saddle,hay,trough
    g=shop_yard()
    shop_shell(g,0,.64,2.39,.77,.085,.87)
    g.box(0,.64,.954,2.39,.77,.657,'plaster')
    for y in (.242,1.035):
        for i in range(7):
            x=-1.16+i*.388
            g.box(x,y,.925,.046,.065,.687,'wood')
            if i%2: casement(g,x-.155,y-.027 if y<.5 else y+.026,1.337,.217,.247,True)
            elif i<6: g.stick((x,y,1.285),(x+.295,y,1.603),.053,'oak')
        g.box(0,y,.945,2.40,.072,.051,'wood')
    for s in (-1,1):
        end=Joinery()
        end.front([(-.405,1.60),(.405,1.60),(0,2.035)],-.012,.035,'plaster')
        for u in (-.26,0,.26):
            end.box(u,-.028,1.59,.037,.046,.416-.91*abs(u),'oak')
        place(g,end,s*1.20,.64,yaw=s*pi/2)
    shop_roof(g,0,.633,1.612,1.17,2.60,.53,across=True)
    # The cross gable anchors the left side of the open stone arcade.
    shop_shell(g,-.945,-.096,.603,1.14,.086,1.02)
    g.front([(-1.25,1.09),(-.64,1.09),(-.64,1.55),(-.945,1.99),(-1.25,1.55)],-.671,.91,'plaster')
    shop_roof(g,-.945,-.13,1.53,.76,1.26,.52)
    for x in (-1.23,-.945,-.66): g.box(x,-.692,1.097,.035,.046,.799-.92*abs(x+.945),'oak')
    doorway(g,-.945,-.695,.089,.430,.72)
    opening(g,-.945,-.736,.092,.230,.447,.244,.054,.06)
    crest_banner(g,-.945,-.70,1.54,.216,.475)
    for x in (-.348,.278,.904):
        opening(g,x,-.603,.087,.267,.491,.240,.042,.115)
        for dx in (-.29,.29): g.box(x+dx,-.16,.087,.044,.73,.348,'wood')
        trough(g,x,-.248)
    shop_shed(g,.275,-.103,.917,1.97,1.16,.390)
    tack=Joinery()
    tack_saddle(tack,0,0,.48)
    tack.materials=['team' if k=='oxblood' else k for k in tack.materials]
    place(g,tack,1.00,-1.02,yaw=-.32)
    for x,y,z in ((-.53,-.96,.09),(-.85,-1.05,.09),(-.67,-1.01,.29)):
        hay(g,x,y,z,.34,.23,.21,.16)
    shop_finish(g,'stable_west_europe_feudal')


def siege_shop():
    from gen_wave4_civic import crate
    from gen_guilds import wheel,circular_section
    g=shop_yard()
    for y in (-.72,.10,.96):
        for s in (-1,1):
            x=s*.647
            clipped(g,x,y,.084,.245,.253,.36,'ashlar',.023)
            g.stick((x,y,.38),(x,y,1.36),.106,'wood')
            g.stick((x,y,1.02),(x-s*.248,y,1.35),.079,'oak')
            g.stick((x+s*.078,y,1.35),(0,y,1.967),.105,'wood')
            g.stick((x-s*.08,y,1.36),(s*.20,y,1.753),.055,'sap')
        g.stick((-.746,y,1.35),(.746,y,1.35),.108,'wood')
        g.stick((0,y,1.36),(0,y,1.963),.077,'oak')
    shop_shell(g,0,1,.994,.1,.088,.80)
    shop_roof(g,0,.12,1.353,1.60,2.02,.658)
    shop_shed(g,-.93,.11,.79,1.87,.608,.305,-pi/2)
    for y in (-.68,.12,.94):
        shop_shell(g,-1.17,y,.168,.185,.085,.207)
        g.stick((-1.17,y,.262),(-1.17,y,.844),.082,'oak')
        g.stick((-1.17,y,.70),(-.93,y,.945),.054,'wood')
    for y in (-.27,.45):
        wheel(g,-.99,y,.394,.264,axis='side')
    for z in (.426,.678):
        g.stick((-1.172,-.694,z),(-1.172,.965,z),.055,'oak')
    # A masonry chimney and timbered rear gable close the smithy behind the exposed trusses.
    g.front([(-.62,.887),(.62,.887),(.62,1.362),(0,1.905),(-.62,1.362)],.945,.055,'plaster')
    for x in (-.55,0,.55):
        g.box(x,1.017,.858,.071,.056,.98-.80*abs(x),'wood')
    for x in (-.25,.25):
        wall=Joinery()
        casement(wall,0,0,1.055,.178,.214)
        place(g,wall,x,1.016,yaw=pi)
    shop_shell(g,-.496,.663,.235,.210,1.53,.574)
    clipped(g,-.496,.663,2.085,.276,.259,.060,'creamstone',.019)
    g.box(-.496,.663,2.145,.156,.128,.010,'dusk')
    g.stick((.62,-.57,1.39),(1.26,-.67,1.65),.109,'oak')
    g.stick((.63,-.58,1.07),(1.03,-.66,1.57),.064,'wood')
    circular_section(g,(1.20,-.67,1.55),.079,.028,.054,10,'bronze')
    g.stick((1.205,-.669,1.51),(1.205,-.669,.68),.014,'cord',n=5)
    circular_section(g,(1.203,-.668,.65),.05,.035,.020,10,'iron')
    wheel(g,.766,-.84,.479,.390,axis='front',n=18)
    crest_banner(g,0,-.799,1.54,.323,.524)
    for x in (-.30,.26): g.box(x,-.31,.089,.095,.38,.217,'wood')
    for j in range(4): g.box(0,-.46+j*.089,.302,.77,.080,.042,'oak' if j%2 else 'sap')
    barrel(g,-1.02,-.879,.085,.123,.288)
    for y in (-.347,.436):
        for x in (.877,1.17):
            g.stick((x,y,.092),(1.02,y,.315),.060,'wood')
        g.box(1.022,y,.288,.377,.112,.068,'oak')
    for i in range(3):
        g.stick((.873+.107*i,-.51,.397),(.89+.107*i,.676-.08*i,.389),.128,'oak' if i%2 else 'wood',n=6)
    crate(g,.15,.423,.089,.354,.278,.226)
    for x in (-.26,.19):
        g.stick((x,-.63,.092),(x,-.61,.371),.053,'oak')
        g.stick((x-.075,-.60,.376),(x+.075,-.62,.376),.042,'wood')
    add_socket('SOCKET_RALLY',(0,-1.18,.089))
    shop_finish(g,'siege_workshop_west_europe_castle')


def arsenal_hall():
    g=shop_yard()
    for side in (-1,1):
        x=.69*side
        shop_shell(g,x,.11,.235,1.93,.084,1.12)
        shop_shell(g,side*.525,-.818,.415,.170,.084,.95)
        for y in (-.425,.143,.733):
            win=Joinery()
            lancet(win,0,0,.414,.260,.507,glow=False)
            place(g,win,side*.834,y,yaw=side*pi/2)
        clipped(g,side*.607,.53,1.17,.383,.365,.816,'ashlar',.031)
        levels=[(1.93,.225),(1.975,.233),(2.038,.199),(2.23,.174),(2.506,.141),(2.573,.176),(2.627,.174),(2.63,.132)]
        spun(g,side*.607,.53,levels,12,['bronze','iron','iron','iron','bronze','bronze','bronze'])
        g.pillar(side*.607,.53,2.628,.13,.13,.003,'dusk',12,0)
        for z,r in ((2.14,.194),(2.33,.171)): g.pillar(side*.607,.53,z,r,r,.027,'bronze',12,0)
        for y in (-.766,-.09,.986):
            clipped(g,side*.805,y,.089,.173,.19,.98,'creamstone',.025)
            clipped(g,side*.805,y,1.063,.213,.220,.054,'ashlar',.019)
        # Timber barrel bays shelter the cooperage against the masonry side walls.
        shop_shed(g,side*1.023,.45,.634,1.35,.564,.193,side*pi/2,False)
        for y in (-.126,1.018):
            g.stick((side*1.267,y,.089),(side*1.267,y,.666),.076,'wood')
            g.stick((side*1.267,y,.483),(side*1.05,y,.715),.052,'oak')
        for i,y in enumerate((.06,.42,.84)):
            barrel(g,side*1.045,y,.093,.129,.297,'dark' if i%2 else 'wood')
    shop_shell(g,0,.988,1.54,.145,.084,1.09)
    g.front([(-.81,.968),(.81,.968),(.81,1.218),(0,1.966),(-.81,1.218)],-.827,1.86,'ashlar')
    shop_roof(g,0,.123,1.174,1.85,2.107,.856,clay=False)
    for s in (-1,1):
        g.stick((s*.881,-.949,1.179),(0,-.949,2.058),.055,'creamstone')
        for y in (-.416,.148):
            dorm=Joinery()
            dorm.front([(-.107,0),(.107,0),(.107,.155),(0,.29),(-.107,.155)],0,.15,'ashlar')
            casement(dorm,0,-.016,.024,.125,.130)
            shop_roof(dorm,0,.077,.159,.256,.254,.15,clay=False)
            place(g,dorm,s*.646,y,1.49,s*pi/2)
    opening(g,0,-.940,.089,.363,.486,.365,.080,.152)
    crest_banner(g,0,-.874,1.714,.313,.52)
    for x in (-.191,.191):
        opening(g,x,.391,.089,.122,.108,.125,.038,.05)
        g.box(x,.458,.12,.177,.038,.164,'glass')
    # Bronze examples on the foundry apron frame the stone portal.
    spun(g,.722,-1.081,[(.091,.247),(.119,.245),(.147,.208),(.226,.159),(.383,.134),(.420,.087),(.441,.027)],
         16,['bronze','brass','bronze','bronze','brass','bronze'])
    tx,ty=-.790,-1.085
    tube=Joinery()
    spun(tube,0,0,[(0,.091),(.06,.115),(.125,.087),(.399,.071),(.448,.092),(.495,.09),(.497,.065)],
         12,['bronze','brass','bronze','bronze','brass','bronze'])
    tube.pillar(0,0,.497,.064,.064,.002,'dusk',12,0)
    for v in tube.verts: v.x,v.y,v.z=v.z,v.x,v.y+.221
    place(g,tube,tx-.206,ty,yaw=.16)
    for x in (tx-.15,tx+.15): clipped(g,x,ty,.086,.10,.25,.102,'wood',.016)
    shop_finish(g,'arsenal')


from math import cos, pi, sin, tau
from building_craft import Joinery, palette
from common_utils import add_socket, make_pbr_material
from gen_guilds import GuildGeometry, panel
from gen_royal import curtain, square_flag
from gen_wave6_royal_ages import COLORS as ROYAL_COLORS, SURFACE as ROYAL_SURFACE, bonded_drum, casements
from landmark6_carving import arch_rib, finial, hoop, roof as nave_roof, turn
from pbr_craft import finish_pbr
from royal_masonry import battlement, clipped, crest_banner, lancet, merlon, opening, place, roof_panels, spun, turret


def masonry_drum(g, x, y, radius, crown, sectors):
    """Battered base, bonded ashlar and an open hoarding overlooking the court."""
    r = radius
    bands = [(.07,1.15),(.14,1.18),(.34,1.07),(.49,1),(.55,.98),
             (crown-.24,.96),(crown-.19,1.03),(crown-.12,1.12),(crown,1.13)]
    spun(g,x,y,[(z,r*k) for z,k in bands],sectors,
         ['mossstone','ashlar','stone','creamstone','mortar','ashlar','creamstone','ashlar'],pi/sectors)
    bonded_drum(g,x,y,.47,r*1.01,crown-.70,6,sectors)
    g.pillar(x,y,crown+.002,r*.91,r*.90,.022,'slate',sectors)
    for i in range(sectors):
        a=tau*i/sectors
        cornice=[(x+s*r*cos(a+t),y+s*r*sin(a+t)) for s,t in
                 ((1.13,-.21),(1.13,.21),(.81,.21),(.81,-.21))]
        if i%2==0:
            merlon(g,cornice,crown)
        b=a+pi/sectors
        g.stick((x+.94*r*cos(b),y+.94*r*sin(b),crown-.29),
                (x+1.07*r*cos(b),y+1.07*r*sin(b),crown-.13),.071,'ashlar',.107)
    for i in range(4):
        a=i*pi/2
        niche=Joinery()
        niche.front([(-.032,0),(.032,0),(.032,.127),(0,.179),(-.032,.127)],0,.011,'dusk')
        place(g,niche,x+r*sin(a),y-r*cos(a),crown-.54,a)


def royal_castle():
    g=GuildGeometry()
    g.inlays={}
    clipped(g,0,0,0,3.83,3.83,.068,'mossstone',.11)
    clipped(g,0,.05,.053,3.57,3.51,.054,'silt',.10)
    for row in range(6):
        for j in range(5):
            x=(j-2)*.29+.05*(row%2)
            g.box(x,-1.61+row*.27,.105,.28,.253,.017,('ashlar','stone','mossstone')[(j+row)%3])
    for side in (-1,1):
        wall=Joinery()
        curtain(wall,2.82,1.00)
        place(g,wall,side*1.41,0,0,side*pi/2)
        # Look down into an open cloister and two slate-roofed ranges around the bailey.
        nave_roof(g,side*1.10,.05,1.07,.56,2.44,.26)
        for y in (-.80,-.18,.44,.98):
            rib=Joinery()
            opening(rib,0,0,.104,.19,.53,.27,.043,.23,True)
            place(g,rib,side*.89,y,0,-side*pi/2)
        wall=Joinery()
        curtain(wall,.79,.95)
        place(g,wall,side*1.035,-1.40)
        for y in (-1.35,1.35):
            x=side*1.43
            crown=1.65 if y<0 else 1.80
            masonry_drum(g,x,y,.371,crown,14)
            turn(g,x,y,[(.648,.375),(.688,.375)],'team',14,pi/14,False)
            square_flag(g,x,y,crown+.04,.415,.235)
        tapestry=Joinery()
        crest_banner(tapestry,0,0,1.07,.22,.42)
        place(g,tapestry,side*1.548,-.10,0,side*pi/2)
    rear=Joinery()
    curtain(rear,2.76,1.06)
    place(g,rear,0,1.42,0,pi)
    tapestry=Joinery()
    crest_banner(tapestry,0,0,1.15,.25,.52)
    place(g,tapestry,0,1.559,0,pi)
    for x in (-.86,-.43,.43,.86):
        clipped(g,x,1.541,.07,.109,.150,.82,'ashlar',.015)
        clipped(g,x,1.541,.87,.13,.17,.09,'creamstone',.012)
    for side in (-1,1):
        masonry_drum(g,side*.53,-1.45,.263,1.48,12)
        crest_banner(g,side*.53,-1.72,1.32,.21,.66)
    opening(g,0,-1.57,.108,.32,.61,.46,.12,.39,True)
    clipped(g,0,-1.39,1.24,.89,.42,.103,'creamstone',.046)
    battlement(g,0,-1.52,1.33,.77,.13,3)
    for i in range(-3,4):
        x=i*.082
        low=.64+.064*abs(i)
        g.stick((x,-1.51,low),(x,-1.51,1.21-.041*abs(i)),.027,'iron')
        g.stick((x,-1.51,low-.07),(x,-1.51,low+.01),.004,'iron',.028)
    for z in (.89,1.04):
        g.box(0,-1.53,z,.61,.022,.027,'iron')
    # A high rear donjon and its corner stair leave the entrance court clear.
    clipped(g,0,.83,.106,1.82,.95,2.02,'mortar')
    for a,x,y,w in [(0,0,.35,1.78),(pi,0,1.31,1.78),(pi/2,.915,.83,.95),(-pi/2,-.915,.83,.95)]:
        casements(g,x,y,1.40,2,.29,.215,.47,a)
        for j in (-1,1):
            xx=x+j*w*.405*cos(a)
            yy=y+j*w*.405*sin(a)
            clipped(g,xx,yy,.12,.102,.104,1.87,'ashlar',.014)
    for x in (-.60,0,.60):
        opening(g,x,.14,.107,.183,.43,.26,.051,.24,True)
    nave_roof(g,0,.23,.87,.49,1.93,.28,pi/2)
    clipped(g,0,.83,2.043,1.94,1.06,.139,'creamstone')
    roof_panels(g,0,.83,2.176,2.02,1.21,.63,'slate')
    for x in (-.56,0,.56):
        front=Joinery()
        front.front([(-.110,0),(.110,0),(.110,.24),(0,.385),(-.110,.24)],0,.23,'ashlar')
        lancet(front,0,-.009,.061,.11,.207,glow=True)
        place(g,front,x,.36,2.27)
    turret(g,.85,1.08,.102,.19,2.47,'spire')
    crest_banner(g,.77,.325,1.92,.20,.64)
    square_flag(g,-.57,.83,2.69,.40,.42)
    add_socket('SOCKET_MUZZLE',(0,-1.49,1.39))
    add_socket('SOCKET_RALLY',(0,-1.84,.10))
    add_socket('SOCKET_FIRE_01',(0,.83,2.30))
    royal_finish(g,'castle_west_europe_castle')


def jewelled_lancet(g,x,y,z,w,h,yaw=0):
    """A lead matrix of lozenge panes, small jewel lights and a carved ogee."""
    face=Joinery()
    cap=[(-.5,0),(.5,0),(.5,.59),(.35,.83),(0,1),(-.35,.83),(-.5,.59)]
    face.front([(u*w,v*h) for u,v in cap],-.001,.021,'dusk')
    for j in range(3):
        u=(j-1)*.31
        for k in range(4):
            v=.107+k*.19
            if k==3 and j!=1: continue
            pane=[(u-.128,v),(u,v-.081),(u+.128,v),(u,v+.088)]
            panel(face,[(a*w,-.010,b*h) for a,b in pane],(0,-1,0),
                  ('sapphire','ruby','honeyglass','jadeglass')[(j+2*k)%4])
        face.box(u*w,-.012,.025*h,.010,.014,h*(.72 if j!=1 else .84),'bronze')
    place(g,face,x,y,z,yaw)
    arch_rib(g,x,y,z,w,h,yaw,thick=.028,depth=.021)


def rose_medallion(g,x,y,z,r):
    for i in range(16):
        a=i*tau/16
        def p(rad,t):
            return (x+r*rad*cos(a+t),y,z+r*rad*sin(a+t))
        for band,clr in [(0,'sapphire'),(1,'ruby')]:
            lo,hi=(.14,.63) if band==0 else (.66,.94)
            mid=(lo+hi)*.5
            points=[p(lo,0),p(mid,-.168),p(hi,0),p(mid,.168)]
            panel(g,points,(0,-1,0),clr if i%4 else 'honeyglass')
        g.stick(p(.14,0),p(.94,.173),.014,'brass',n=4)
    for k,wire,tag in [(.13,.019,'brass'),(.64,.012,'bronze'),(.98,.027,'limestone'),(1.08,.022,'creamstone')]:
        hoop(g,(x,y-.003,z),(1,0,0),(0,0,1),r*k,wire,tag,32)


def imperial_cathedral():
    from gen_age_landmarks import bell_tower
    g=GuildGeometry()
    g.inlays={}
    curb=[(.62,-1.915),(1.05,-1.82),(1.09,-1.51),(1.48,-1.31),
          (1.48,.09),(1.88,.15),(1.915,.24),(1.915,.77),(1.49,.87),
          (1.49,1.54),(1.31,1.75),(.95,1.82),(.81,1.915)]
    outline=curb+[(-u,v) for u,v in reversed(curb)]
    g.horizontal(outline,0,.063,'mossstone')
    g.horizontal([(.98*u,.98*v) for u,v in outline],.057,.055,'ashlar')
    g.box(0,0,.111,1.17,3.33,1.56,'mortar')
    nave_roof(g,0,0,1.671,1.26,3.37,.54)
    for s in (-1,1):
        g.box(s*.76,.09,.113,.41,3.04,.77,'ashlar')
        nave_roof(g,s*.76,.09,.875,.48,3.11,.21)
        for py in (-1.04,-.52,0,.53,1.08,1.57):
            if abs(py-.53)>.05:
                jewelled_lancet(g,s*.976,py,.21,.24,.57,s*pi/2)
                jewelled_lancet(g,s*.593,py,1.09,.27,.505,s*pi/2)
            # Slender two-level arched flyers stand clear of the sloping aisle roofs.
            xx=s*1.34
            clipped(g,xx,py-.16,.109,.143,.153,.91,'ashlar',.017)
            finial(g,xx,py-.16,1.0,.42,.079)
            for h in (.65,1.04):
                profile=[(.58,h+.57),(.58,h+.67),(1.345,h+.092),(1.345,h-.002),
                         (1.20,h+.15),(1.03,h+.30),(.84,h+.43),(.69,h+.50)]
                g.front([(s*u,v) for u,v in profile],py-.208,.092,'creamstone')
        belfry=GuildGeometry()
        belfry.inlays={}
        bell_tower(belfry,0,0)
        for v in belfry.verts:
            v.x*=.64; v.y*=.65; v.z*=.70
        place(g,belfry,s*.72,-1.42)
        crest_banner(g,s*.72,-1.65,1.47,.188,.61)
        roof_gold(g,s*.72,-1.42,1.99,.238,.35,.22)
    # A cross-gabled transept exposes its full coloured end windows between the flying piers.
    g.box(0,.51,.113,2.58,.59,1.27,'mortar')
    nave_roof(g,0,.51,1.38,.68,2.66,.55,pi/2)
    for s in (-1,1):
        jewelled_lancet(g,s*1.299,.51,.41,.408,.932,s*pi/2)
        for k in range(4):
            g.box(s*(1.40+k*.102),.51,.11,.11,.56+k*.031,.106-.021*k,'creamstone')
        finial(g,s*1.303,.18,1.36,.32,.059)
        finial(g,s*1.303,.84,1.36,.32,.059)
    for x in (-.70,0,.70):
        jewelled_lancet(g,x,1.627,.21,.245,.62,pi)
    g.front([(-.62,.11),(.62,.11),(.62,1.67),(0,2.33),(-.62,1.67)],-1.681,.174,'ashlar')
    for s in (-1,1):
        g.stick((s*.63,-1.706,1.66),(0,-1.706,2.36),.052,'limestone')
    g.front([(-.30,.13),(.30,.13),(.30,.56),(0,.85),(-.30,.56)],-1.704,.045,'oak')
    for k in range(3):
        arch_rib(g,0,-1.735-.013*k,.125,.585+.108*k,.76+.083*k,thick=.038,depth=.033)
    for i in range(4):
        g.box(0,-1.871+i*.055,.056,.98-i*.051,.105,.025*(i+1),'creamstone')
    rose_medallion(g,0,-1.728,1.455,.427)
    # The chevet's three-level window, terminating piers and baldachin catch the rear light.
    for x in (-.49,.49):
        clipped(g,x,1.675,.106,.105,.14,1.43,'limestone',.012)
        finial(g,x,1.669,1.55,.32,.064)
    for x in (-.29,0,.29):
        jewelled_lancet(g,x,1.685,.69,.219,.636,pi)
    jewelled_lancet(g,0,1.698,1.39,.36,.43,pi)
    for s in (-1,1):
        g.stick((s*.61,1.684,1.69),(0,1.684,2.22),.057,'limestone')
    for y in (-1.49,-1.19,-.89,-.59,-.29,.01,.95,1.25,1.54):
        finial(g,0,y,2.21,.105,.023)
    g.stick((0,-1.69,2.225),(0,1.68,2.225),.027,'brass')
    turn(g,0,.49,[(1.83,.465),(2.00,.483),(2.05,.461),(2.31,.457),(2.34,.484)],'creamstone',12)
    for i in range(8):
        a=tau*i/8
        jewelled_lancet(g,.456*cos(a),.49+.456*sin(a),2.061,.159,.232,a+pi/2)
    roof_gold(g,0,.49,2.335,.491,.37,.84)
    square_flag(g,-.67,-1.38,2.15,.44,.256)
    add_socket('SOCKET_RALLY',(0,-1.84,.13))
    royal_finish(g,'wonder_west_europe_imperial')


def roof_gold(g,x,y,z,r,h,needle):
    """Folded copper gores, a pierced lantern and a fine gilt crossing spire."""
    sides=12
    profile=[(0,1),(.09,1.02),(.29,.94),(.52,.76),(.75,.51),(.97,.30)]
    turn(g,x,y,[(z+a*h,b*r) for a,b in profile],('gold','pale_gold','gold','honey_gold'),sides)
    for i in range(0,sides,2):
        a=pi/8+i*tau/sides
        points=[(x+b*r*cos(a),y+b*r*sin(a),z+a0*h) for a0,b in profile]
        for p,q in zip(points,points[1:]):
            g.stick(p,q,.015,'brass',n=4)
        g.stick(points[-1],(x+.22*r*cos(a),y+.22*r*sin(a),z+h+needle*.27),.021,'bronze',n=4)
    turn(g,x,y,[(z+h+needle*.25,r*.31),(z+h+needle*.31,r*.34),
                (z+h+needle*.54,r*.15),(z+h+needle,r*.014)],'gold',8)
    g.stick((x,y,z+h+needle*.97),(x,y,z+h+needle+.11),.019,'brass',n=4)
    g.stick((x-.031,y,z+h+needle+.064),(x+.031,y,z+h+needle+.064),.015,'brass',n=4)


def royal_finish(g,name):
    g.cull_interior()
    colors=ROYAL_COLORS|{'mortar':'a8a08f','slateblue':'3f5772','shale':'526b87',
                        'paint_tile':'344c70','ruby':'df4046','sapphire':'4777df',
                        'honeyglass':'eca743','jadeglass':'74ab85'}
    obj=g.object(name,palette(colors),ao=True)
    glass={}
    for tag,rgb in [('ruby',(.64,.012,.018)),('sapphire',(.021,.12,.65)),
                    ('honeyglass',(.96,.42,.041)),('jadeglass',(.026,.38,.16))]:
        if tag in g.materials:
            glass[tag]=make_pbr_material('MAT_CATHEDRAL_'+tag.upper(),(*rgb,1),.32,
                                         emission_color=(*rgb,1),emission_strength=.34)
    profiles=ROYAL_SURFACE|{'honeyglass':'honeyglass','jadeglass':'jadeglass','ashlar':'masonry'}
    if 'gold' in g.materials:
        # Leaf over gesso retains its honey colour beneath overcast lighting.
        glass['gilt']=make_pbr_material('MAT_WATER_GILDED_COPPER',(.95,.82,.52,1),.41,.46,
                                        emission_color=(.38,.22,.04,1),emission_strength=.09)
        profiles.update(dict.fromkeys(('gold','pale_gold','honey_gold'),'gilt'))
    finish_pbr(obj,[profiles[k] for k in g.materials],emissive_materials=glass)


from m9c_fort_helpers import FORT_RECIPES

SEAMS = {'palisade_wall', 'palisade_gate', 'stone_wall', 'stone_gate'}
RECIPES = [
    ('barracks_west_europe_dark', 3, dark_barracks),
    ('barracks_west_europe_feudal', 3, feudal_barracks),
    ('archery_range_west_europe_feudal', 3, archers_yard),
    ('stable_west_europe_feudal', 3, stables),
    ('siege_workshop_west_europe_castle', 3, siege_shop),
    ('arsenal', 3, arsenal_hall),
    *((name, 2 if name == 'keep_tower' else 1, build) for name, build in FORT_RECIPES.items()),
    ('castle_west_europe_castle', 4, royal_castle),
    ('wonder_west_europe_imperial', 4, imperial_cathedral),
]


def prepare_plot(name, width):
    """Fit the plot without skewing roofs. Tile seams and gate hinges are authored to measure."""
    bpy.context.view_layer.update()
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
    corners = [obj.matrix_world @ Vector(c) for obj in meshes for c in obj.bound_box]
    low, high = [Vector([op(p[i] for p in corners) for i in range(3)]) for op in (min, max)]
    center = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
    limit = 15000 if width == 4 else 8000
    triangles = 0
    has_team_faces = False
    for mesh in meshes:
        mesh.data.calc_loop_triangles()
        triangles += len(mesh.data.loop_triangles)
        team = mesh.data.materials.find('MAT_TEAM_COLOR')
        if team >= 0:
            has_team_faces |= any(p.material_index == team for p in mesh.data.polygons)
    if not 0 < triangles <= limit or not has_team_faces:
        raise ValueError(f'{name}: {triangles}/{limit} triangles; painted team faces={has_team_faces}')
    if name in SEAMS:
        if max(abs(low.x + .5), abs(high.x - .5), abs(center.y), abs(low.z)) > 1e-5:
            raise ValueError(f'{name}: ground and X joining planes must match: {low[:]}, {high[:]}')
    else:
        span = max(high.x-low.x, high.y-low.y)
        scale = (width - .16) / span
        fit = Matrix.Scale(scale, 4) @ Matrix.Translation(-center)
        for obj in meshes:
            world = obj.matrix_world
            obj.data.transform(world.inverted() @ fit @ world)
            obj.data.update()
        for obj in bpy.context.scene.objects:
            if obj.type == 'EMPTY' and obj.name.startswith('SOCKET_'):
                at = obj.matrix_world.copy()
                at.translation = fit @ at.translation
                obj.matrix_world = at
    return triangles


def main(directory, only=None):
    for name, width, builder in selected_assets(RECIPES, only):
        reset_scene()
        builder()
        triangles = prepare_plot(name, width)
        export_glb(str(directory / (name + '.glb')), export_yup=True,
                   export_vertex_color='ACTIVE', export_tangents=True)
        print(f'[M9C] {name}: {triangles} triangles', flush=True)


if __name__ == '__main__':
    main(*generator_args())

