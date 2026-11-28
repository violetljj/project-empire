"""The four civic seats of the western kingdom."""
import sys
from math import cos, pi, sin, tau
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, palette
from common_utils import export_glb, make_pbr_material, make_team_color_material, reset_scene
from generator_cli import generator_args, selected_assets
from pbr_craft import bake_pigment, finish_pbr
from royal_masonry import clipped, crest_banner, place, spun
import gen_m10_wonder as tracery
from m15_wonder_west_parts import COLORS as CLOCK_COLORS, dial

DARK_COLORS = {
    'straw':('dbb064','thatch'), 'hay':('dfb66c','thatch'), 'reed':('d2a961','thatch'),
    'daub':('e2d6c1','plaster'), 'oak':('987450','wood'), 'wood':('705338','wood'),
    'sap':('bf9d71','endgrain'), 'dark':('443b31','wood'), 'iron':('666661','cast_iron'),
    'brass':('c59a52','gilt_bronze'), 'lightstone':('c4bca9','stone'), 'stone':('ada797','stone'),
    'bark':('87715a','bark'), 'earth':('b4a798','earth'), 'soot':('62584e','stone')}


def reeve_thatch(g):
    from mathutils import Vector
    # Each raked face runs from a wide eave to its own edge on the short rectangular ridge.
    corners=[(-1.85,-1.03),(1.85,-1.03),(1.85,1.78),(-1.85,1.78)]
    peak=[(-.84,.30),(.84,.30),(.84,.43),(-.84,.43)]
    g.rings([[(x,y,z) for x,y in pts] for pts,z in [(corners,1.04),(corners,1.13),(peak,2.37)]],'reed')
    for s,(n,rows) in enumerate(((48,8),(31,8),(48,8),(31,8))):
        a,b=Vector((*corners[s],1.10)),Vector((*corners[(s+1)%4],1.10))
        c,d=Vector((*peak[s],2.39)),Vector((*peak[(s+1)%4],2.39))
        def pt(u,t,offset):
            v=a.lerp(b,u).lerp(c.lerp(d,u),t)
            v.z += offset + .013*sin(16*u+2*s)*(1-t)
            return v
        for row in range(rows):
            count=max(4,round(n*(1-.65*row/rows)))
            cuts=[0]+[(i+.41*(row%2))/count for i in range(count) if 0<i+.41*(row%2)<count]+[1]
            for i,(u,v) in enumerate(zip(cuts,cuts[1:])):
                mid=(u+v)*.5; bot=row/rows; top=min(1,(row+1.34)/rows)
                edge=bot+.007*sin(i*4.31+row)
                # The stepped lip and combed centre ridge break up the hand-laid courses in silhouette.
                patch=[pt(u,bot,.022),pt(mid,edge,.041),pt(v,bot,.023),pt(v,top,.012),
                       pt(mid,top,.015),pt(u,top,.012),pt(v,bot,.002),pt(mid,edge,.002),pt(u,bot,.002)]
                tint=('straw','hay','straw','reed','straw')[(i*7+row*3)%5]
                g.solid(patch,[(0,1,4,5),(1,2,3,4),(0,8,7,1),(1,7,6,2)],tint)
                for k in range(4):
                    c0=u+(v-u)*(k+.48)/4; w=(v-u)*.085
                    tracery.surface(g,[pt(c0-w,bot+.023,.031),pt(c0+w,bot+.026,.033),pt(c0,bot-.014-.014*(.5+.5*sin(i*7+k)),.017)],(0,0,1),tint)
    for k in range(4):
        for j in range(22):
            x=-.86+j*.078
            g.stick((x,.354+.035*cos(j*pi+k*.8),2.37+k*.024),(x+.078,.354+.035*cos((j+1)*pi+k*.8),2.37+k*.024),.028,'sap',n=5)
    for x in (-.85,.85):
        for s in (-1,1): g.stick((x,.35+s*.15,2.27),(x,.35-s*.13,2.59),.053,'oak')


