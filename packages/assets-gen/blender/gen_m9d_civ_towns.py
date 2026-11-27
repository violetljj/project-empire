"""Build the western age progression and six regional civic/domestic pairs."""
from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from mathutils import Vector
from building_craft import palette
from common_utils import add_socket, export_glb, make_pbr_material, reset_scene
from gen_courts import paintbox
from gen_guilds import GuildGeometry, guild_palette
from gen_wave6_civ_houses import DYES, PROFILES
from gen_wave6_royal_ages import COLORS, SURFACE
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
import m9d_civ_helpers as regional


# WESTERN AGE RECIPES
import building_craft as timber
import gen_royal as civic
import royal_masonry as mason
from gen_wave6_royal_ages import bonded_drum, palace_column, stairs as west_stairs
from hero_royal import lamp as west_lamp
from landmark6_carving import hoop as west_hoop, turn as west_turn


def west_chimney(g, x, y, base, top):
    g.box(x,y,base,.22,.24,top-base-.085,"mortar")
    for i in range(4):
        g.box(x,y,base+(top-base-.09)*i/4,.229,.246,.052,"ashlar")
    g.box(x,y,top-.088,.287,.31,.083,"creamstone")
    g.box(x,y,top-.005,.14,.16,.01,"dusk")
    return x,y,top+.008


