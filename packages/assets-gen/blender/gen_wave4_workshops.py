"""Shield Kingdom guilds: the armourer's coal forge and the heavy timber yard."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, plot, window
from common_utils import export_glb, make_pbr_material, reset_scene
from gen_guilds import blacksmith, circular_section, guild_palette, wheel, workshop
from gen_wave2_timber import hewn_log
from generator_cli import generator_args, selected_assets
from hero_royal import PROFILE, lamp
from pbr_craft import finish_pbr
from royal_masonry import masonry_face, place, remove_buried_faces, royal_palette, spun


def garniture(g,x,y):
    """A burnished cuirass on an oak display stand; the breast ridge casts a clear shadow."""
    rack=Joinery()
    for side in (-1,1):
        rack.stick((side*.24,.06,.10),(side*.22,.06,1.08),.058,'wood')
        rack.stick((side*.22,-.080,.086),(side*.22,.170,.086),.062,'wood')
    rack.stick((-.27,.055,1.04),(.27,.055,1.04),.051,'oak',n=6)
    for side in (-1,1):
        rack.stick((side*.112,.049,1.04),(side*.122,-.012,.956),.023,'oxblood')
    # The silhouette narrows below the armpit, widens over the ribs, then pinches at the waist.
    rows = [(.56,.121,.058),(.606,.142,.075),(.67,.139,.090),(.73,.169,.111),
            (.802,.187,.117),(.846,.166,.114),(.90,.157,.091),(.946,.148,.067)]
    sections=[]
    for i,(z,r,d) in enumerate(rows):
        ring=[]
        for j in range(12):
            a = -pi/2+j*tau/12
            zz = z+(.037*abs(cos(a))-.020*max(0,-sin(a)) if i==7 else 0)
            if i==0: zz-=.036*max(0,-sin(a))**5
            ring.append((r*cos(a),-.023+d*sin(a)-.017*max(0,-sin(a))**7,zz))
        sections.append(ring)
    tone = ['iron']+['steeltrim' if k==0 else 'plate' for k in range(7) for _ in range(12)]+['iron']
    rack.rings(sections,tone)
    for side in (-1,1):
        for index in range(3):
            r=.087-.009*index
            xx=side*(.161+.009*(2-index))
            spun(rack,xx,-.01,[(.815+.030*index,r),(.842+.030*index,r*.99),
                                (.862+.030*index,r*.80)],8,['steeltrim','plate'])
        for i in range(3):
            z=.56-i*.037
            rack.front([(side*.008,z+.014),(side*.121,z+.017),(side*.145,z-.032),
                        (side*.101,z-.045),(side*.009,z-.039)],-.102-.002*i,.025,'plate')
            rack.stick((side*.11,-.111,z-.01),(side*.11,-.122,z-.01),.014,'brass',n=6)
    place(g,rack,x,y,yaw=-.12)


def slack_tub(g,x,y):
    # Individual staves surround a low water surface visible between the iron bindings.
    for i in range(12):
        a,b=i*tau/12+.012,(i+1)*tau/12-.012
        block=[]
        for z,r in ((.087,.129),(.305,.168),(.305,.147),(.273,.143)):
            block.extend([(x+r*cos(t),y+r*sin(t),z+.006*sin(i*2.2)) for t in (a,b)])
        g.solid(block,[(0,1,3,2),(2,3,5,4),(4,5,7,6)],'oak' if i%3 else 'sap')
    for z,r in ((.135,.138),(.261,.160)):
        for i in range(12):
            a,b=i*tau/12,(i+1)*tau/12
            g.solid([(x+r*cos(t),y+r*sin(t),z+h) for h in (0,.027) for t in (a,b)],
                    [(0,1,3,2)],'iron')
    g.pillar(x,y,.252,.148,.148,.012,'water',12,angle=0)


def coal_hod(g,x,y):
    # Oak slats enclose a shallow charcoal bin next to the bellows.
    for side in (-1,1):
        for i in range(4):
            g.box(x+(i-1.5)*.102,y+side*.143,.10,.097,.032,.220,'wood' if i%2 else 'oak')
        for level in (.137,.277):
            g.box(x,y+side*.157,level,.426,.023,.034,'iron')
        g.box(x+side*.205,y,.10,.029,.269,.213,'oak')
    for i in range(18):
        xx=x+(i%5-2)*.069+.014*cos(4*i)
        yy=y+(i//5-1.5)*.063+.014*sin(3.7*i)
        zz=.279+.028*(1-abs(i%5-2)/2)
        lump=[]
        r=.050+.009*sin(2*i)
        for h,s in ((0,.83),(.035,1),(.074,.61)):
            lump.append([(xx+r*s*cos(i+k*tau/5),yy+r*s*sin(i+k*tau/5),zz+h+.008*cos(k+i))
                         for k in range(5)])
        g.rings(lump,['coal']+['coal' if k%5 else 'smoke' for k in range(10)]+['coal'])


def shoe_sign(g,x,y,z):
    # Two open heel ends and the concave inner curve read as a horseshoe against the plaster.
    for k in range(9):
        a,b=pi*(.77+k*1.46/9),pi*(.77+(k+1)*1.46/9)
        pts=[(x+r*cos(t),z+r*sin(t)) for t,r in ((a,.075),(a,.049),(b,.049),(b,.075))]
        g.front(pts,y,.014,'iron')
    for k in (0,2,5,8):
        a=pi*(.77+(k+.5)*1.46/9)
        xx=x+.062*cos(a);zz=z+.062*sin(a)
        g.stick((xx,y-.008,zz),(xx,y+.004,zz),.014,'brass',n=5)


def furnace(g):
    blacksmith(g)
    g.materials=[{'tile':'slateblue','red':'shale','ember':'lead'}.get(m,m) for m in g.materials]
    # Build a deep, smoke-dark top with a projecting cut-stone coping.
    x,y=.62,.02
    for k in range(4):
        dx,dy=(cos(k*pi/2),sin(k*pi/2))
        for j in range(2):
            u=(j-.5)*.164
            xx=x+.185*dx-u*dy; yy=y+.185*dy+u*dx
            w,d=(.090,.164) if k%2==0 else (.164,.090)
            g.bevel_box(xx,yy,2.355,w,d,.086,'ashlar' if j else 'smoke',.010)
    for theta in (0,pi/2,pi,3*pi/2):
        part=Joinery()
        masonry_face(part,.411,.68,5)
        place(g,part,x+.211*sin(theta),y-.211*cos(theta),1.535,theta)
    # Soot streaks dissect the sloping hood; ash-coloured lips pick up light at both edges.
    for side in (-1,1):
        g.stick((.48+side*.417,-.492,1.077),(.61+side*.165,-.172,1.49),.051,'slate',.036,n=5)
        g.stick((.48+side*.417,.228,1.073),(.60+side*.162,.205,1.49),.039,'slate',.030,n=5)
    g.stick((.043,-.485,1.055),(.922,-.485,1.055),.053,'iron',n=6)
    # Glowing fissures between cooler chunks make a bank of live coal at the arch mouth.
    for i in range(17):
        xx=.48+(i%6-2.5)*.069+.018*sin(2.11*i)
        yy=-.487+(i//6)*.073+.009*cos(i)
        z=.36+.004*(i%2)
        r=.039+.010*cos(i*1.90)
        rings=[[(xx+r*s*cos(i+j*tau/5),yy+.77*r*s*sin(i+j*tau/5),z+h)
                for j in range(5)] for h,s in ((0,.84),(.031,1),(.051,.70))]
        g.rings(rings,['charcoal_glow']+['charcoal_glow' if j%3 else 'coal' for j in range(10)]+
                ['coal' if i%3 else 'charcoal_glow'])
    for theta in (pi,1.5*pi):
        part=Joinery()
        window(part,0,0,.462,.31,.321)
        part.box(0,-.044,.584,.258,.020,.022,'wood')
        place(g,part,-.61+.495*sin(theta),.51-.634*cos(theta),yaw=theta)
    garniture(g,-.65,-.63)
    slack_tub(g,.590,-.920)
    coal_hod(g,.925,.986)
    shoe_sign(g,-.883,-.148,.759)
    shoe_sign(g,-.350,-.148,.784)
    # Worn working surface, a cross-peen hammer and loose curved tongs by the anvil.
    g.stick((-.220,-1.10,.629),(.041,-.88,.726),.037,'sap',end_width=.027,n=7)
    g.stick((-.023,-.825,.728),(.100,-.958,.717),.076,'plate',.054,n=6)
    g.stick((.832,-.975,.088),(1.09,-.863,.22),.017,'iron',n=5)
    g.stick((.867,-1.02,.086),(1.088,-.867,.22),.020,'iron',n=5)
    lamp(g,-1.045,-.147,.818)


def stone_ball(g,x,y,z,r,seed):
    rings=[]
    for i,(h,s) in enumerate(((-.86,.53),(-.45,.93),(.17,1),(.68,.72),(.92,.36))):
        rings.append([(x+r*s*(1+.045*sin(k*2.13+seed))*cos(tau*k/7+.07*i+seed),
                       y+r*s*sin(tau*k/7+.07*i+seed),z+r*h) for k in range(7)])
    g.rings(rings,['slate']+['stone' if (i+seed)%7<3 else 'ashlar' for i in range(28)]+['creamstone'])


def yard(g):
    workshop(g)
    # The cantilever and its arcing knee project out of the roof silhouette on the yard side.
    hewn_log(g,(-.98,.47,.14),(-.91,.40,2.078),.219,.154,10)
    hewn_log(g,(-.913,.57,1.983),(-.785,-.939,2.219),.183,.135,9)
    knee=[(-.947,.425,1.207),(-.913,.243,1.578),(-.842,-.246,1.910),(-.812,-.640,2.114)]
    for a,b in zip(knee,knee[1:]):
        hewn_log(g,a,b,.129,.109,7)
    for xx,yy,zz in ((-.933,.403,1.440),(-.915,.395,1.845)):
        g.pillar(xx,yy,zz,.098,.096,.057,'iron',9)
    for yy,zz in ((-.864,2.205),(-.755,2.187)):
        g.stick((-.803,yy+.017,zz-.002),(-.800,yy-.019,zz+.002),.151,'iron',n=9)
    g.stick((-.780,-.862,2.144),(-.785,-.862,1.139),.021,'rope',n=6)
    for s in (-1,1):
        g.stick((-.785,-.862,1.139),(-.785+s*.268,-.818,.85),.021,'rope',n=6)
    # An unfinished wheel hangs slightly inclined above the timber stacking trestle.
    leaning=Joinery()
    wheel(leaning,0,0,0,.394,axis='front',n=18)
    circular_section(leaning,(0,0,0),.405,.377,.081,18,'iron')
    for i in range(9):
        a=i*tau/9
        x,z=.356*cos(a),.356*sin(a)
        leaning.stick((x,-.034,z),(x,-.048,z),.024,'steeltrim',n=6)
    for v in leaning.verts:
        v.y,v.z = v.y*.986-v.z*.167,v.y*.167+v.z*.986
    place(g,leaning,-.785,-.82,.594,yaw=.08)
    # Loose stones on a skid distinguish this workshop from a general sawmill.
    for xx in (.65,1.11):
        hewn_log(g,(xx,-1.123,.11),(xx,-.73,.11),.071,.060,7)
    for i in range(4):
        g.box(.894,-1.048+i*.085,.124,.682,.077,.037,'wood' if i%2 else 'oak')
    for i,(x,y,z,r) in enumerate(((.671,-1.016,.274,.127),(.913,-1.006,.291,.148),
                  (1.134,-.986,.267,.122),(.754,-.805,.272,.131),(1.004,-.790,.282,.139),
                  (.832,-.918,.436,.137),(1.040,-.910,.422,.126))):
        stone_ball(g,x,y,z,r,i)
    # Iron-soled rafters, headstock keys and glowing lantern at the open work floor.
    for x in (-.962,.748):
        for y in (-.277,.63):
            g.stick((x,y-.102,1.623),(x,y+.096,1.623),.071,'iron',n=8)
            g.stick((x,y-.098,.602),(x,y+.099,.602),.057,'iron',n=7)
    for i in range(9):
        a=i*tau/9
        xx,zz=.52+.571*cos(a),.84+.571*sin(a)
        g.stick((xx,-.601,zz),(xx,-.614,zz),.029,'steeltrim',n=6)
    circular_section(g,(.52,-.543,.84),.614,.589,.073,20,'iron')
    lamp(g,.754,-.401,1.375)
    # A sheathed beam waiting on the outer storage trestle. The forge bands are spaced
    # irregularly where they grip the taper; both exposed ends keep real end grain.
    for yy in (.112,.802):
        for s in (-1,1):
            hewn_log(g,(1.09+s*.174,yy,.087),(1.09+s*.088,yy,.325),.082,.064,6)
        g.stick((.90,yy,.302),(1.28,yy,.301),.082,'wood')
    hewn_log(g,(1.09,-.055,.395),(1.09,1.083,.388),.182,.161,10)
    for yy in (.021,.894,.976):
        g.stick((1.09,yy,.392),(1.09,yy+.048,.391),.183 if yy<.10 else .167,'iron',n=10)
    for i in range(4):
        g.stick((.984,-.513+i*.083,.110),(1.224,-.483+i*.083,.135),.046,'oak',n=5)
    rack=Joinery()
    for i in range(5):
        rail=-.55+i*.192
        rack.box(rail,0,0,.169,.112,.080,'sap' if i%2 else 'oak')
        rack.stick((rail,-.029,.055),(rail+.022,-.04,.190),.035,'wood')
    place(g,rack,-.17,1.20,.790)


RECIPES=(('blacksmith_west_europe_feudal',furnace),('siege_workshop_west_europe_castle',yard))


def build_mesh(name,recipe):
    reset_scene()
    g=Joinery()
    plot(g,3)
    recipe(g)
    remove_buried_faces(g)
    pigments=guild_palette() | royal_palette()
    for tag,source in {'water':'lead','pale':'sap','adze':'oak','bark':'wood','cord':'linen',
                       'steeltrim':'metal','plate':'iron','coal':'dusk'}.items():
        pigments[tag]=pigments[source]
    pigments['plate']=(pigments['metal'][0],(.32,.40,.43,1))
    profiles=PROFILE | {'smoke':'masonry','limestone':'stone','water':'armour','pale':'endgrain',
                        'bark':'bark','adze':'wood','rope':'rope','plate':'armour','coal':'granite',
                        'steeltrim':'armour','charcoal_glow':'red_coal','flame_gold':'flame_core'}
    obj=g.object(name,pigments,ao=True)
    glows={}
    if 'charcoal_glow' in g.materials:
        for key,rgb,power in (('red_coal',(1,.053,.004),2.4),('flame_core',(1,.42,.033),2.8)):
            glows[key]=make_pbr_material('MAT_'+key.upper(),(*rgb,1),roughness=.82,
                                          emission_color=(*rgb,1),emission_strength=power)
    finish_pbr(obj,[profiles[key] for key in g.materials],emissive_materials=glows)
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for name,recipe in selected_assets(RECIPES,only):
        build_mesh(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