def dark(g):
    from building_craft import barrel, doorway
    clipped(g,0,0,0,3.91,3.91,.132,'stone',.083)
    clipped(g,0,0,.13,3.84,3.84,.052,'earth',.07)
    for side in range(4):
        wall=Joinery()
        for j in range(26):
            x=(j-12.5)*.145
            if side==0 and abs(x)<.45: continue
            wall.bevel_box(x,-1.89,.12,.145,.095,.10,'lightstone' if j%4==0 else 'stone',.012)
            if j%2==0: wall.stick((x,-1.883,.208),(x+.008,-1.881,.42+.023*sin(j)),.037,'oak',n=6)
            for k in range(5):
                y=-1.885+.021*cos(j*pi/2+k*pi)
                wall.stick((x-.073,y,.23+k*.029),(x+.073,-1.885+.021*cos((j+1)*pi/2+k*pi),.23+k*.029+.006*sin(j)),.026,'bark',n=5)
        place(g,wall,0,0,0,side*pi/2)
    g.bevel_box(0,.38,.18,3.45,2.53,.22,'stone',.025)
    g.box(0,.38,.395,3.42,2.51,.72,'daub')
    for side,(width,dist) in enumerate(((3.43,1.258),(2.51,1.715),(3.43,1.258),(2.51,1.715))):
        part=Joinery(); part.box(0,0,.41,width,.059,.055,'oak')
        for j in range(5):
            x=-width/2+j*width/4
            part.box(x,0,.39,.075,.085,.75,'wood')
            if j<4: part.stick((x+.03,-.02,.45),(x+width/4-.04,-.02,1.03),.056,'oak')
        a=side*pi/2; place(g,part,dist*sin(a),.38-dist*cos(a),0,a)
    reeve_thatch(g)
    doorway(g,0,-.91,.194,.53,.83)
    for k in range(3): g.bevel_box(0,-1.92+k*.12,k*.057,.85,.18,.064,'lightstone',.017)
    for x in (-1.74,-1.13,-.53,.53,1.13,1.74):
        g.stick((x,-1.65,.19),(x,-1.65,.93),.071,'wood')
        g.stick((x,-1.65,.69),(x+(.17 if x<0 else -.17),-1.65,.91),.056,'oak')
    for i in range(45):
        x=(i-22)*.079
        def lip(x): return .89+.29*max(0,1-abs(x)/.52)
        g.rings([[(x+u,y,lip(x+u)+h+t) for u,y,h in [(-.040,-1.72,0),(.040,-1.72,0),(.040,-.86,.24),(-.040,-.86,.24)]] for t in (0,.034)],'oak' if i%3 else 'wood')
    for row in range(6):
        for j in range(10-row):
            x=-1.69+(j+row*.5)*.109;z=.25+row*.085
            g.stick((x,-1.57,z),(x+.008,-1.02,z+.016),.112,'bark',n=8)
            g.stick((x,-1.574,z),(x,-1.562,z),.098,'sap',n=9)
    g.bevel_box(1.34,-1.11,.18,.53,.43,1.46,'stone',.029)
    for side in range(4):
        span,offset=(.52,.215) if side%2==0 else (.42,.265)
        stones=Joinery()
        for row in range(8):
            cuts=(0,.36,.69,1) if row%2 else (0,.18,.49,.81,1)
            for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                stones.bevel_box(((a+b)/2-.5)*span,0,.96+row*.08,(b-a)*span-.006,.028,.075,
                                 'lightstone' if (row+j)%4==0 else 'stone',.009)
        a=side*pi/2; place(g,stones,1.34+offset*sin(a),-1.11-offset*cos(a),0,a)
    g.bevel_box(1.34,-1.11,1.60,.57,.47,.074,'lightstone',.016)
    g.box(1.34,-1.11,1.673,.31,.21,.005,'soot')
    for j in range(9):
        a=j*pi/8; x=1.34+.206*cos(a); z=.36+.20*sin(a)
        g.bevel_box(x,-1.39,z,.096,.17,.11,'lightstone',.018)
    g.front([(1.17,.21),(1.51,.21),(1.50,.37),(1.44,.47),(1.34,.50),(1.23,.46),(1.17,.36)],-1.34,.026,'soot')
    for j in range(6): g.pillar(1.22+j*.044,-1.38,.226,.026,.006,.049+.036*sin(j)**2,'amber',7)
    crest_banner(g,.59,-1.68,.907,.31,.50)
    barrel(g,1.69,-1.53,.18,.115,.24)