def west_dark(g):
    y, fy, by = .33,-.82,1.48
    g.box(0,y,.082,2.16,2.31,.96,"wood")
    for i in range(7):
        z=.19+i*.134
        for sign in (-1,1):
            g.stick((sign*1.05,fy-.055,z),(sign*1.05,by+.055,z),.153,("sap","oak","wood")[i%3],n=8)
            g.stick((-1.115,y+sign*1.15,z),(1.115,y+sign*1.15,z),.151,"oak",n=8)
    for x in (-1.08,1.08):
        for yy in (fy,y,by):
            g.stick((x,yy,.085),(x,yy,1.14),.144,"wood",n=6)
    g.front([(-1.12,1),(1.12,1),(0,1.90)],fy,2.30,"oak")
    timber.roof(g,0,y,1.00,2.56,2.66,.97,"thatch")
    # Slender, staggered rushes run across the stepped sheaves into the loose eaves.
    for sign in (-1,1):
        for row in range(6):
            for j in range(46):
                yy=y-1.31+j*.0573+.012*sin(3*j+row)
                u=(row+.13+.09*sin(j*3.4+row))/6
                v=u+.130+.025*sin(row+2*j)
                pts=[(sign*u*1.30,yy,2.015-u*.97),
                     (sign*v*1.30,yy+.009,2.025-v*.97),
                     (sign*v*1.30,yy+.023,2.018-v*.97)]
                g.solid(pts,[(0,1,2) if sign==1 else (2,1,0)],("wheat","rush","straw")[j%3])
        for j in range(53):
            yy=y-1.31+j*.0505
            g.stick((sign*1.13,yy,1.16),(sign*(1.30+.009*(j%5)),yy+.012*(j%3-1),.969-.014*(j%4)),
                    .033,("rush","straw","wheat")[j%3],end_width=.013,n=3)
        for yy in (-1.009,1.65):
            g.stick((sign*1.24,yy,1.01),(-sign*.197,yy,2.13),.107,"wood")
        for yy in (-.71,-.16,.43,.96,1.4):
            g.stick((sign*.245,yy,1.815),(0,yy,2.005),.033,"rush")
    timber.doorway(g,0,fy-.045,.11,.88,1.25)
    for side in (-1,1):
        path=[(.56,.10),(.53,.88),(.38,1.23),(.185,1.47),(0,1.57)]
        for (a,z),(b,h) in zip(path,path[1:]):
            g.stick((side*a,-.954,z),(side*b,-.954,h),.10,"sap",end_width=.087,n=6)
        x=side*.51
        for j in range(6):
            g.stick((x-.029,-1.005,.24+j*.10),(x+.029,-1.005,.30+j*.10),.014,"wheat")
    civic.well(g,1.27,-1.31)
    for i in range(6):
        x=-1.22+(i%3)*.128
        g.stick((x,-1.18,.158+(i//3)*.13),(x,-.82,.158+(i//3)*.13),.143,"sap",n=8)
    for s in (-1,1):
        for j in range(7):
            yy=-1.58+j*.52
            g.pillar(s*1.71,yy,.08,.041,.031,.40,"oak",7)
        for row in range(4):
            pts=[(s*(1.71+(-1)**j*.032),-1.58+j*.26,.134+.064*row+.012*(j%2)) for j in range(13)]
            for a,b in zip(pts,pts[1:]): g.stick(a,b,.035,"sap" if row%2 else "rush",n=5)
        for level in (.19,.37):
            g.stick((s*.72,-1.60,level),(s*1.72,-1.60,level),.055,"oak")
        g.pillar(s*.72,-1.60,.08,.051,.038,.38,"sap",6)
    g.stick((.79,-1.11,.08),(.79,-1.11,1.32),.059,"wood")
    mason.crest_banner(g,.79,-1.11,1.28,.36,.57)
    fire=west_chimney(g,-.41,.99,1.54,1.96)
    return dict(rally=(0,-1.58,.08),muzzle=(0,-.985,1.44),fire=fire)


def west_dormer(g,x,fy,z,w,h,rise,kind):
    g.box(x,fy+.18,z,w,.36,h,"plaster" if kind=="tile" else "ashlar")
    g.front([(x-w/2,z+h),(x+w/2,z+h),(x,z+h+rise)],fy,.40,"plaster" if kind=="tile" else "ashlar")
    tile="red" if kind=="tile" else "slateblue"
    for s in (-1,1):
        g.front([(x,z+h+rise+.038),(x+s*w*.61,z+h),(x+s*w*.61,z+h-.044),(x,z+h+rise-.008)],fy-.045,.45,tile)
        g.stick((x+s*w*.60,fy-.055,z+h),(x,fy-.055,z+h+rise+.025),.039,"sap" if kind=="tile" else "creamstone")
    mason.lancet(g,x,fy-.026,z+.026,w*.65,h*.91)


def west_feudal(g):
    fy=-.48
    mason.clipped(g,0,.48,.084,2.84,1.96,.71,"ashlar")
    g.box(0,.48,.77,2.94,2.00,.74,"plaster")
    for z in (.77,1.44):
        g.box(0,.48,z,3.0,2.053,.083,"wood")
    for yy in (-.546,1.505):
        for x in (-1.40,-.94,-.47,0,.47,.94,1.40):
            g.box(x,yy,.81,.071,.07,.67,"wood")
        for i in range(6):
            x=-1.40+i*.468
            g.stick((x+.039,yy,.85),(x+.425,yy,1.43),.050,"oak")
        for x in (-.94,-.47,.47,.94): timber.window(g,x,yy-.041,.992,.28,.37)
    for s in (-1,1):
        for yy in (-.04,.58,1.12):
            g.box(s*1.478,yy,.80,.075,.07,.66,"wood")
            g.stick((s*1.48,yy-.24,.85),(s*1.48,yy+.21,1.42),.053,"oak")
    mason.roof_panels(g,0,.48,1.48,3.20,2.22,.80,"tile")
    for x in (-.98,.98):
        west_dormer(g,x,-.373,1.59,.31,.255,.167,"tile")
    west_dormer(g,0,-.672,1.39,.92,.49,.55,"tile")
    for s in (-1,1):
        g.stick((0,-.696,2.375),(s*.40,-.696,1.90),.068,"oak")
        g.stick((0,-.696,2.32),(0,-.696,1.90),.062,"wood")
    timber.doorway(g,0,fy-.014,.19,.57,.65)
    for x in (-.60,0,.60):
        mason.opening(g,x,-1.23,.193,.229,.397,.233,.077,.24)
    mason.clipped(g,0,-.87,.86,1.94,.84,.085,"creamstone")
    mason.roof_panels(g,0,-.88,.938,1.98,.87,.24,"tile")
    west_stairs(g,0,-1.57,1.74,3,.105,.040)
    for x in (-1.18,.87): mason.crest_banner(g,x,-1.20,.99,.30,.55)
    bx,by=1.28,-.90
    mason.clipped(g,bx,by,.086,.68,.75,1.14,"ashlar")
    mason.clipped(g,bx,by,1.16,.73,.80,.11,"creamstone")
    civic.wooden_belfry(g,bx,by,1.255,.84,.91,"tile")
    g.stick((bx,by,1.844),(bx,by,2.027),.048,"iron",n=6)
    for s in (-1,1):
        g.stick((bx+s*.314,by-.33,.24),(bx+s*.224,by-.33,1.131),.093,"creamstone")
    g.pillar(bx,by,2.48,.080,.013,.178,"brass",7)
    mason.crest_banner(g,bx,by-.394,1.18,.40,.68)
    fire=west_chimney(g,-.92,.81,1.93,2.49)
    return dict(rally=(0,-1.58,.08),muzzle=(bx,by-.31,1.74),fire=fire)


def west_castle(g):
    mason.clipped(g,0,.47,.085,2.76,2.30,1.66,"ashlar")
    for z in (.17,.89,1.57):
        mason.clipped(g,0,.47,z,2.84,2.36,.081,"creamstone")
    mason.roof_panels(g,0,.67,1.74,2.96,2.12,1.05,"slate")
    g.box(0,-.574,1.01,2.68,.63,.65,"ashlar")
    mason.roof_panels(g,0,-.48,1.66,2.91,1.27,.76,"slate")
    for x in (-.76,0,.76):
        west_dormer(g,x,-.904,1.838,.355,.24,.267,"slate")
    for x in (-1.00,-.50,0,.50,1.00):
        mason.lancet(g,x,-.917,1.069,.385,.555)
        g.box(x,-.932,1.381,.245,.025,.026,"bronze")
    timber.doorway(g,0,-.70,.166,.53,.74)
    for i in range(5):
        x=(i-2)*.513
        mason.opening(g,x,-1.21,.169,.202,.42,.297,.063,.25,True)
    mason.clipped(g,0,-1.024,.949,2.75,.49,.084,"creamstone")
    for x in (-.75,0,.75): mason.crest_banner(g,x,-1.26,1.046,.269,.416)
    west_stairs(g,0,-1.60,1.73,3,.114,.037)
    for s in (-1,1):
        tx,ty=s*1.388,-.901
        mason.turret(g,tx,ty,.087,.354,2.126)
        bonded_drum(g,tx,ty,.21,.359,1.44,6,13)
        mason.crest_banner(g,tx,ty-.371,1.731,.267,.492)
        civic.square_flag(g,tx-.070,ty,2.277,.401,.353)
        for yy in (-.12,.57,1.27):
            x=s*1.335
            g.stick((x+s*.226,yy,.13),(x+s*.035,yy,1.58),.169,"ashlar",end_width=.103)
            g.box(x+s*.137,yy,.085,.243,.249,.172,"creamstone")
            part=timber.Joinery()
            mason.lancet(part,0,0,.63,.293,.736)
            mason.place(g,part,x+s*.065,yy+.205,0,s*pi/2)
    for x in (-1.0,-.50,0,.50,1.0): 
        part=timber.Joinery()
        mason.lancet(part,0,0,.81,.36,.66)
        mason.place(g,part,x,1.634,0,pi)
    fire=west_chimney(g,.82,.79,2.34,2.76)
    return dict(rally=(0,-1.66,.08),muzzle=(1.388,-1.24,2.225),fire=fire)


def west_rose(g,y,z,radius):
    p=lambda u,v,r: (r*cos(u),v,z+r*sin(u))
    for i in range(12):
        a=tau*i/12
        petal=[p(a,y,.025),p(a-.232,y,radius*.62),p(a-.167,y,radius*.88),
               p(a,y,radius*.975),p(a+.167,y,radius*.88),p(a+.232,y,radius*.62)]
        g.front([(x,h) for x,_,h in petal],y,.038,("glass","sapphire","ruby")[i%3])
        g.stick(p(a+.251,y-.012,radius*.25),p(a+.251,y-.012,radius*.99),.016,"brass",n=4)
    for r in (radius,radius*.287):
        west_hoop(g,(0,y-.015,z),(1,0,0),(0,0,1),r,.018,"pale_gold",24)


def west_fanlight(g,x,y,z,w,h):
    mason.lancet(g,x,y,z,w,h)
    # The jewel-coloured lights each sit in their own leaded panel.
    for s in (-1,1):
        g.front([(x+s*w*.041,z+h*.14),(x+s*w*.289,z+h*.14),(x+s*w*.289,z+h*.60),
                 (x+s*w*.198,z+h*.756),(x+s*w*.041,z+h*.613)],y-.024,.010,"sapphire")
        g.front([(x+s*w*.178,z+h*.774),(x,z+h*.909),(x,z+h*.639)],y-.025,.010,"ruby")
    g.box(x,y-.036,z+h*.44,w*.57,.015,.019,"gilt_enamel")


def west_imperial(g):
    mason.clipped(g,0,.315,.084,3.54,2.56,.22,"ashlar")
    for s in (-1,1):
        wx=s*1.226
        g.box(wx,.352,.28,.993,2.40,1.13,"limestone")
        for level in (.72,1.375):
            mason.clipped(g,wx,.352,level,1.082,2.486,.077,"creamstone")
        mason.roof_panels(g,wx,.38,1.45,1.095,2.52,.365,"tile")
        for xx in (wx-.231,wx+.231):
            mason.opening(g,xx,-1.02,.282,.162,.253,.175,.059,.178)
            west_fanlight(g,xx,-.866,.858,.345,.447)
        for yy in (-.491,.135,.761,1.34):
            part=timber.Joinery()
            west_fanlight(part,0,0,.855,.34,.468)
            mason.opening(part,0,-.05,.324,.155,.202,.168,.06,.072)
            mason.place(g,part,s*1.738,yy,0,s*pi/2)
        for yy in (-.86,1.6):
            west_turn(g,wx+s*.49,yy,[(1.44,.055),(1.53,.046),(1.57,.065),(1.72,.014)],"brass",7)
        rear=timber.Joinery()
        for dx in (-.235,.235):
            west_fanlight(rear,dx,0,.861,.315,.429)
            mason.opening(rear,dx,-.052,.307,.151,.209,.137,.047,.055)
        mason.place(g,rear,wx,1.564,0,pi)
    mason.clipped(g,0,.31,.257,1.76,2.27,1.59,"creamstone")
    for level,w in ((1.80,1.88),(1.89,1.82)):
        mason.clipped(g,0,.31,level,w,2.24,.11,"limestone")
    rear=timber.Joinery()
    for x in (-.58,0,.58):
        west_fanlight(rear,x,0,.695,.382,.785)
        mason.opening(rear,x,-.034,.334,.196,.783,.397,.046,.059)
    for x in (-.845,-.289,.289,.845):
        rear.box(x,-.032,.316,.073,.115,1.41,"creamstone")
        rear.box(x,-.042,1.667,.124,.131,.105,"gilt_enamel")
    mason.place(g,rear,0,1.456,0,pi)
    # A tall drum carries a ribbed hemisphere. The open lantern catches the skyline.
    west_turn(g,0,.44,[(1.94,.90),(2.01,.934),(2.06,.851),(2.31,.851),(2.37,.910)],
              ("limestone","creamstone","ashlar"),24)
    for i in range(16):
        a=tau*i/16
        g.pillar(.855*cos(a),.44+.855*sin(a),2.04,.035,.030,.269,"pale_gold",6)
    dome=[(2.35,.900),(2.42,.927),(2.58,.898),(2.764,.822),(2.91,.716),(3.044,.558),(3.14,.382),(3.196,.180)]
    west_turn(g,0,.44,dome,("gilt_enamel",)*7+("pale_gold",),32,0)
    for i in range(16):
        a=tau*i/16
        chain=[((r+.009)*cos(a),.44+(r+.009)*sin(a),z+.01) for z,r in dome]
        for p,q in zip(chain,chain[1:]): g.stick(p,q,.029,"pale_gold",n=4)
    west_turn(g,0,.44,[(3.17,.188),(3.214,.198),(3.247,.157)],"pale_gold",12)
    for i in range(8):
        a=tau*i/8
        g.pillar(.140*cos(a),.44+.140*sin(a),3.24,.017,.015,.15,"brass",5)
    west_turn(g,0,.44,[(3.388,.176),(3.429,.160),(3.499,.097),(3.533,.029),(3.61,.009)],"gold",16)
    for x in (-.68,-.44,.44,.68):
        palace_column(g,x,-1.208,.277,1.47)
    mason.clipped(g,0,-1.038,1.73,1.78,.607,.15,"creamstone")
    for i in range(13):
        g.box((i-6)*.133,-1.351,1.781,.045,.035,.071,"gilt_enamel")
    for s in (-1,1):
        g.stick((s*.908,-1.359,1.884),(0,-1.359,2.405),.081,"creamstone")
        for j in range(4):
            u,v=j/4,(j+1)/4
            g.front([(s*.91*u,2.43-u*.525),(s*.91*v,2.443-v*.525),
                     (s*.91*v,2.415-v*.525),(s*.91*u,2.401-u*.525)],-1.346,.66,"tile" if j%2 else "red")
    g.front([(-.894,1.88),(.894,1.88),(0,2.391)],-1.332,.583,"limestone")
    west_rose(g,-1.346,2.057,.152)
    west_rose(g,-.844,1.365,.303)
    timber.doorway(g,0,-.839,.312,.598,.714)
    west_stairs(g,0,-1.70,1.89,5,.097,.044)
    for s in (-1,1):
        mason.crest_banner(g,s*.834,-1.287,1.697,.206,.755)
        west_lamp(g,s*.735,-1.345,.515)
    fire=west_chimney(g,-.837,1.07,1.84,2.18)
    return dict(rally=(0,-1.75,.08),muzzle=(0,-1.35,1.892),fire=fire)


def western_town(g, age):
    return {"dark":west_dark,"feudal":west_feudal,"castle":west_castle,"imperial":west_imperial}[age](g)


# EASTERN SETTLEMENT RECIPES
from building_craft import Joinery
from gen_courts import bracket, hip_roof, lantern, shrub, silk, stone_lamp, terrace, tube, vase
from gen_guilds import panel, wheel
from gen_steppe import radial, ribbon, wool_tent
from gen_wave5_eastern import ceremonial_screen, horn
from royal_masonry import place, spun


def woven_runner(g, width, front, back, low, high, repeats):
    """The diamonds follow the pitch of the ramp, each inset into its woven field."""
    def at(u, v, lift=0):
        return (u*width, front+(back-front)*v, low+(high-low)*v+lift)
    def weave(coords, dye, lift):
        panel(g, [at(u,v,lift) for u,v in coords], (0,-.5,1), dye)
    for half, dye, dz in ((.5,'wine',0),(.456,'brass',.003),(.429,'team',.006)):
        weave([(-half,0),(half,0),(half,1),(-half,1)], dye,dz)
    for i in range(repeats):
        v=(i+.5)/repeats
        for w,h,tag,dz in ((.35,.43,'bone',.009),(.27,.32,'madder',.012),(.13,.17,'brass',.015)):
            weave([(-w,v),(0,v-h/repeats),(w,v),(0,v+h/repeats)],tag,dz)


def horsehair_standard(g,x,y,z,h):
    """A gilt crescent and a white, split horsehair skirt under the silk sleeve."""
    top=z+h
    g.stick((x,y,z),(x,y,top),.065,'mahogany',.043,n=8)
    for side in (-1,1):
        horn(g,x,y,top,side,.61,'iron')
    spun(g,x,y,[(top-.26,.045),(top-.19,.09),(top-.135,.063),(top-.105,.080),
                (top-.07,.054),(top-.035,.069),(top,.045)],10,
         ['brass','gilt','madder','brass','saffron','brass'])
    for k in range(7):
        a=tau*k/7
        radius=.113
        g.rings([[(x+radius*f*cos(a)+r*cos(i*tau/6),y+radius*f*sin(a)+r*sin(i*tau/6),
                   top-d) for i in range(6)] for d,f,r in
                 ((.28,.2,.043),(.42,.56,.057),(.64,.85,.055),(.92+.085*cos(3*a),1.23,.009))],
                'bone' if k%2 else 'felt')
    silk(g,x,y-.069,top-.25,.245,.47)


def ger_settlement(g,house):
    cy,r=(.10,.745) if house else (.21,1.28)
    floor=.077 if house else .813
    tent=Joinery()
    wool_tent(tent,0,0,r,royal=not house)
    place(g,tent,0,cy,floor-.094)
    wall_h=r*(.88 if house else .77)
    g.pillar(0,cy,floor-.002,r*1.003,r*.997,.047,'seam',32)
    crown=floor+wall_h*1.72
    fy=cy-r*.984
    if house:
        # Smoke-blackened open crown, extra curved rafters and a rolled indigo front awning.
        for k in range(4):
            a=k*pi/4
            g.stick(radial(0,cy,a,r*.154,crown+.001),radial(0,cy,a+pi,r*.154,crown+.001),
                    .017,'oak',n=5)
        header=floor+wall_h*.94
        g.stick((-.266,fy-.068,header),(.266,fy-.068,header),.102,'team',n=10)
        for x in (-.239,-.187,.187,.239):
            g.stick((x-.010,fy-.068,header),(x+.010,fy-.068,header),.106,'brass',n=10)
        for i in (-1,1):
            for k in range(3):
                g.box(i*(.044+k*.040),fy-.069,floor+.32,.012,.018,.18,'mahogany')
            for k in range(3):
                g.box(i*.085,fy-.079,floor+.33+k*.063,.15,.010,.013,'mahogany')
        for k in range(8):
            a=tau*(k+.55)/8
            p=radial(0,cy,a,r*.94,floor+wall_h*1.08)
            q=radial(0,cy,a,r*1.11,.080)
            g.stick(p,q,.013,'cord',n=5)
            spun(g,q[0],q[1],[(.066,.051),(.095,.072),(.127,.049),(.137,.022)],6,
                 ['basalt','stone','lightstone'],a)
        woven_runner(g,.43,-.885,fy-.065,.080,.103,1)
        return dict(fire=(0,cy,crown))

    # Two timber axles carry the wagon under a planked deck and a continuous carved fascia.
    for along in (-.93,1.26):
        g.stick((-1.63,along,.438),(1.63,along,.438),.146,'mahogany',n=8)
        for side in (-1,1):
            wheel(g,side*1.62,along,.437,.366,n=18)
    for side in (-1,1):
        g.box(side*1.16,.20,.37,.20,2.88,.27,'wood')
        g.box(side*1.50,.20,.61,.16,2.99,.16,'mahogany')
    for i in range(16):
        g.box(0,-1.23+i*.1915,.723,3.14,.188,.089,'oak' if i%3 else 'sap')
    for y in (-1.28,1.68):
        g.box(0,y,.643,3.16,.105,.142,'wood')
        for x in (-1.50,-1.03,-.52,0,.52,1.03,1.50):
            g.box(x,y+(.059 if y>0 else -.059),.672,.060,.020,.082,'brass')
    for side in (-1,1):
        xx=side*1.48
        for y in (-1.20,-.55,.20,.91,1.61):
            g.pillar(xx,y,.805,.051,.047,.31,'wood',8)
            g.pillar(xx,y,1.102,.062,.037,.047,'brass',8)
        for z in (.91,1.062):
            g.stick((xx,-1.20,z),(xx,1.61,z),.052,'oak',n=6)
            g.stick((side*.50,-1.20,z),(xx,-1.20,z),.052,'oak',n=6)
        horsehair_standard(g,side*1.17,-1.12,.813,1.83)
        g.stick((side*.511,-1.875,.103),(side*.511,fy-.033,.804),.093,'oak')
    for i in range(8):
        t=i/7
        g.box(0,-1.816+t*(fy+1.76),.083,1.00,.102,.063+t*.596,'oak' if i%2 else 'wood')
    g.rings([[(x,-1.88,.123),(x,fy-.012,.789),(x,fy-.012,.835),(x,-1.88,.169)]
             for x in (-.319,.319)],'wood')
    woven_runner(g,.61,-1.88,fy-.012,.170,.836,4)
    # Larger flanking doors open out against the felt with inlaid floral lozenges.
    for s in (-1,1):
        dx=s*.282
        g.bevel_box(dx,fy-.116,floor+.028,.118,.066,.80,'brass',.01)
        g.box(dx,fy-.152,floor+.086,.082,.014,.66,'mahogany')
        for j in range(3):
            z=floor+.186+j*.208
            g.front([(dx-.039,z),(dx,z-.073),(dx+.039,z),(dx,z+.073)],fy-.166,.012,'gilt')
        for j in range(2):
            xx=s*.120
            zz=floor+.238+j*.322
            loop=[(-.082,-.064),(.034,-.064),(.070,-.022),(.060,.034),(.013,.057),
                  (-.039,.040),(-.041,.001),(0,-.007)]
            tube(g,[(xx+s*u,fy-.103,zz+v) for u,v in loop],.008,'brass',5)
    return dict(rally=(0,-1.88,.082),fire=(0,cy,crown+.03),muzzle=(0,fy-.11,floor+.70))


def celadon_roof(g,x,y,z,w,d,rise,bays,royal=False):
    first=len(g.materials)
    start=len(g.verts)
    hip_roof(g,x,y,z,w,d,rise,bays,True)
    pigments={'tile_blue':'jade','tile_lit':'celadon','tile_edge':'brass' if royal else 'tile_moss'}
    g.materials[first:]=[pigments.get(tag,tag) for tag in g.materials[first:]]
    # Sweep the narrow ridge tips back. Their visible silhouette scales with the roof span.
    for p in g.verts[start:]:
        tip=p.z-z-rise-.038
        if tip>0 and abs(p.y-y)<.033:
            p.x+=(1 if p.x>x else -1)*tip*.66
            p.z-=tip*(.52 if w<2 else .20)
    # A closed soffit follows the concave tile profile. The clearance accommodates
    # interpolation between tile courses without protruding through the painted glaze.
    soffit=[]
    for t in (0,.16,.30,.46,.62,.82,1):
        hw=w*.49*(1-.36*min(t/.62,1))
        hd=max(.003,d*.49*(1-t))
        level=z+rise*(.40*t+.60*t*t)-.013
        soffit.append([(x+sx*hw,y+sy*hd,level) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))])
    g.rings(soffit,'tile_deep')


def carved_lattice(g,x,y,z,w,h,facing=-1):
    g.box(x,y,z,w,.026,h,'mahogany')
    g.box(x,y+facing*.017,z+.12*h,w*.85,.018,h*.77,'coffee')
    for i in range(5):
        g.box(x+(i-2)*w*.177,y+facing*.030,z+.115*h,w*.026,.012,h*.79,'oak')
    for i in range(4):
        g.box(x,y+facing*.031,z+h*(.18+.21*i),w*.86,.014,h*.032,'oak')
    g.box(x,y+facing*.023,z+h*.03,w*1.04,.075,h*.076,'pinewood')


def courtyard_house(g):
    terrace(g,0,0,.075,1.70,1.72,.07,'basalt')
    terrace(g,0,.07,.143,1.59,1.44,.037,'paving')
    yy=.47
    g.box(0,yy,.173,1.43,.55,.544,'ivory')
    g.box(0,yy,.710,1.417,.542,.089,'ivory')
    for x in (-.63,-.235,.235,.63):
        g.box(x,yy-.291,.17,.059,.071,.60,'pinewood')
        bracket(g,x,yy-.29,.707,.41)
    for x in (-.431,0,.431):
        for sign in (-1,1):
            carved_lattice(g,x,yy+sign*.286,.287,.34,.345,sign)
    celadon_roof(g,0,yy,.799,1.68,.72,.327,13)
    silk(g,.273,.121,.755,.235,.307)
    for side in (-1,1):
        wing=Joinery()
        g.box(side*.647,-.190,.148,.339,.788,.33,'ivory')
        g.box(side*.647,-.190,.469,.314,.755,.023,'pinewood')
        for sign in (-1,1):
            carved_lattice(g,side*.647,-.19+sign*.397,.206,.178,.169,sign)
        for y in (-.397,-.041):
            sash=Joinery()
            carved_lattice(sash,0,0,.195,.247,.195)
            place(g,sash,side*.479,y,yaw=-side*pi/2)
        celadon_roof(wing,0,0,.489,.878,.441,.180,7)
        place(g,wing,side*.647,-.19,yaw=pi/2)
        g.box(side*.519,-.747,.141,.572,.091,.250,'ivory')
        g.box(side*.519,-.747,.372,.584,.128,.042,'jade')
        for i in range(8):
            g.box(side*.519+(i-3.5)*.072,-.747,.405,.013,.13,.013,'tile_moss')
        g.pillar(side*.197,-.738,.135,.034,.031,.327,'pinewood',8)
    celadon_roof(g,0,-.730,.461,.49,.272,.110,6)
    for i in range(3):
        g.box(0,-.850+i*.087,.077,.386,.102,.033+i*.016,'lightstone')
    vase(g,-.19,-.081,.179,.068,.102,'jade')
    shrub(g,-.19,-.081,.258,.235,'leaf_lit')
    return {}


def dynasty_court(g):
    cy=.285
    terrace(g,0,cy,.075,3.33,2.695,.33,'stone')
    terrace(g,0,cy,.405,3.41,2.76,.090,'lightstone')
    for i in range(8):
        g.box(0,-1.82+.111*i,.077,1.086,.123,.051*(i+1),'paving' if i%2 else 'lightstone')
    for s in (-1,1):
        g.stick((s*.584,-1.87,.195),(s*.584,-.993,.608),.083,'lightstone')
        for yy in (-1.81,-1.38,-1.02):
            z=.111+(yy+1.81)*.471
            g.pillar(s*.585,yy,z,.053,.050,.141,'lightstone',6)
        stone_lamp(g,s*.830,-1.65,.080,.78)
    g.bevel_box(0,cy+.117,.486,2.53,1.776,.967,'lacquer')
    fy=cy+.117-.888
    for x in (-.918,-.452,0,.452,.918):
        carved_lattice(g,x,fy-.019,.54,.381,.780)
        carved_lattice(g,x,cy+1.016,.72,.38,.50,1)
    # Timber headers meet the underside of each curved roof all around the hall.
    g.box(0,cy+.117,1.438,2.55,1.80,.218,'lacquer')
    for z,w,d,h,tag in ((1.435,2.64,1.85,.065,'oak'),(1.527,2.67,1.87,.041,'brass'),
                        (1.569,2.70,1.91,.116,'jade')):
        g.box(0,cy+.117,z,w,d,h,tag)
    for s in (-1,1):
        for y in (-.10,.445,.99):
            sash=Joinery()
            carved_lattice(sash,0,0,.72,.40,.50)
            place(g,sash,s*1.266,y,yaw=s*pi/2)
    for y in (cy-1.036,cy+1.036):
        for x in (-1.372,-.529,.529,1.372):
            g.pillar(x,y,.487,.109,.103,.106,'lightstone',10)
            g.pillar(x,y,.590,.077,.068,.786,'cinnabar',12)
            g.pillar(x,y,1.342,.084,.090,.054,'brass',10)
            bracket(g,x,y,1.385,1.12)
        g.box(0,y,1.554,2.995,.118,.087,'lacquer')
    celadon_roof(g,0,cy,1.646,3.46,2.63,.673,18,True)
    terrace(g,0,cy,2.015,2.002,1.234,.493,'lacquer')
    g.box(0,cy,2.477,2.03,1.26,.068,'pinewood')
    g.box(0,cy,2.482,2.13,1.30,.061,'celadon')
    for s in (-1,1):
        for x in (-.750,-.25,.25,.750):
            g.box(x,cy+s*.629,2.213,.396,.021,.174,'celadon')
            for k in range(3):
                g.box(x+(k-1)*.105,cy+s*.643,2.22,.023,.016,.164,'saffron')
            bracket(g,x,cy+s*.626,2.397,.50)
    celadon_roof(g,0,cy,2.539,2.76,1.85,.649,15,True)
    # A gilded, raised front pediment crowns the central bay of the upper roof.
    dormer_front=cy-.857
    g.front([(-.414,2.626),(0,2.982),(.414,2.626)],dormer_front,.452,'lacquer')
    for s in (-1,1):
        def rafter(u,y):
            return (s*.449*u,y,3.004-.355*u+.109*(y-dormer_front))
        for i in range(6):
            a,b=i/6,(i+1)/6
            panel(g,[rafter(a,dormer_front-.013),rafter(b,dormer_front-.013),rafter(b,cy-.36),
                     rafter(a,cy-.36)],(s,0,1),'celadon' if i%3==1 else 'jade')
        g.stick(rafter(0,dormer_front-.02),rafter(1,dormer_front-.02),.046,'brass',n=6)
        g.stick(rafter(1,dormer_front-.02),(s*.494,dormer_front-.035,2.688),.043,'brass',.009,n=6)
    g.front([(-.117,2.725),(0,2.83),(.117,2.725),(0,2.763)],dormer_front-.009,.013,'brass')
    for s in (-1,1):
        silk(g,s*1.025,cy-1.091,1.536,.433,.785)
        first=len(g.materials)
        lantern(g,s*.489,cy-1.147,1.594,.96)
        g.materials[first:]=['lamp_silk' if mat=='cinnabar' else mat for mat in g.materials[first:]]
        for y in (-.966,-.393,.190,.77,1.470):
            g.pillar(s*1.55,y,.488,.057,.053,.250,'lightstone',8)
            g.pillar(s*1.55,y,.723,.064,.033,.054,'creamstone',8)
        for z in (.558,.677):
            g.stick((s*1.55,-.966,z),(s*1.55,1.47,z),.059,'lightstone')
            g.stick((s*.625,-.966,z),(s*1.55,-.966,z),.059,'lightstone')
    ceremonial_screen(g,1.406,-1.561)
    return dict(rally=(0,-1.883,.080),fire=(.489,cy-1.147,1.32))


def eastern_settlement(g,style,house):
    if style=='steppe_nomad':
        return ger_settlement(g,house)
    return courtyard_house(g) if house else dynasty_court(g)


AGES = ('dark', 'feudal', 'castle', 'imperial')
REGIONS = ('steppe_nomad', 'east_asia', 'desert_oasis', 'nordic_viking', 'byzantine_med', 'meso_sun')
SITE = {'west_europe':'silt', 'steppe_nomad':'verge', 'east_asia':'silt',
        'desert_oasis':'sand', 'nordic_viking':'verge', 'byzantine_med':'silt', 'meso_sun':'verge'}
PIGMENTS = {
    'gilt_enamel':('dca447','marble'),
    'civic_patina':('718779','bronze'), 'civic_copper':('928961','bronze'),
    'sod_dark':('525d37','earth'), 'sod_moss':('708144','leaf'), 'sod_sage':('8e984f','leaf'),
    'sod_dry':('9c9a60','earth'), 'reed':('b4934e','thatch'), 'reed_lit':('cfac63','thatch'),
    'reed_dark':('93743e','thatch'), 'brick':('9b4a38','masonry'), 'blue_lip':('596d81','shingle'),
    'glass_red':('d36f44','ruby'), 'glass_blue':('709ac0','sapphire'), 'glass_amber':('edbd77','amber'),
}


def courtyard_ground(g, half, soil, paved):
    # Three low, broken shoulders merge the compound with the terrain. Four axis
    # extrema anchor the exact foundation and keep the origin at its bottom centre.
    edge = [(-.81,-.95),(-.42,-1),(-.13,-.98),(.30,-.97),(.78,-.97),(.96,-.78),
            (1,-.44),(.98,-.08),(.99,.35),(.92,.80),(.70,.96),(.24,.98),
            (-.12,1),(-.52,.97),(-.83,.91),(-.97,.68),(-.98,.37),(-1,-.08),(-.98,-.60)]
    rings = [[(r*x,r*y,z+wiggle*cos(i*1.9)) for i,(x,y) in enumerate(edge)]
             for r,z,wiggle in ((half,0,0),(half-.018,.028,.006),(half-.065,.075,0))]
    g.rings(rings,[soil]+['mossstone' if i%5==1 else soil for i in range(len(edge))]+[soil]*(len(edge)+1))
    # Embedded, irregular chips around the perimeter leave the threshold open.
    for i,(x,y) in enumerate(edge):
        if y<-.8 and abs(x)<.55:
            continue
        cx,cy=(half-.084)*x,(half-.084)*y
        outline=[(cos(j*tau/5+i)*.056,sin(j*tau/5+i)*.036) for j in range(5)]
        g.rings([[(cx+dx*s,cy+dy*s,h) for dx,dy in outline]
                 for s,h in ((1,.047),(.8,.084+.007*cos(i)))], 'stone' if i%3 else 'lichen')
    if paved:
        for j in range(3):
            for i in range(5):
                x=(i-2)*.272+(j%2)*.059
                y=-half+.165+j*.167
                g.box(x,y,.072,.253-.014*cos(i+j),.151,.012+.002*sin(i-j),
                      ('stone','lightstone','mossstone')[(i+2*j)%3])


def coatings_for(profiles):
    coatings = {}
    for key,rgb,power in [('flame',(1,.28,.035,1),1.45), ('lamp_silk',(1,.13,.036,1),.83),
                          ('ruby',(.91,.12,.049,1),.68), ('sapphire',(.14,.33,.69,1),.50)]:
        if key in profiles:
            coatings[key] = make_pbr_material('MAT_'+key.upper(),rgb,.43,emission_color=rgb,emission_strength=power)
    if 'water' in profiles:
        coatings['water'] = make_pbr_material('MAT_POOL_WATER',(.049,.39,.45,1),roughness=.14,
                                             metallic=.12,specular_ior=.64)
    return coatings


def build(directory, only=None):
    recipes = [(f'town_center_west_europe_{age}', 'west_europe', age, False) for age in AGES]
    recipes += [(f'{prefix}_{region}_dark', region, 'dark', house) for region in REGIONS
                for prefix,house in (('town_center',False),('house',True))]
    colors = COLORS | DYES | {key:value[0] for key,value in PIGMENTS.items()}
    surfaces = SURFACE | PROFILES | {key:value[1] for key,value in PIGMENTS.items()} | {
        'silt':'earth', 'verge':'earth', 'sand':'earth', 'water':'water', 'roof_blue':'shingle',
    }
    for name,region,age,house in selected_assets(recipes, only):
        reset_scene()
        g = GuildGeometry()
        if region == 'west_europe':
            sockets = western_town(g,age)
        elif region in ('steppe_nomad','east_asia'):
            sockets = eastern_settlement(g,region,house)
        elif region in ('desert_oasis','byzantine_med'):
            sockets = regional.courtyard_settlement(g,region,house)
        else:
            sockets = regional.northern_solar_settlement(g,region,house)
        g.cull_interior()
        half = (.91 if house else 1.91)
        reach = max(max(abs(v.x),abs(v.y)) for v in g.verts)
        scale = min(1,(half-.004)/reach)
        if scale < 1:
            for v in g.verts:
                v.x *= scale
                v.y *= scale
                v.z = .075+(v.z-.075)*scale
        courtyard_ground(g,half,SITE[region],region=='west_europe' and age!='dark')
        profiles = [surfaces[key] for key in g.materials]
        if 'team' not in profiles or (not house and 'rally' not in sockets):
            raise ValueError(f'{name} is missing its heraldry or civic entrance')
        obj = g.object(name,guild_palette() | paintbox() | palette(colors),ao=True)
        finish_pbr(obj,profiles,emissive_materials=coatings_for(set(profiles)))
        obj.data.calc_loop_triangles()
        tris = len(obj.data.loop_triangles)
        if tris > (8000 if house else 15000) or min(v.co.z for v in obj.data.vertices) < -.0001:
            raise ValueError(f'{name} falls outside its geometry budget or ground plane ({tris} tris)')
        for role,(x,y,z) in sockets.items():
            socket_name = {'rally':'SOCKET_RALLY','fire':'SOCKET_FIRE_01','muzzle':'SOCKET_MUZZLE'}[role]
            add_socket(socket_name,(x*scale,y*scale,.075+(z-.075)*scale))
        export_glb(str(directory/(name+'.glb')),export_yup=True,export_vertex_color='ACTIVE',export_tangents=True)
        print(f'{name}: {tris} tris; design scale {scale:.3f}',flush=True)


if __name__ == '__main__':
    build(*generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/buildings'))
