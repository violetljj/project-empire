"""The western guild market and a small abbey with a glazed wheel of light."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, barrel, doorway, plot, shield
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from gen_guilds import circular_section, panel, slate_nave_roof
from gen_wave3_houses import casement
from hero_royal import PROFILE, lamp
from pbr_craft import finish_pbr
from royal_masonry import (clipped, crest_banner, lancet, masonry_face, opening,
                           place, remove_buried_faces, roof_panels, royal_palette, spun)


PAINT = {
    'wine':('a84f42','cloth'), 'flax':('e5ce98','cloth'), 'fern':('677e61','cloth'),
    'cord':('c09c6e','rope'), 'apple':('b64934','leaf'), 'pear':('afb352','leaf'),
    'loaf':('d4a467','earth'), 'grain':('e3ba69','earth'), 'copper':('be835a','bronze'),
    'glass_dark':('293746','armour'), 'rose_ruby':('a94335','rose_ruby'),
    'rose_lapis':('50808b','rose_lapis'),
    'roof_blue':('465a69','shingle'), 'blue_lip':('68808a','shingle'),
}


def plaza(g, x,y,w,d,cols,rows):
    for row in range(rows):
        cuts=[0]+[(i+.44*(row%2))/cols for i in range(cols+1)
                  if 0<(i+.44*(row%2))/cols<1]+[1]
        for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
            l,h=x+(a-.5)*w+.009,x+(b-.5)*w-.009
            low=y+(row/rows-.5)*d+.009
            high=y+((row+1)/rows-.5)*d-.009
            corners=[(l+.018,low),(h-.021,low),(h,low+.026),(h-.008,high),
                     (l+.015,high-.002),(l,high-.021)]
            tint=('stone','ashlar','lightstone','ashlar','mossstone')[(row*3+i*2)%5]
            panel(g,[(u,v,.088+.002*sin(i+row)) for u,v in corners],(0,0,1),tint)


def canopy(g,x,y,z,w,d,rise,colors):
    # Each cloth drop bellies between sewn seams and dips between ridge supports.
    n=len(colors)
    def point(u,t,side):
        hem=.026*sin(pi*n*u)**2
        return (x+w*(u-.5),y+side*d*t/2,
                z+rise*(1-t)-.071*sin(pi*t)-.045*sin(pi*u)-hem*(.24+.76*t))
    for i,mat in enumerate(colors):
        for side in (-1,1):
            for j in range(2):
                a,b=(i+.5*j)/n,(i+.5*(j+1))/n
                for t,s in ((0,.47),(.47,1)):
                    panel(g,[point(a,t,side),point(b,t,side),point(b,s,side),point(a,s,side)],
                          (0,side*.2,1),mat)
            # Pendant scallop and a narrow woven selvedge on the outward edge.
            pts=[point((i+f)/n,1,side) for f in (0,.28,.68,1)]
            lower=[(px,py+side*.008,pz-h) for (px,py,pz),h in zip(pts,(.058,.113,.112,.057))]
            for j in range(3):
                a,b=lower[j],lower[j+1]
                panel(g,[pts[j],pts[j+1],b,a],(0,side,0),mat)
                panel(g,[a,b,(b[0],b[1],b[2]-.010),(a[0],a[1],a[2]-.010)],(0,side,0),'flax')
    for s in (-1,1):
        xx=x+s*(w*.5-.038)
        for sign in (-1,1):
            yy=y+sign*(d*.5-.026)
            g.stick((xx,yy,.089),(xx,yy,z+.040),.042,'oak',.033,n=5)
            g.stick((xx,yy,z-.168),(xx-s*.13,yy,z-.017),.031,'wood')
        g.stick((xx,y,z-.044),(xx,y,z+rise+.06),.044,'oak',.027,n=5)
    g.stick((x-w*.5-.033,y,z+rise+.011),(x+w*.5+.033,y,z+rise+.011),.039,'sap',n=6)


def crate(g,x,y,z,w,d,h,tint='oak'):
    g.box(x,y,z,w-.025,d-.021,h*.38,'wood')
    for k in range(2):
        zz=z+h*(.12+.44*k)
        for s in (-1,1):
            g.box(x,y+s*d*.49,zz,w,.017,h*.36,tint)
            g.box(x+s*w*.49,y,zz,.017,d,h*.36,tint)
    for a in (-1,1):
        for b in (-1,1):
            g.box(x+a*(w/2-.019),y+b*(d/2-.017),z,.026,.026,h+.009,'sap')


def apple(g,x,y,z,r,p):
    tint='apple' if p%2==0 else 'pear'
    spun(g,x,y,[(z,r*.60),(z+.65*r,.98*r),(z+1.44*r,.82*r),
                (z+1.58*r,.42*r)],7,[tint,tint,tint],p*.29)
    g.stick((x,y,z+1.52*r),(x+.009,y+.004,z+1.83*r),.007,'wood',n=3)


def bag(g,x,y,z,r,h,tint='flax'):
    spun(g,x,y,[(z,r*.68),(z+h*.20,r*.92),(z+h*.54,r),
                (z+h*.83,r*.65),(z+h*.87,r*.30),(z+h*.95,r*.30),(z+h,r*.43)],
         8,[tint,tint,tint,tint,'cord',tint],x+y)


def balance(g,x,y):
    g.box(x,y,.089,.38,.25,.29,'wood')
    clipped(g,x,y,.375,.45,.31,.045,'oak',.018)
    spun(g,x,y,[(.419,.074),(.452,.071),(.47,.033),(.53,.028),(.754,.023),
                (.79,.046),(.834,.016)],8,['bronze','copper','brass','bronze','brass','bronze'])
    g.stick((x-.232,y,.765),(x+.225,y,.793),.025,'brass',n=6)
    for s in (-1,1):
        px=x+s*.21
        z=.779+s*.014
        for i in range(3):
            a=i*tau/3+.13
            g.stick((px,y,z),(px+.09*cos(a),y+.09*sin(a),z-.147),.009,'copper',n=3)
        spun(g,px,y,[(z-.194,.019),(z-.18,.065),(z-.151,.095),
                     (z-.146,.094),(z-.154,.079)],9,['copper','copper','brass','copper'])


def market(g):
    plot(g,3)
    plaza(g,0,-.05,2.57,2.53,9,12)
    g.box(-.20,.806,.094,1.81,.766,.992,'plaster')
    for side in (-1,1):
        y=.806+side*.391
        g.box(-.20,y,.081,1.89,.086,.211,'mossstone')
        for k in range(5):
            x=-1.095+k*.448
            g.box(x,y,.235,.060,.082,.854,'wood')
            if k<4:
                g.stick((x+.015,y,.584),(x+.427,y,1.05),.047,'oak')
        g.box(-.20,y,.55,1.87,.083,.061,'wood')
        g.box(-.20,y,1.019,1.94,.092,.074,'oak')
    for sign in (-1,1):
        x=-.2+sign*.919
        g.box(x,.806,.092,.076,.79,.17,'ashlar')
        side=Joinery()
        casement(side,0,0,.51,.326,.39,True)
        place(g,side,x,.806,0,sign*pi/2)
    roof_panels(g,-.20,.806,1.112,2.09,1.04,.513,'tile')
    # A gabled counting-house dormer silhouettes the baked-clay ridge.
    x=-.24
    g.box(x,.555,1.18,.455,.31,.328,'plaster')
    g.front([(x-.237,1.50),(x+.237,1.50),(x,1.738)],.386,.34,'plaster')
    casement(g,x,.376,1.267,.201,.211)
    for s in (-1,1):
        panel(g,[(x,.362,1.764),(x+s*.29,.362,1.499),(x+s*.29,.752,1.499),(x,.752,1.764)],
              (s,0,1),'slateblue')
        g.stick((x,.354,1.760),(x+s*.287,.354,1.495),.041,'oak')
    canopy(g,-.24,.21,.741,2.02,.79,.22,('team','flax','team','flax','team','flax','team'))
    canopy(g,-.92,-.665,.664,.714,.843,.172,('wine','flax','wine','flax','wine'))
    canopy(g,.833,.30,.707,.654,.813,.188,('fern','flax','fern','flax','fern'))
    for i in range(3):
        x=-.797+i*.547
        crate(g,x,-.168,.093,.506,.443,.29)
        for k in range(7):
            apple(g,x+(k%3-1)*.131+.015*(k//3),-.173+(k//3-.7)*.127,
                  .324,.059+.008*(k%2),2*k+i)
    # Wine casks stand in two low skids at the western booth.
    for x,y,r in ((-1.063,-.782,.134),(-.782,-.698,.144),(-.998,-.498,.114)):
        barrel(g,x,y,.089,r,r*2.21)
    for j,(x,y,r) in enumerate(((.697,.08,.103),(.939,.133,.118),(.861,.327,.102),
                                (.982,.499,.095),(.663,.515,.094))):
        bag(g,x,y,.091,r,r*2.8,'flax' if j%2 else 'wine')
    balance(g,.405,-.846)
    lamp(g,.856,-.495,.611)
    g.stick((.856,-.404,.09),(.856,-.404,.907),.044,'oak',n=5)
    lamp(g,-1.124,.374,.658)
    crate(g,.97,-.553,.09,.338,.282,.266)
    crate(g,1.103,-.311,.09,.29,.211,.228)
    for xx,yy,z in ((.895,-.544,.307),(1.042,-.547,.311),(1.109,-.31,.284)):
        loops=[[(xx+u*cos(i*tau/7),yy+v*sin(i*tau/7),z+h) for i in range(7)]
               for u,v,h in ((.045,.087,0),(.062,.099,.041),(.038,.067,.075))]
        g.rings(loops,'loaf')
    crest_banner(g,.504,.41,1.05,.212,.293)


def rose(g,x,y,z,r):
    # Two tessellated glass rings surround a glowing central star. Narrow lead
    # gaps separate each polygon, and raised stone ribs catch low-angle light.
    g.stick((x,y+.028,z),(x,y+.067,z),r*2.1,'glass_dark',n=24)
    circular_section(g,(x,y,z),r*1.11,r*.92,.079,24,'creamstone')
    circular_section(g,(x,y-.025,z),r*.964,r*.911,.033,24,'bronze')
    def polar(t,a,depth):
        return (x+r*t*cos(a),y+depth,z+r*t*sin(a))
    for i in range(10):
        a=i*tau/10+pi/2
        inner=[polar(t,a+v,-.009) for t,v in ((.17,0),(.36,-.156),(.53,-.137),
                                               (.622,0),(.53,.137),(.36,.156))]
        panel(g,inner,(0,-1,0),'glass' if i%2==0 else 'rose_ruby')
        outer=[polar(t,a+v,-.01) for t,v in ((.629,0),(.702,-.135),(.842,-.132),
                                               (.902,0),(.842,.132),(.702,.135))]
        panel(g,outer,(0,-1,0),'rose_ruby' if i%2==0 else 'glass')
        between=[polar(.47,a+.308,-.008),polar(.731,a+.163,-.008),
                 polar(.888,a+.293,-.008),polar(.734,a+.441,-.008)]
        panel(g,between,(0,-1,0),'rose_lapis')
        g.stick(polar(.182,a+.312,-.021),polar(.498,a+.312,-.023),.020,'ashlar',.013,n=4)
        g.stick(polar(.498,a+.312,-.023),polar(.898,a+.148,-.019),.012,'bronze',.009,n=4)
    g.stick((x,y-.030,z),(x,y+.019,z),r*.34,'glass',n=10)


def flyer(g,x,y,side):
    # The web meets the high nave through a sloping arch; the open underside
    # makes the thrust line and the detached outer pier legible from the yard.
    def pt(a,h): return (x+side*a,h)
    for k in range(5):
        a,b=k/5,(k+1)/5
        def lower(t): return .58+.50*t**.64
        polygon=[pt(.46-.43*a,lower(a)),pt(.46-.43*b,lower(b)),
                 pt(.46-.43*b,1.264-.428*(1-b)),pt(.46-.43*a,1.264-.428*(1-a))]
        g.front(polygon,y-.065,.13,'creamstone' if k%2==0 else 'ashlar')
    u=x+side*.456
    clipped(g,u,y,.086,.157,.207,.51,'ashlar',.016)
    clipped(g,u,y,.551,.181,.225,.091,'creamstone',.018)
    clipped(g,u,y,.616,.129,.167,.312,'ashlar',.012)
    g.pillar(u,y,.92,.105,.015,.215,'creamstone',4,pi/4)


def monastery(g):
    plot(g,3)
    plaza(g,-.25,-.87,1.01,.79,5,5)
    x,y=-.262,-.035
    front=-.925
    clipped(g,x,y,.081,1.224,1.85,.126,'mossstone')
    g.box(x,y,.19,1.15,1.76,1.005,'mortar')
    g.front([(x-.575,1.18),(x+.575,1.18),(x,1.88)],front+.008,1.76,'ashlar')
    for xx,yy,length,a in ((x,front,1.15,0),(x,.848,1.15,pi),(x+.575,y,1.76,pi/2),
                           (x-.575,y,1.76,-pi/2)):
        tiles=Joinery()
        masonry_face(tiles,length,1.01,8)
        place(g,tiles,xx,yy,.19,a)
    # Nave runs north/south; the steep lapped roof rises above the cloister.
    slate_nave_roof(g,x,y,1.205,1.276,1.90,.757)
    for side in (-1,1):
        wall=x+side*.576
        for by in (-.57,.047,.64):
            flyer(g,wall,by,side)
        for wy in (-.281,.347):
            w=Joinery()
            lancet(w,0,0,.458,.254,.627)
            place(g,w,wall+side*.028,wy,0,side*pi/2)
    # Recessed portal and the honour stair have distinct carved mouldings.
    for i in range(3):
        clipped(g,x,front-.271+i*.073,.08+i*.04,.77-i*.055,.148,.057,'ashlar',.018)
    doorway(g,x,front-.015,.215,.433,.600)
    opening(g,x,front-.108,.211,.235,.312,.299,.074,.087,True)
    rose(g,x,front-.084,1.243,.288)
    for s in (-1,1):
        clipped(g,x+s*.472,front+.007,.182,.111,.167,1.172,'creamstone',.014)
        g.pillar(x+s*.472,front+.006,1.333,.089,.004,.246,'creamstone',4,pi/4)
        crest_banner(g,x+s*.389,front-.075,.932,.107,.359)
    # A true open arcade returns toward a freestanding bell tower. Looking
    # beneath its arches shows through to the shaded cloister garth.
    clipped(g,1.053,-.24,.082,.313,1.52,.037,'mossstone',.041)
    plaza(g,.892,-1.071,.747,.486,4,3)
    for i in range(3):
        walk=Joinery()
        opening(walk,0,-.027,.115,.202,.288,.211,.051,.084,True)
        place(g,walk,1.056,-.72+.48*i,0,pi/2)
    g.box(1.044,-.235,.615,.187,1.445,.062,'ashlar')
    arcade_roof=Joinery()
    roof_panels(arcade_roof,0,0,.68,1.57,.343,.125,'slate')
    place(g,arcade_roof,1.045,-.23,0,pi/2)
    # A narrow physic garden occupies the strip of ground inside the cloister.
    for yy in (-.65,-.20):
        clipped(g,.797,yy,.084,.189,.369,.046,'ashlar',.019)
        g.box(.797,yy,.13,.156,.32,.016,'soil')
        for k in range(4):
            cx=.792+.023*sin(k*2.6);cy=yy+(k-1.5)*.069
            for j in range(4):
                a=k*1.47+j*tau/4
                pts=[(cx,cy,.146),(cx+.038*cos(a)-.012*sin(a),cy+.038*sin(a)+.012*cos(a),.184),
                     (cx+.071*cos(a),cy+.071*sin(a),.203+.016*cos(k+j)),
                     (cx+.035*cos(a)+.013*sin(a),cy+.035*sin(a)-.013*cos(a),.176)]
                g.solid(pts,[(0,1,2),(0,2,3)],'leaf' if j%2 else 'lichen')
    tx,ty=.895,.807
    clipped(g,tx,ty,.082,.714,.762,.178,'ashlar')
    clipped(g,tx,ty,.25,.604,.638,1.265,'mortar')
    for xx,yy,w,a in ((tx,ty-.319,.60,0),(tx+.302,ty,.638,pi/2),
                       (tx,ty+.319,.60,pi),(tx-.302,ty,.638,-pi/2)):
        mason=Joinery()
        masonry_face(mason,w,1.25,9)
        place(g,mason,xx,yy,.25,a)
    shield(g,tx,ty-.341,.764,.242,.282)
    clipped(g,tx,ty,1.441,.727,.751,.102,'creamstone')
    for s in (-1,1):
        for t in (-1,1):
            g.box(tx+s*.248,ty+t*.255,1.526,.112,.119,.532,'ashlar')
    for a in (0,pi/2,pi,3*pi/2):
        lancet_arch=Joinery()
        opening(lancet_arch,0,-.292,1.530,.191,.246,.202,.048,.062,True)
        place(g,lancet_arch,tx,ty,0,a)
    spun(g,tx,ty,[(1.582,.150),(1.618,.157),(1.658,.126),(1.791,.085),(1.822,.053)],
         12,['bronze','brass','bronze','brass'])
    g.stick((tx-.198,ty,1.877),(tx+.198,ty,1.877),.052,'oak')
    g.stick((tx,ty,1.81),(tx,ty,1.88),.029,'iron')
    clipped(g,tx,ty,2.001,.714,.735,.087,'creamstone')
    rings=[(2.067,.477),(2.183,.345),(2.244,.245),(2.476,.184),(2.965,.021)]
    spun(g,tx,ty,rings,8,['shale','slateblue','lead','slateblue'],pi/8)
    for i in range(8):
        a=i*tau/8+pi/8
        for (z0,r0),(z1,r1) in zip(rings,rings[1:]):
            g.stick((tx+r0*cos(a),ty+r0*sin(a),z0),(tx+r1*cos(a),ty+r1*sin(a),z1),
                    .018,'lead',end_width=.011)
    spun(g,tx,ty,[(2.953,.022),(2.985,.045),(3.024,.021)],8,['brass','bronze'])
    g.stick((tx,ty,3.014),(tx,ty,3.215),.028,'brass')
    g.stick((tx-.077,ty,3.143),(tx+.077,ty,3.143),.027,'brass')


RECIPES = {'market_west_europe_feudal':market,'monastery_west_europe_castle':monastery}


def build_mesh(name,recipe):
    reset_scene()
    g=Joinery()
    recipe(g)
    remove_buried_faces(g)
    paints=royal_palette()
    profiles=PROFILE.copy()
    for key,(color,profile) in PAINT.items():
        srgb=[int(color[i:i+2],16)/255 for i in (0,2,4)]
        pigment=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in srgb]
        paints[key]=(paints['stone'][0],(*pigment,1))
        profiles[key]=profile
    obj=g.object(name,paints,ao=True)
    emissive={}
    if recipe is monastery:
        for key,color in [('rose_ruby',(.89,.106,.038)),('rose_lapis',(.105,.41,.51))]:
            emissive[key]=make_pbr_material('MAT_STAINED_'+key.upper(),(*color,1),.42,
                                            emission_color=(*color,1),emission_strength=.73)
    finish_pbr(obj,[profiles[key] for key in g.materials],emissive_materials=emissive)
    return obj


if __name__=='__main__':
    directory,only=generator_args()
    for name,recipe in selected_assets(RECIPES.items(),only):
        build_mesh(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