FEUDAL_COLORS = {
    'ashlar':('d2c4a9','masonry'), 'stone':('bcae97','stone'), 'coldash':('9c9280','masonry'),
    'honeyash':('d7c6a8','stone'), 'lightstone':('e2d4b8','stone'), 'creamstone':('eee0c5','stone'),
    'plaster':('f1e3cd','plaster'), 'wood':('875d3d','wood'), 'oak':('a57950','wood'),
    'smokeglass':('536474','obsidian'), 'lead':('797e7c','cast_iron'), 'brass':('d4a956','gilt_bronze'),
    'slate':('72818e','stone'), 'storm':('596876','granite'), 'pewter':('869097','stone'),
    'pot':('b58468','stone'), 'soot':('433f39','cast_iron')}


def council_gable(g,w,d,z,h):
    from gen_m10_castle_quarter import leaded_light
    g.front([(-w/2,z),(w/2,z),(0,z+h)],-d/2+.055,d-.11,'plaster')
    for end in (-1,1):
        f=Joinery()
        for s in (-1,1):
            f.stick((s*w/2,0,z),(0,0,z+h),.063,'wood')
            f.stick((s*w*.27,0,z),(0,0,z+h*.49),.046,'oak')
            f.box(s*w*.24,0,z,.042,.055,.48*h,'oak')
        f.box(0,0,z,.056,.055,h,'wood'); leaded_light(f,0,-.015,z+.042,min(.24,.18*w),h*.35)
        place(g,f,0,end*(d/2-.049),0,0 if end<0 else pi)
    rows=round((h*h+(w/2)**2)**.5/.105); cols=round(d/.152)
    for s in (-1,1):
        g.front([(0,z+h),(s*w/2,z),(s*w/2,z-.035),(0,z+h-.035)],-d/2,d,'wood')
        for row in range(rows):
            t=row/rows; tail=(row+1)/rows
            cuts=[0]+[(j+.5*(row%2))/cols for j in range(cols+1) if 0<j+.5*(row%2)<cols]+[1]
            for col,(a,b) in enumerate(zip(cuts,cuts[1:])):
                r=(col*13+row*17+int(s))%13
                outline=[(a+.0005,t),(b-.0005,t),(b-.0005,tail-.003),
                         (b-.005,tail+.002),((a+b)/2,tail+.003+(r%3)*.001),(a+.0005,tail)]
                edge=[(s*w*u/2,(v-.5)*d,z+h*(1-u)+.013+.012*(u-t)*rows) for v,u in outline]
                g.rings([[(x,y,zz-.014) for x,y,zz in edge],edge],('slate','storm','pewter')[r%3 if r<6 else 0])
        for tip in (-1,1):
            g.stick((0,tip*d/2,z+h+.016),(s*w/2,tip*d/2,z+.020),.035,'wood')
    g.stick((0,-d/2,z+h+.019),(0,d/2,z+h+.019),.046,'storm',n=8)


