"""A royal mews with open box stalls, a ventilated slate roof and a tack court."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, fence, pennant
from common_utils import export_glb, reset_scene
from gen_courts import tile_base
from gen_wave3_yards import slate_roof
from generator_cli import generator_args, selected_assets
from hero_figures import COLORS
from hero_figures_mount import horse_head
from hero_royal import PROFILE, lamp
from pbr_craft import finish_pbr
from royal_masonry import clipped, crest_banner, masonry_face, place, royal_palette
from unit_mesh import UnitMesh


ID = 'stable_west_europe_feudal'


def resident(g, x, y, z, yaw, scale):
    # Use the same sculpt as the warhorse. The lower neck disappears behind the Dutch door.
    bust = UnitMesh('Resident mare')
    horse_head(bust.brush('Neck'))
    part = Joinery()
    part.verts = [v*scale for v in bust.vertices]
    part.faces = bust.faces
    part.materials = bust.face_materials
    place(g,part,x,y,z,yaw)


def half_door(g,x):
    for i in range(6):
        xx=x+(i-2.5)*.101
        g.box(xx,-.014,.177,.097,.059,.342+.005*cos(i*2),'oak' if i%3 else 'wood')
    for z in (.203,.482):
        g.box(x,-.050,z,.640,.035,.044,'wood')
    g.stick((x-.27,-.074,.228),(x+.27,-.074,.503),.043,'sap')
    for z in (.218,.479):
        g.box(x-.225,-.079,z,.174,.014,.022,'iron')
        for dx in (-.29,-.236,-.166):
            g.stick((x+dx,-.084,z+.011),(x+dx,-.095,z+.011),.017,'brass',n=7)
    g.stick((x+.232,-.083,.433),(x+.290,-.083,.435),.016,'brass')


def tack_saddle(g,x,y,z):
    # A red saddlecloth hangs over a timber trestle. Cantle, pommel and stirrup
    # are separate silhouettes so the tack can be read across the yard.
    for dx in (-.100,.100):
        g.stick((x+dx,y-.09,z-.38),(x+dx,y+.015,z-.065),.045,'wood')
        g.stick((x+dx,y+.130,z-.38),(x+dx,y+.015,z-.065),.045,'wood')
    g.box(x,y+.015,z-.089,.365,.080,.053,'oak')
    for i in range(4):
        a,b=(i-2)*.081,(i-1)*.081
        run=[(-.131,-.212),(-.123,-.081),(-.067,-.029),(.019,-.022),(.128,-.070)]
        for (v,h),(vv,hh) in zip(run,run[1:]):
            g.solid([(x+u,y+r,z+l+.009*cos(i)) for u,r,l in
                     ((a,v,h),(b,v,h),(b,vv,hh),(a,vv,hh))],[(0,1,2,3)],
                    'linen' if i==0 else 'oxblood')
    loops=[]
    for xx,ww,zz in ((-.158,.079,.058),(-.130,.098,.061),(-.084,.086,.012),
                      (.036,.079,.004),(.101,.077,.016),(.143,.059,.056)):
        loops.append([(x+xx,y+q*ww,z+zz+h) for q,h in
                      ((-1,-.020),(-.70,.005),(0,.021),(.77,.010),(1,-.020),(0,-.032))])
    g.rings(loops,'hide')
    for dx in (-.059,-.018):
        g.stick((x+dx,y-.061,z-.005),(x+dx+.014,y-.137,z-.154),.015,'welt')
    xx=x-.023
    rim=[(xx-.032,y-.141,z-.18),(xx-.018,y-.145,z-.143),
         (xx+.010,y-.145,z-.143),(xx+.032,y-.141,z-.18)]
    for a,b in zip(rim,rim[1:]+rim[:1]):
        g.stick(a,b,.012,'metal',n=5)


def stall_block(g):
    # A continuous blacksmith-fitted half door in each of three clear stall openings.
    centers=(-.787,0,.787)
    for bay,x in enumerate(centers):
        half_door(g,x)
        g.box(x,.494,.096,.692,.911,.039,'strawshade')
        for side in (-1,1):
            post=x+side*.358
            for row in range(4):
                clipped(g,post,.006,.105+row*.075,.108,.168,.074,
                        ('mossstone','ashlar','creamstone','ashlar')[row],.012)
            g.stick((post,.006,.404),(post,.006,1.093),.087,'oak')
            # Curved knee braces are cut in one solid, flat-faced with a concave soffit.
            knee=[(post,1.074),(post-side*.243,1.074),(post-side*.210,1.021),
                  (post-side*.123,.967),(post-side*.069,.904),(post,.819)]
            g.front(knee,-.057,.105,'wood')
            for z in (.819,1.023):
                g.stick((post,-.056,z),(post,-.071,z),.021,'iron',n=8)
        if bay!=1:
            resident(g,x+.017,.275,.118, -.32 if bay==2 else .34,1.055)
        else:
            hay(g,x,.274,.359,.441,.31,.230,.045)
    g.box(0,1.078,.094,2.36,.117,1.387,'plaster')
    for xx in (-1.175,1.175):
        side=1 if xx>0 else -1
        g.box(xx,.537,.095,.105,1.166,1.345,'plaster')
        g.rings([[(xx+offset,-.037,1.421),(xx+offset,1.118,1.421),(xx+offset,.541,1.984)]
                 for offset in (-.052,.052)],'plaster')
        facing=Joinery()
        masonry_face(facing,1.175,.382,4)
        place(g,facing,xx+side*.055,.541,.096,side*pi/2)
        for yy in (-.02,.532,1.093):
            g.box(xx+side*.043,yy,.449,.071,.073,.985,'wood')
        for yy in (.018,.559):
            g.stick((xx+side*.056,yy,.485),(xx+side*.056,yy+.488,1.015),.059,'oak')
            g.stick((xx+side*.060,yy+.488,.487),(xx+side*.060,yy,1.013),.058,'wood')
        for level in (.442,1.018,1.390):
            g.box(xx+side*.042,.534,level,.079,1.173,.072,'wood')
        g.stick((xx+side*.063,.541,1.419),(xx+side*.063,.541,1.979),.069,'wood')
    rear=Joinery()
    masonry_face(rear,2.40,.378,4)
    place(g,rear,0,1.146,.096,pi)
    for yy in (-.005,1.087):
        g.box(0,yy,1.078,2.416,.102,.355,'plaster')
        for level in (1.046,1.385):
            g.box(0,yy,level,2.456,.148,.086,'wood')
        for x in centers:
            for side in (-1,1):
                g.stick((x,yy-.065,1.097),(x+side*.355,yy-.065,1.405),.056,'oak')
                g.stick((x+side*.355,yy+.066,1.102),(x,yy+.066,1.401),.052,'oak')
            g.box(x+.357,yy,1.083,.070,.15,.332,'wood')
    for x in (-1.125,-.394,.394,1.125):
        g.box(x,.563,.103,.061,1.025,.444,'oak')
        g.box(x,.563,.528,.075,1.043,.047,'sap')
    slate_roof(g,0,.54,1.441,2.541,1.349,.564)
    lamp(g,-.396,-.117,.854)
    crest_banner(g,1.020,-.128,1.390,.210,.335)
    tack_saddle(g,.924,-.389,.501)


def lantern_roof(g):
    # Louvered ridge monitor, capped by a weather vane cut in the shape of a running horse.
    cx,cy=.474,.531
    clipped(g,cx,cy,1.569,.429,.323,.075,'wood',.027)
    g.box(cx,cy,1.624,.344,.246,.233,'dusk')
    for xx in (cx-.167,cx+.167):
        for yy in (cy-.130,cy+.130):
            g.box(xx,yy,1.625,.040,.036,.239,'oak')
    for z in (1.684,1.746,1.811):
        for dy in (-.135,.135):
            g.box(cx,cy+dy,z,.325,.035,.028,'sap')
        for dx in (-.177,.177):
            g.box(cx+dx,cy,z,.036,.245,.028,'sap')
    g.rings([[(cx+u*r,cy+v*r*.82,z) for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
             for r,z in ((.238,1.861),(.238,1.887),(.160,1.919),(.031,2.079))],
            ['wood']+['lead']*4+['shale']*4+['slateblue']*4+['brass'])
    g.stick((cx,cy,2.067),(cx,cy,2.335),.019,'brass',n=6)
    g.stick((cx-.158,cy,2.170),(cx+.168,cy,2.170),.015,'brass',n=5)
    profile=[(-.141,.029),(-.104,.071),(-.081,.054),(-.020,.069),(.024,.113),
             (.039,.161),(.058,.140),(.065,.160),(.081,.129),(.131,.108),
             (.124,.082),(.080,.087),(.056,.043),(.084,.010),(.115,.004),
             (.081,-.004),(.040,.021),(.035,.002),(.055,-.027),(.032,-.021),
             (.012,.008),(-.044,.010),(-.093,-.025),(-.118,-.021),(-.071,.024),
             (-.078,.045),(-.108,.042),(-.135,.015)]
    g.front([(cx+x,2.218+z) for x,z in profile],cy-.009,.020,'brass')


def hay(g,x,y,z,w,d,h,yaw):
    part=Joinery()
    profile=[(-.49,.22),(-.41,.03),(-.19,0),(.36,.02),(.50,.22),(.47,.77),
             (.33,.96),(-.20,1),(-.43,.88),(-.50,.61)]
    loops=[]
    for i,u in enumerate((-.50,-.44,-.255,-.12,.11,.26,.42,.50)):
        factor=(.90,1,.94,1.03,1.03,.94,1,.88)[i]
        loops.append([(u*w,q*d*factor,(t-.5)*h*factor+.5*h+.009*sin(i+3*t))
                      for q,t in profile])
    shades=['straw']+['straw' if (i+j)%5 else 'wheat' for i in range(7)
                      for j in range(len(profile))]+['wheat']
    part.rings(loops,shades)
    for i in (2,5):
        rope=[(u,v*1.013,(zz-h*.5)*1.018+h*.5) for u,v,zz in loops[i]]
        for a,b in zip(rope,rope[1:]+rope[:1]):
            part.stick(a,b,.012,'cord',n=4)
    place(g,part,x,y,z,yaw)


def trough(g,x,y):
    # Hollow octagonal stone basin with a separate recessed pool and ripple under the pump.
    outline=[(-.45,-.50),(.40,-.50),(.5,-.30),(.5,.31),(.40,.50),(-.40,.5),(-.50,.30),(-.50,-.32)]
    loops=[[(x+u*.661*s,y+v*.324*s,z) for u,v in outline]
           for s,z in ((.83,.125),(1,.297),(1.01,.317),(.825,.318),(.80,.244))]
    g.rings(loops,['ashlar']+['mossstone']*8+['ashlar']*8+['creamstone']*8+['dusk']*8+['water'])
    for xx in (x-.215,x+.215):
        g.box(xx,y,.089,.086,.271,.070,'ashlar')
    yy=y+.156
    g.stick((x-.18,yy,.23),(x-.18,yy,.527),.039,'bronze',n=7)
    g.stick((x-.18,yy,.514),(x-.18,y+.013,.492),.036,'bronze',n=7)
    for r in (.052,.077):
        arc=[(x-.18+r*cos(t*.53),y+.012+r*.68*sin(t*.53),.248) for t in range(8)]
        for a,b in zip(arc,arc[1:]):
            g.stick(a,b,.004,'foam',n=3)


def build():
    reset_scene()
    g=Joinery()
    tile_base(g,3,'path','soil')
    # Dressed perimeter kerb and a fan of pavers at the stable door.
    for side in (-1,1):
        for i in range(16):
            u=(i-7.5)*.163
            clipped(g,u,side*1.313,.057,.159,.116,.064,'mossstone' if i%4 else 'ashlar',.012)
            clipped(g,side*1.314,u,.057,.114,.158,.064,'ashlar' if i%3 else 'mossstone',.012)
    # The path bends into the stalls; a grassy strip is reserved for pasturing.
    g.horizontal([(.543,-.331),(1.352,-.451),(1.331,1.307),(.655,1.323)],.090,.007,'grass')
    for row in range(4):
        for col in range(3):
            x=-.34+col*.256-.050*row+.026*cos(col+row)
            y=-1.23+row*.258+.024*sin(col*3+row)
            w=.178+.03*sin(col+row)
            g.horizontal([(x-w/2,y-.053),(x+.04,y-.074),(x+w/2,y-.022),
                          (x+.073,y+.055),(x-.060,y+.067)],.092,.012,'mossstone' if col==0 else 'ashlar')
    stall_block(g)
    monitor=Joinery()
    lantern_roof(monitor)
    place(g,monitor,-.474,.009,.423)
    for x,y,z,w,angle in ((-1.01,-.777,.087,.55,-.05),(-1.02,-1.048,.087,.56,.035),
                          (-.99,-.910,.351,.50,.08)):
        hay(g,x,y,z,w,.279,.273,angle)
    trough(g,.787,-.786)
    fence(g,(1.254,.874),(1.254,-.991),5,.416)
    fence(g,(1.254,-1.162),(.754,-1.162),2,.383)
    pennant(g,1.13,-.302,.092,1.02,.226)
    # A tether rail below the tack-room lantern.
    for xx in (.554,1.055):
        g.stick((xx,-.443,.095),(xx,-.443,.530),.054,'wood',n=6)
    g.stick((.528,-.443,.495),(1.082,-.443,.495),.051,'oak',n=6)
    materials=royal_palette()
    profiles=dict(PROFILE)
    colors={k:v for k,v in COLORS.items() if k in g.materials}
    colors.update(water=('557e7b','armour'),foam=('a2c3b1','stone'),cord=('b49b72','rope'))
    for name,(hexcode,surface) in colors.items():
        srgb=[int(hexcode[i:i+2],16)/255 for i in (0,2,4)]
        linear=[c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4 for c in srgb]
        materials[name]=(materials['stone'][0],(*linear,1))
        profiles[name]=surface
    model=g.object(ID,materials,ao=True)
    finish_pbr(model,[profiles[k] for k in g.materials],texture_size=1024)
    return model


if __name__=='__main__':
    directory,only=generator_args()
    for name in selected_assets([ID],only,key=str):
        build()
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