def feudal(g):
    from gen_m10_castle_quarter import ashlar, leaded_light
    from gen_m9c_eco_tech_buildings import street_arch
    from royal_masonry import battlement, crest_banner
    cy=.22
    clipped(g,0,0,0,3.91,3.90,.105,'coldash')
    clipped(g,0,cy,.105,3.70,3.31,.112,'lightstone')
    base=Joinery(); ashlar(base,3.58,3.23,1.01,9,18); place(g,base,0,cy,.215)
    g.box(0,cy,1.222,3.68,3.32,.80,'plaster')
    for j,(span,run) in enumerate(((3.68,3.32),(3.32,3.68))*2):
        f=Joinery(); bay=span/4
        f.box(0,0,1.21,span+.031,.081,.083,'wood'); f.box(0,0,1.974,span+.031,.079,.072,'wood')
        for k in range(5): f.box((k-2)*bay,0,1.266,.060,.073,.735,'wood')
        for k in range(4):
            x=(k-1.5)*bay
            for sign in (-1,1): f.stick((x,0,1.285),(x+sign*(bay/2-.025),0,1.954),.047,'oak')
            if j or k in (0,3): leaded_light(f,x,-.046,1.413,.31,.45)
            leaded_light(f,x,.012,.50,.219,.405)
            f.stick((x,.083,1.045),(x,-.043,1.225),.078,'oak')
            f.box(x,-.016,1.192,.10,.14,.067,'wood')
        a=j*pi/2; place(g,f,.5*run*sin(a),cy-.5*run*cos(a),0,a)
    hall=Joinery(); council_gable(hall,3.43,3.87,2.036,1.145); place(g,hall,0,cy,0,pi/2)
    g.box(0,-1.30,1.221,1.50,.61,.818,'plaster')
    for i in range(-1,2): leaded_light(g,i*.262,-1.627,1.482,.240,.416)
    for s in (-1,1): g.box(s*.735,-1.611,1.225,.073,.085,.81,'wood')
    g.box(0,-1.616,1.431,1.49,.077,.052,'oak'); g.box(0,-1.616,1.991,1.52,.082,.069,'wood')
    cross=Joinery(); council_gable(cross,1.69,1.76,2.035,.961); place(g,cross,0,-.801)
    street_arch(g,0,-1.73,.20,1.65,.37,.713,.37,.39,1.244,('ashlar','creamstone','stone'))
    clipped(g,0,-1.55,1.238,1.71,.44,.074,'lightstone'); battlement(g,0,-1.705,1.30,1.66,.156,6)
    for s in (-1,1):
        crest_banner(g,s*.607,-1.765,1.192,.223,.67)
        battlement(g,s*.75,-1.48,1.30,.36,.14,2,axis='y')
    for i in range(9):
        x=(i-4)*.079; g.box(x,-1.412,.204,.076,.034,.507+.386*(max(0,1-(x/.37)**2))**.5,'wood' if i%3 else 'oak')
    for s in (-1,1):
        for z in (.38,.69): g.box(s*.19,-1.435,z,.30,.023,.019,'lead')
    for i in range(4): clipped(g,0,-1.852+i*.057,.104+i*.025,.97,.150,.031,'lightstone',.014)
    stack=Joinery(); ashlar(stack,.322,.366,1.27,14,3); place(g,stack,1.01,.61,2.06)
    clipped(g,1.01,.61,3.316,.382,.412,.052,'creamstone')
    for dx in (-.078,.078):
        spun(g,1.01+dx,.61,[(3.363,.053),(3.51,.047),(3.52,.062),(3.547,.062),(3.548,.038)],12,['pot']*4)
        g.pillar(1.01+dx,.61,3.548,.038,.038,.002,'soot',12)

CASTLE_COLORS = {
    'ashlar':('d5c4aa','masonry'), 'lightstone':('dfd3be','stone'), 'stone':('cabca8','stone'),
    'creamstone':('ece1c9','stone'), 'mossstone':('adab98','stone'), 'mortar':('a69886','masonry'),
    'slateblue':('566375','shingle'), 'lead':('647183','shingle'), 'shale':('737c88','shingle'),
    'bone':('e7dbc4','stone'), 'ivory':('d8cbb3','stone'), 'dado':('b4ab9b','granite'),
    'peacock':('4d6075','shingle'), 'slateedge':('6e7881','shingle'), 'honey':('e2bb68','gold'),
    'recess':('3a4142','obsidian'), 'sapphire':('566365','obsidian'), 'garnet':('68716d','obsidian'),
    'topaz':('a9966c','bronze'), 'oldgold':('af8147','bronze'), 'bellmetal':('bc975f','bronze'),
    'brass':('d4b16c','gilt_bronze'), 'iron':('45403a','cast_iron'), 'dusk':('504c49','stone')}


def castle(g):
    from gen_m10_wonder import arch, bell_tower, needle, window
    from gen_wave6_royal_ages import bonded_drum
    from royal_masonry import battlement, crest_banner, masonry_face, turret
    clipped(g,0,0,0,3.92,3.92,.068,'dado',.09)
    for row in range(15):
        for col in range(16):
            x=(col-7.5)*.221+.049*(row%2)
            clipped(g,x,-1.80+row*.151,.065,.217,.148,.026,
                    ('stone','ivory','dado','lightstone')[(row*5+col*7+col//4)%4],.011)
    # The lord's hall stands on three open ground-floor arcades facing the paved bailey.
    hall=Joinery()
    for j in range(3):
        x=(j-1)*.78
        arch(hall,x,-.32,.086,.327,.42,.225,.070,.24,'bone',True)
        window(hall,x,-.342,.86,.53,.76)
        for k in (-1,0,1):
            hall.box(x+k*.115,-.361,.88,.018,.022,.43 if k else .53,'bone')
    clipped(hall,0,.42,.087,2.58,1.04,.60,'ashlar')
    clipped(hall,0,.34,.679,2.59,1.34,1.16,'ashlar')
    for z in (.682,1.705,1.789):
        clipped(hall,0,.34,z,2.64,1.39,.047,'bone',.016)
    for side in (-1,1):
        gable=Joinery()
        gable.front([(-.707,1.79),(.707,1.79),(0,2.591)],0,.052,'ivory')
        window(gable,0,-.008,.86,.55,.87)
        for k in (-1,1): gable.stick((k*.711,-.007,1.80),(0,-.007,2.61),.046,'bone')
        place(hall,gable,side*1.294,.34,yaw=side*pi/2)
        for row in range(13):
            cuts=[0]+[(j+.5*(row%2))/24 for j in range(25) if 0<j+.5*(row%2)<24]+[1]
            def tile(t,u,dz):
                return ((u-.5)*2.60,.34+side*t*.728,2.58-t*.79+dz)
            for j,(u,v) in enumerate(zip(cuts,cuts[1:])):
                t,b=row/13,(row+1)/13
                rim=[tile(b,v,.025),tile(b+.006,(u+v)/2,.026),tile(b,u,.025)]
                pts=[tile(t,u,.014),tile(t,v,.014)]+rim+[(a,q,c-.020) for a,q,c in rim]
                hall.solid(pts,[(0,1,2,3,4),(2,5,6,3),(3,6,7,4)],('slateblue','lead','shale')[(j*3+row+j//5)%3])
    hall.stick((-1.34,.34,2.60),(1.34,.34,2.60),.047,'brass',n=8)
    for x in (-.79,0,.79):
        hall.front([(x-.117,1.87),(x+.117,1.87),(x+.117,2.044),(x,2.182),(x-.117,2.044)],-.31,.215,'ivory')
        window(hall,x,-.315,1.896,.137,.185)
        for s in (-1,1): hall.stick((x+s*.135,-.323,2.032),(x,-.323,2.192),.037,'slateblue')
    for i in range(15): needle(hall,(i-7)*.18,.34,2.617,.015,.065)
    for x in (-1.20,-.395,.395,1.20):
        clipped(hall,x,-.34,.092,.113,.20,1.69,'bone')
        needle(hall,x,-.34,1.77,.066,.23)
    place(g,hall,.40,.80)
    tower=Joinery(); bell_tower(tower,0,0)
    for v in tower.verts: v.x*=1.48; v.y*=1.48; v.z=(v.z-.29)*1.17+.09
    place(g,tower,-1.33,.87)
    # Curtain walls terminate at a genuine open gateway between the round banner towers.
    def curtain(x,y,width,yaw):
        p=Joinery(); clipped(p,0,0,.07,width,.16,.72,'ashlar')
        facing=Joinery(); masonry_face(facing,width,.67,6); place(p,facing,0,-.079,.07)
        for z in (.12,.735): clipped(p,0,0,z,width+.018,.20,.063,'bone',.015)
        battlement(p,0,0,.792,width,.135,max(3,round(width/.23)))
        for j in range(round(width/.12)):
            p.box(-width/2+.07+j*.12,-.083,.653,.047,.099,.105,'ivory')
        place(g,p,x,y,0,yaw)
    for s in (-1,1):
        curtain(1.81*s,0,3.70,s*pi/2); curtain(s*1.001,-1.70,1.245,0)
        x,y=s*1.55,-1.53
        turret(g,x,y,.067,.315,1.18,'drum')
        courses=[]; dyes=[]
        for j in range(15):
            t=j/15; level=1.37+.79*t; r=.39*(1-t)**1.14
            courses.extend([(level,r+.006),(level+.010,r+.006),(level+.048,max(.006,r-.030))])
            dyes.extend(['lead','slateblue','shale' if j%4==1 else 'slateblue'])
        spun(g,x,y,courses+[(2.165,.007)],32,dyes)
        needle(g,x,y,2.15,.031,.105)
        bonded_drum(g,x,y,.133,.323,1.01,10,23)
        crest_banner(g,x,y-.326,1.095,.23,.61)
    curtain(0,1.81,3.64,pi)
    arch(g,0,-1.830,.071,.352,.451,.367,.086,.249,'bone',True)
    for i in range(-4,5):
        x=i*.074; top=.45+.37*(1-(abs(x)/.352)**1.5)**.55
        g.stick((x,-1.704,.214),(x,-1.704,.295),.004,'iron',end_width=.031)
        g.box(x,-1.704,.295,.031,.037,top-.27,'iron')
    for j in range(5):
        z=.318+j*.088; width=.70 if z<.45 else .70*(1-((z-.45)/.37)**1.8)**.65
        g.box(0,-1.707,z,width,.041,.023,'iron')
    for s in (-1,1):
        clipped(g,s*.423,-1.73,.076,.122,.27,.925,'ashlar')
        needle(g,s*.423,-1.73,1.0,.071,.27)

IMPERIAL_COLORS = {**CLOCK_COLORS, **tracery.COLORS, 'wine': ('956277','porphyry'),
    'peacock': ('586f73','glazed_tile'), 'sapphire': ('505d69','glazed_tile'),
    'garnet': ('756568','glazed_tile'), 'topaz': ('bfb3a5','glazed_tile'),
    'bone': ('e9dfcd','marble'), 'ivory': ('ddd2bc','stone'), 'ashlar': ('cbbda8','masonry')}
for pigment in ('honey','leafgold','oldgold','shine','domeshell','domelit','bellmetal'):
    color,_=IMPERIAL_COLORS[pigment]
    IMPERIAL_COLORS[pigment]=(color,'gold' if pigment in ('domelit','shine') else 'gilt_bronze')


def civic_pinnacle(g,x,y):
    profile=[(.12,.25),(.25,.25),(.30,.21),(1.23,.18),(1.28,.21),(1.35,.20),
             (1.98,.16),(2.04,.20),(2.11,.185),(2.44,.144),(2.49,.177),(2.52,.146)]
    spun(g,x,y,profile,8,['ivory','bone','ashlar','bone','ivory','ashlar','bone','ivory','dado','bone','portico'],pi/8)
    for i in range(8):
        a=tau*i/8
        for z,r,t in [(1.39,.17,.52),(2.12,.153,.30)]:
            part=Joinery()
            tracery.arch(part,0,0,z,.040,z+t*.63,t*.32,.012,.034,'ivory',True)
            part.front([(-.04,z),(.04,z),(.04,z+t*.65),(0,z+t*.92),(-.04,z+t*.65)],
                       .004,.012,'recess')
            place(g,part,x+r*sin(a),y-r*cos(a),0,a)
        tracery.needle(g,x+.150*cos(a),y+.150*sin(a),2.46,.029,.24)
        for z,r in ((1.27,.195),(2.03,.18),(2.48,.16)):
            spun(g,x+r*sin(a),y-r*cos(a),[(z-.043,.020),(z-.019,.033),(z,.045),
                 (z+.026,.027),(z+.036,.014)],8,['ivory','bone','pale','bone'])
    spun(g,x,y,[(2.50,.140),(2.61,.122),(2.88,.068),(3.16,.012),(3.20,.026),(3.28,.002)],
         8,['peacock','peacock','peacock','honey','shine'],pi/8)


def flying_arch(g,foot,head):
    from mathutils import Vector
    a,b=Vector(foot),Vector(head)
    d=b-a
    side=Vector((-d.y,d.x,0)).normalized()*.055
    for i in range(14):
        loops=[]
        for t in (i/14,(i+1)/14):
            p=a.lerp(b,t)
            p.z+=.18*sin(pi*t)
            intrados=p-Vector((0,0,.078+.19*(1-t)**3))
            loops.append([p-side,p+side,intrados+side,intrados-side])
        g.rings(loops,'bone' if i%4==0 else 'ivory')
        if i%3==1:
            p=a.lerp(b,(i+.5)/14)
            tracery.needle(g,p.x,p.y,p.z+.18*sin(pi*(i+.5)/14)-.01,.035,.105)


def imperial(g):
    clipped(g,0,0,0,3.94,3.94,.115,'dado',.084)
    clipped(g,0,.085,.114,3.86,3.76,.085,'pavement',.07)
    clipped(g,0,.17,.198,3.25,3.03,1.24,'ashlar')
    clipped(g,0,.17,1.414,3.35,3.13,.094,'bone')
    # A metal hipped aisle roof meets the stone drum; the ribs spring above the aisle.
    g.rings([[(sx*w, .17+sy*d,z) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
             for w,d,z in [(1.68,1.59,1.50),(.84,.82,2.03)]],'peacock')
    for turn in range(4):
        facade=Joinery()
        for j in range(-2,3):
            if not turn and abs(j)<=1: continue
            x=j*.59
            tracery.window(facade,x,-.021,.394,.38,.86)
            for side in (-1,1):
                for k in range(2):
                    cx=x+side*(.198+.027*k)
                    spun(facade,cx,-.042-.015*k,[(.347,.037),(.39,.040),(.414,.023),
                         (.93,.020),(.954,.030),(.976,.036),(.991,.027)],12,
                         ['ivory','bone','pale','wine','honey','ivory'])
            tracery.rose(facade,x,-.048,1.064,.064)
        for j in range(6):
            xx=(j-2.5)*.59
            clipped(facade,xx,-.026,.21,.115,.20,1.19,'ivory',.022)
            tracery.needle(facade,xx,-.012,1.42,.066,.22)
        a=pi*turn/2
        offset=1.625 if turn%2 else 1.515
        place(g,facade,offset*sin(a),.17-offset*cos(a),0,a)
    dome=Joinery()
    tracery.cupola(dome)
    for v in dome.verts: v.z=(v.z-1.86)*.98+1.72
    place(g,dome,0,0)
    for i in range(16):
        a=(i+.5)*tau/16
        for j in range(8):
            t=(j+.5)*pi/20
            rad=.988*cos(t); z=1.72+.98*(3.25+.79*sin(t)-1.86)
            part=Joinery()
            # Embossed quatrefoils decrease toward the lantern as the copper sheets narrow.
            for k in range(4):
                u=tau*k/4
                part.front([(.051*cos(u),.051*sin(u)),(.018*cos(u+.8),.018*sin(u+.8)),
                            (0,0),(.018*cos(u-.8),.018*sin(u-.8))],-.003,.009,'shine')
            for v in part.verts: v.x*=cos(t); v.y+=v.z*sin(t); v.z*=cos(t)
            place(g,part,rad*sin(a),.20-rad*cos(a),z,a)
    for sx in (-1,1):
        for sy in (-1,1):
            x,y=sx*1.67,sy*1.64
            civic_pinnacle(g,x,y)
            flying_arch(g,(x,y,2.01),(sx*.71,.2+sy*.70,2.72))
        for y in (-.46,.68):
            clipped(g,sx*1.80,y,.17,.19,.20,1.54,'ivory')
            tracery.needle(g,sx*1.80,y,1.67,.084,.38)
            flying_arch(g,(sx*1.80,y,1.55),(sx*.93,.20+(y-.20)*.66,2.39))
        crest_banner(g,sx*1.32,-1.53,1.48,.32,.76)
    for j in range(7):
        g.box(0,-1.95+.074*j+.037,.11,1.75,.075,.043*(j+1),'bone')
    clipped(g,0,-1.40,.11,1.87,.40,.306,'ivory')
    for j in range(3):
        x=(j-1)*.55
        tracery.arch(g,x,-1.621,.414,.242,1.01,.36,.046,.25,'bone',True)
    for j in range(4):
        x=(j-1.5)*.55
        for dy in (0,.13):
            spun(g,x,-1.623+dy,[(.409,.087),(.473,.097),(.512,.073),(.98,.063),(1.037,.089),
                                 (1.082,.097)],12,['ivory','bone','wine' if j in (0,3) else 'pale','honey','bone'])
    # The deep gabled clock front caps a three-bay loggia with recessed doors.
    g.front([(-.91,1.352),(.91,1.352),(.91,1.85),(0,2.24),(-.91,1.85)],-1.634,.53,'ashlar')
    for s in (-1,1):
        g.stick((s*.96,-1.666,1.852),(0,-1.666,2.266),.071,'bone')
        tracery.window(g,s*.62,-1.657,1.421,.237,.36)
    for x in (-.55,0,.55):
        g.front([(x-.22,.415),(x+.22,.415),(x+.22,1.02),(x,1.26),(x-.22,1.02)],-1.361,.037,'door')
    clock=Joinery()
    dial(clock,.259)
    place(g,clock,0,-1.676,1.70)


def export_center(directory,age,draw,colors):
    import bpy
    from mathutils import Vector
    reset_scene()
    g=Joinery()
    draw(g)
    name='town_center_west_europe_'+age
    lo=Vector(tuple(min(p[i] for p in g.verts) for i in range(3)))
    hi=Vector(tuple(max(p[i] for p in g.verts) for i in range(3)))
    offset=Vector(((hi.x+lo.x)/2,(hi.y+lo.y)/2,lo.z))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([Vector(p)-offset for p in g.verts],[],g.faces)
    paints={**colors,'team':('ffffff','team'),'amber':('ffcd77','amber')}
    pigments=palette({tag:c for tag,(c,_) in paints.items()})
    tags={tag:i for i,tag in enumerate(dict.fromkeys(g.materials))}
    for tag in tags: mesh.materials.append(make_pbr_material('Ground '+tag,pigments[tag][1]))
    mesh.polygons.foreach_set('material_index',[tags[tag] for tag in g.materials])
    mesh.update()
    model=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(model)
    bake_pigment(mesh)
    mesh.materials[tags['team']]=make_team_color_material()
    finish_pbr(model,[paints[tag][1] for tag in g.materials],texture_size=2048 if age in ('castle','imperial') else 1024)
    export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    directory,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/buildings')
    recipes=[('town_center_west_europe_'+age,age,draw,colors) for age,draw,colors in
             [('dark',dark,DARK_COLORS),('feudal',feudal,FEUDAL_COLORS),
              ('castle',castle,CASTLE_COLORS),('imperial',imperial,IMPERIAL_COLORS)]]
    for _,age,draw,colors in selected_assets(recipes,only): export_center(directory,age,draw,colors)
