"""Paint, roof carpentry and civic architecture for the M9C settlement."""

from math import atan2, ceil, cos, pi, sin, sqrt, tau
from mathutils import Vector
from building_craft import Joinery, barrel, doorway, palette, pennant, shield, window
from royal_masonry import clipped, place, spun
from common_utils import make_pbr_material
from pbr_craft import finish_pbr


def verge(g, tiles, kind):
    """A low grass or gravel bank with sloping shoulders and a level building pad."""
    radius=tiles*.5-.081
    dry=kind in ('neutral_market','mining_camp_dark','blacksmith_west_europe_feudal')
    tones=('path','dust','chalk') if dry else ('grass','meadow','lichen')
    seed=sum(map(ord,kind))
    outline=[]
    for i in range(32):
        a=i*tau/32
        u,v=cos(a),sin(a)
        shape=(abs(u)**6+abs(v)**6)**(-1/6)
        rag=1-.026*(.5+.5*sin(i*4.2+seed))*(1-abs(cos(2*a))**8)
        outline.append((radius*u*shape*rag,radius*v*shape*rag))
    rings=[[(x*s,y*s,z+(jitter*(.5+.5*sin(i*2.7+seed)))) for i,(x,y) in enumerate(outline)]
           for s,z,jitter in ((.94,0,0),(1,.030,.013),(.973,.059,.012),(.905,.080,0))]
    tags=['soil']+[tag for course in (('soil',),('soil',tones[0],tones[2]),tones)
                 for i in range(32) for tag in [course[(i*7+seed)%len(course)]]]+['path' if dry else 'meadow']
    g.rings(rings,tags)
    for i in range(1,32,2):
        x,y=outline[i]
        if (i+seed)%3:
            g.pillar(x*.945,y*.945,.050,.024+(i%3)*.007,.016,.025,
                     'mossstone' if not dry else 'dust',5,i)
        if not dry and i%5!=1:
            for offset in (0,.012,-.013):
                p=Vector((x*.935+offset,y*.935,.063))
                g.solid([p,p+Vector((.013,-.004,0)),p+Vector((offset+.008,.010,.025+.012*sin(i)))],
                        [(0,1,2)],'lichen')


def ridge_roof(g,x,y,eave,w,d,rise,style):
    """Gable with staggered hand-laid courses, a shadowed soffit and capped ridge along Y."""
    tones={'red':('clay','claylit','claydark'),'slate':('slateblue','shale','roof_blue'),
           'wood':('shakehoney','shakeoak','shakeshade'),'harvest':('goldshake','sunshake','brownshake'),
           'thatch':('straw','wheat','strawshade')}[style]
    rows=max(3,min(8,ceil(sqrt(rise**2+(w/2)**2)/(.133 if style=='harvest' else .19))))
    cols=max(4,min(15,ceil(d/({'harvest':.126,'thatch':.156}.get(style,.205)))))
    for side in (-1,1):
        g.front([(x,eave+rise),(x+side*w*.5,eave),(x+side*w*.5,eave-.045),
                 (x,eave+rise-.052)],y-d*.5,d,'dark')
        def surface(u,v,h=0):
            bow=.013*(1-v*v)*sin(pi*u)
            return (x+side*(w*.5*u+.40*h),y+v*d*.5,eave+rise*(1-u)+h-bow)
        for j in range(rows):
            breaks=[-1]+[-1+2*(i+(1 if j%2==0 else .5))/cols for i in range(cols)
                          if i+(1 if j%2==0 else .5)<cols]+[1]
            for k,(v0,v1) in enumerate(zip(breaks,breaks[1:])):
                mix=(j*7+k*11+int(side))%13
                mat=tones[0 if mix<8 else 1 if mix<11 else 2]
                u0=j/rows
                u1=(j+1)/rows
                pts=[]
                for t,curl in ((0,.001),(.5,.012),(1,.001)):
                    v=v0+(v1-v0)*t
                    tip=u1+(.014+.005*sin(k*2+j))*sin(pi*t)
                    bump=(curl if style=='red' else .003*sin(pi*t))
                    thick=(.024 if style!='thatch' else .037)+bump
                    pts.extend([surface(u0,v,.014+bump),surface(tip,v,thick),surface(tip,v,.002)])
                g.solid(pts,[(0,3,4,1),(3,6,7,4),(1,4,5,2),(4,7,8,5),
                             (0,1,2),(6,8,7)], [mat,mat,mat,mat,tones[2],tones[2]])
        for end in (-1,1):
            g.stick(surface(.004,end,.015),surface(1,end,.016),.030,'oak')
    for j in range(max(2,cols//2)):
        n=max(2,cols//2)
        g.stick((x,y+d*(j/n-.5),eave+rise+.024),
                (x,y+d*((j+1)/n-.5),eave+rise+.024),.057,
                'claylit' if style=='red' else 'oak' if style in ('thatch','wood','harvest') else 'lead',n=8)


def finish_building(geometry,name,extra=None):
    from building_craft import COLORS as basic
    from gen_caravanserai import PIGMENTS as caravan
    from gen_wave3_camps import PAINT as camp
    from gen_wave4_civic import PAINT as civic_paint
    from gen_wave5_college import COLORS as college, SURFACE as college_surface
    from hero_royal import PROFILE as royal
    from royal_masonry import remove_buried_faces
    classic={'ashlar':'bbab90','creamstone':'e0cbae','mortar':'867e70','mossstone':'96947a',
             'dusk':'454042','slateblue':'46586a','lead':'596677','shale':'677985','bronze':'a47745',
             'lichen':'91935b','leaf':'70804d','strawshade':'ab7939','glass':'f0b05a'}
    paints={k:(value,royal[k]) for k,value in (basic|classic).items()}
    paints.update(camp|caravan|civic_paint)
    paints.update({k:(v,college_surface[k]) for k,v in college.items()})
    paints.update({'dust':('ae9776','earth'),'chalk':('c0ac8c','stone'),'meadow':('a19a70','earth'),
                   'shakehoney':('bd9564','wood'),'shakeoak':('aa8355','wood'),'shakeshade':('90724f','wood'),
                   'goldshake':('d8a153','wood'),'sunshake':('e2b361','wood'),'brownshake':('bd894b','wood'),
                   'clay':('ad6249','shingle'),'claylit':('be7755','shingle'),'claydark':('975642','shingle'),
                   'carved':('d6bf94','stone'),'creamstone':('d9c6a6','stone'),
                   'strawshade':('b58945','thatch'),'straw':('d7ad61','thatch'),'wheat':('efc97b','thatch'),
                   'team':('ffffff','team'),'window':('eec591','windowlight'),'amber':('efbf7b','windowlight'),
                   'coalglow':('f38138','coalglow'),'firegold':('ffc65a','firegold'),
                   'glassruby':('c85944','glassruby'),'glassblue':('608ca5','glassblue'),
                   'glasshoney':('edbb63','glasshoney')})
    paints.update(extra or {})
    remove_buried_faces(geometry)
    materials=palette({tag:p[0] for tag,p in paints.items()})
    model=geometry.object(name,materials,ao=True)
    # Retain the colour painted into the asset when a neutral preview uses its default livery.
    if 'team' in geometry.materials:
        materials['team'][0].node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.025,.077,.215,1)
    emissive={}
    emission={'windowlight':((.87,.47,.15),.40),'coalglow':((.96,.135,.015),.65),
              'firegold':((1,.55,.075),.90),'glassruby':((.57,.075,.047),.42),
              'glassblue':((.11,.36,.57),.36),'glasshoney':((.91,.53,.16),.48)}
    profiles=[paints[tag][1] for tag in geometry.materials]
    for key in set(profiles).intersection(emission):
        color,strength=emission[key]
        emissive[key]=make_pbr_material('MAT_'+key.upper(),(*color,1),roughness=.48,
                          emission_color=(*color,1),emission_strength=strength)
    finish_pbr(model,profiles,emissive_materials=emissive)
    return model


def harvest_bundle(g,x,y,h,phase):
    """A tied sheaf with a cinched waist, fanning ears and cut stalk ends."""
    spun(g,x,y,[(.115,.053),(.15,.057),(.115+.43*h,.027),(.115+.86*h,.062),
                (.115+h,.044)],8,['strawshade','straw','wheat','straw'],phase)
    spun(g,x,y,[(.105+.43*h,.029),(.123+.43*h,.031)],8,['cord'],phase)
    for i in range(5):
        a=i*tau/5+phase
        g.stick((x+.028*cos(a),y+.028*sin(a),.115+.49*h),
                (x+.061*cos(a),y+.061*sin(a),.115+h+.02*sin(a)),.011,'wheat',.008,n=4)


def granary(g):
    for x in (-.63,-.22,.22,.63):
        for y in (-.286,.50):
            spun(g,x,y,[(.076,.100),(.100,.119),(.237,.072),(.259,.067),
                        (.268,.128),(.306,.124),(.329,.089)],8,
                 ['mossstone','ashlar','stone','mossstone','creamstone','carved'],pi/8)
    g.box(0,.106,.329,1.49,.89,.079,'wood')
    for i in range(8):
        z=.440+i*.084
        wood=('shakeoak','oak','shakeshade','shakehoney')[i%4]
        for y in (-.290,.50):
            length=.775 if i%2 else .755
            g.stick((-length,y,z),(length,y,z),.109,wood,n=8)
        for x in (-.696,.696):
            g.stick((x,-.374+.021*(i%2),z),(x,.582-.021*(i%2),z),.107,wood,n=8)
    roof=Joinery()
    roof.front([(-.444,1.055),(.444,1.055),(0,1.522)],-.716,1.432,'oak')
    ridge_roof(roof,0,0,1.085,1.028,1.630,.462,'harvest')
    place(g,roof,0,.102,yaw=pi/2)
    # The front cross-gable brings the raised threshold and its heraldry into one silhouette.
    g.front([(-.244,1.023),(.244,1.023),(0,1.349)],-.499,.590,'shakeoak')
    ridge_roof(g,0,-.232,1.044,.586,.610,.335,'harvest')
    for x in (-.205,.205):
        g.stick((x,-.406,.349),(x,-.406,1.069),.071,'wood')
    g.box(0,-.354,.405,.369,.066,.592,'dark')
    for j in range(6):
        g.box((j-2.5)*.052,-.395,.422,.049,.030,.548,'oak' if j%2 else 'shakeoak')
    for z in (.49,.859):
        g.box(0,-.418,z,.305,.023,.032,'wood')
    g.stick((-.142,-.433,.522),(.142,-.433,.859),.036,'shakeshade')
    for sign in (-1,1):
        x=.513*sign
        for post in (-.183,.183):
            g.stick((x+post,-.657,.09),(x+post,-.657,.592),.044,'oak')
        for j in range(7):
            xx=x+(j-3)*.061
            g.solid([(xx+dx,y,z+off) for off in (0,.024) for dx,y,z in
                    ((-.029,-.690,.59),(.029,-.690,.59),(.029,-.317,.798),(-.029,-.317,.798))],
                    [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(3,0,4,7)],
                    'brownshake' if j%3==1 else 'goldshake')
        for j in range(4):
            harvest_bundle(g,x+(j-1.5)*.087,-.553+.035*(j%2),.293+.047*((j+1)%3),j+.4*sign)
    for j in range(5):
        clipped(g,0,-.814+j*.078,.078,.369,.101,.045+j*.059,'shakeoak' if j%2 else 'oak',.013)
    for x in (-.198,.198):
        for y,z in ((-.827,.113),(-.465,.363)):
            g.stick((x,y,z),(x,y,z+.222),.035,'oak')
        g.stick((x,-.845,.341),(x,-.441,.599),.034,'shakehoney')
    panel=[(-.113,1.256),(.113,1.256),(.110,1.009),(.001,.947),(-.108,1.009)]
    g.front(panel,-.527,.016,'team')
    g.stick((-.137,-.537,1.264),(.137,-.537,1.264),.022,'bronze',n=8)
    g.stick((0,-.543,.994),(0,-.543,1.212),.010,'wheat')
    for j in range(3):
        z=1.028+j*.043
        for s in (-1,1):
            g.front([(0,z),(.031*s,z+.009),(.061*s,z+.055),(.022*s,z+.048)],-.548,.008,'wheat')


# Guild, university and monastery

CIVIC_COLORS = {
    'honeyash': ('baa481', 'masonry'), 'suncut': ('e3cda2', 'masonry'),
    'coldash': ('9c9079', 'masonry'), 'coppermoss': ('668f80', 'bronze'),
    'cupric': ('49756c', 'bronze'), 'zodiac': ('263e47', 'armour'),
}


def _civic_stone(g,x,y,z,w,d,h):
    """The dressed faces share one solid core. Each projected stone has a narrow mortar bed."""
    from gen_guilds import panel
    g.box(x,y,z,w,d,h,'coldash')
    for length,cx,cy,angle in ((w,x,y-d/2,0),(w,x,y+d/2,pi),
                               (d,x+w/2,y,pi/2),(d,x-w/2,y,-pi/2)):
        wall=Joinery()
        rows=max(2,round(h/.158))
        cols=max(2,round(length/.265))
        for j in range(rows):
            cuts=[0]+[(i+(j%2)*.5)/cols for i in range(cols+1) if 0<i+(j%2)*.5<cols]+[1]
            for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
                lo,hi=(a-.5)*length+.005,(b-.5)*length-.005
                bot,top=z+h*j/rows+.004,z+h*(j+1)/rows-.005
                tint=('honeyash','ashlar','honeyash','lightstone','ashlar')[(i+3*j)%5]
                panel(wall,[(lo,-.002,bot),(hi,-.002,bot),(hi,-.002,top),(lo,-.002,top)],(0,-1,0),tint)
        place(g,wall,cx,cy,0,angle)


def _civic_window(g,x,y,z,w,h,angle=0,colors=('amber',)):
    """Moulded reveal, paired pointed lights, coloured heads and transom."""
    from gen_guilds import panel
    part=Joinery()
    def shape(r,bottom,top):
        shoulder=bottom+(top-bottom)*.63
        return [(-r,bottom),(r,bottom),(r,shoulder),(r*.69,shoulder+(top-shoulder)*.54),
                (0,top),(-r*.69,shoulder+(top-shoulder)*.54),(-r,shoulder)]
    outer=shape(w*.50,z,z+h)
    inner=shape(w*.408,z+.031,z+h*.90)
    part.front(outer,-.032,.038,'suncut')
    part.front(inner,-.038,.010,'dark')
    for i in range(2):
        shift=(i-.5)*w*.369
        light=shape(w*.162,z+.052,z+h*.77)
        panel(part,[(u+shift,-.041,v) for u,v in light],(0,-1,0),colors[i%len(colors)])
    panel(part,[(0,-.042,z+h*.88),(.063*w,-.042,z+h*.810),
                (0,-.042,z+h*.754),(-.063*w,-.042,z+h*.810)],(0,-1,0),'glasshoney')
    part.box(0,-.049,z+.040,.016,.023,h*.69,'suncut')
    part.box(0,-.048,z+h*.447,w*.76,.020,.015,'lead')
    part.box(0,-.026,z-.022,w+.049,.080,.030,'suncut')
    place(g,part,x,y,0,angle)


def _civic_gable(g,x,y,eave,w,d,rise,style='slate',angle=0,wall='honeyash'):
    part=Joinery()
    part.front([(-w/2,eave-.018),(w/2,eave-.018),(0,eave+rise)],-d/2,d,wall)
    ridge_roof(part,0,0,eave,w+.104,d+.107,rise+.025,style)
    place(g,part,x,y,0,angle)


def _guild_lights(g,x,y,z,w,h,angle=0):
    from gen_guilds import panel
    part=Joinery()
    part.box(0,-.002,z,w,.027,h,'wood')
    for col in (-1,1):
        for row in range(2):
            u=col*w*.235
            b=z+h*(.068+.454*row)
            panel(part,[(u-w*.198,-.017,b),(u+w*.198,-.017,b),(u+w*.198,-.017,b+.397*h),
                        (u-w*.198,-.017,b+.397*h)],(0,-1,0),'amber')
    part.box(0,-.025,z-.018,w+.046,.078,.028,'sap')
    for ix in (-1,1):
        for iz in (0,1):
            u=ix*w*.242
            b=z+h*(.09+.45*iz)
            for s in (-1,1):
                panel(part,[(u+s*w*.182,-.020,b+h*.194),(u,-.020,b),
                            (u,-.020,b+.011),(u+s*w*.182,-.020,b+h*.208)],
                      (0,-1,0),'oak')
    place(g,part,x,y,0,angle)


def _guild_framing(g,width,z,height,spans,x,y,angle=0):
    part=Joinery()
    for lev,thickness in ((0,.073),(.19,.050),(height-.033,.073)):
        part.box(0,0,z+lev,width+.038,.061,thickness,'wood')
    for j in range(spans+1):
        u=width*(j/spans-.5)
        part.box(u,0,z,.061,.072,height,'wood')
        if j<spans:
            pitch=width/spans
            for k in range(2):
                a=u+k*pitch/2
                for s in (-1,1):
                    lo,hi=(.055,.197) if s==1 else (.197,.055)
                    part.stick((a,-.014,z+lo),(a+pitch/2,-.014,z+hi),.025,'oak')
            part.stick((u,0,z-.142),(u,-.083,z+.012),.073,'wood')
    place(g,part,x,y,0,angle)


def _guild_emblem(g,x,y,z):
    from gen_guilds import panel
    from royal_masonry import spun
    def shieldface(w,h,yy,tag):
        pts=[(-.5,.5),(.5,.5),(.46,-.09),(.30,-.36),(0,-.56),(-.30,-.36),(-.46,-.09)]
        panel(g,[(x+w*u,yy,z+h*v) for u,v in pts],(0,-1,0),tag)
    shieldface(.436,.405,y,'brass')
    shieldface(.395,.359,y-.006,'team')
    yy=y-.014
    g.stick((x,yy,z-.116),(x,yy,z+.12),.028,'brass',n=6)
    g.stick((x-.147,yy,z+.047),(x+.147,yy,z+.074),.023,'brass',n=5)
    for s in (-1,1):
        u=x+s*.122
        for f in (-1,1):
            g.stick((u,yy,z+.063+s*.010),(u+f*.052,yy,z-.038+s*.010),.011,'brass',n=3)
        spun(g,u,yy,[(z-.077+s*.010,.013),(z-.062+s*.010,.041),
                     (z-.039+s*.010,.054)],8,['brass','brass'])
    g.box(x,yy,z-.117,.123,.024,.020,'brass')


def _merchants(g):
    from gen_guilds import panel
    from landmark6_carving import cloth, stairs
    from royal_masonry import opening
    # The upper storey cantilevers over a colonnade; the customer can walk under all three bays.
    _civic_stone(g,0,.17,.088,2.25,1.55,.856)
    clipped(g,0,-.788,.083,2.30,.481,.097,'ashlar',.026)
    stairs(g,0,-1.245,.079,.76,3,.070,.030)
    doorway(g,0,-.608,.169,.432,.694)
    for x in (-.773,.773):
        _civic_window(g,x,-.609,.279,.369,.475)
    for x in (-.734,0,.734):
        _civic_window(g,x,.949,.287,.202,.389,pi)
    for x in (-.745,0,.745):
        opening(g,x,-.978,.171,.315,.402,.252,.048,.208,True)
    for s in (-1,1):
        for yy in (-.232,.342,.749):
            _civic_window(g,s*1.126,yy,.286,.252,.409,s*pi/2)
    g.box(0,-.014,.927,2.38,1.96,.725,'plaster')
    for s in (-1,1):
        _guild_framing(g,2.38,.928,.724,3,0,-.014+s*.989,0 if s<0 else pi)
        _guild_framing(g,1.96,.928,.724,3,s*1.196,-.014,s*pi/2)
        for j in (-1,0,1):
            _guild_lights(g,j*.787,-.014+s*.993,1.166,.429,.358,0 if s<0 else pi)
            _guild_lights(g,s*1.195,j*.65-.014,1.178,.319,.353,s*pi/2)
    _civic_gable(g,0,.04,1.65,1.91,2.44,.641,'red',pi/2,'plaster')
    for s in (-1,1):
        end=Joinery()
        for k in (-1,0,1):
            u=k*.42
            end.box(u,0,1.66,.043,.061,.598-.298*abs(k),'wood')
        for j in (-1,1):
            end.stick((j*.91,0,1.672),(0,0,2.271),.044,'wood')
        place(g,end,s*1.223,.04,0,s*pi/2)
    for x,w,eave,rise,depth in ((0,.91,1.682,.693,.89),(-.84,.323,1.824,.249,.38),
                                (.84,.323,1.824,.249,.38)):
        front=-1.098 if x==0 else -.801
        g.box(x,front+depth/2,eave-.092,w,depth,.097,'plaster')
        _civic_gable(g,x,front+depth/2,eave,w,depth,rise,'red',wall='plaster')
        for s in (-1,1):
            g.stick((x+s*w*.50,front-.029,eave),(x,front-.029,eave+rise),.049,'wood')
        g.box(x,front-.026,eave-.009,.044,.05,rise,'wood')
        if x==0:
            _guild_lights(g,x,front-.028,eave+.039,.377,.256)
        else:
            _guild_lights(g,x,front-.028,eave-.043,.126,.114)
        g.pillar(x,front-.02,eave+rise+.033,.029,.010,.087,'brass',6)
    for xx in (-1.09,-.366,.366,1.09):
        cloth(g,xx,-1.009,.688,.115,.243,False)
    # The rear counting-room gable breaks the long ridge on the street's return elevation.
    rear=Joinery()
    rear.front([(-.402,1.64),(.402,1.64),(0,2.264)],0,.78,'plaster')
    for side in (-1,1):
        for row in range(4):
            for col in range(3):
                pts=[]
                for a,b in ((row,col),(row,col+1),(row+1,col+1),(row+1,col)):
                    pts.append((side*.445*a/4,b*.274-.032,2.300-.633*a/4+.013*(a-row)))
                panel(rear,pts,(side,0,1),('clay','claylit','claydark')[(row+2*col)%3])
        rear.stick((side*.426,-.041,1.658),(0,-.041,2.295),.048,'wood')
        rear.stick((side*.296,-.006,1.674),(side*.124,-.006,1.931),.036,'wood')
    rear.stick((0,-.023,1.647),(0,-.023,2.269),.043,'wood')
    _guild_lights(rear,0,-.034,1.710,.309,.206)
    place(g,rear,0,1.012,0,pi)
    _guild_emblem(g,0,-1.074,1.004)


def _clock(g,x,y,z,r,angle):
    from gen_guilds import panel
    from landmark6_carving import hoop
    part=Joinery()
    part.stick((0,.012,0),(0,.042,0),r*1.99,'zodiac',n=20)
    hoop(part,(0,0,0),(1,0,0),(0,0,1),r*.979,r*.078,'brass',20)
    for j in range(12):
        a=j*tau/12
        panel(part,[(k*r*cos(a+d),-.018,k*r*sin(a+d)) for k,d in
                    ((.72,-.044),(.88,-.052),(.88,.052),(.72,.044))],(0,-1,0),'brass')
    for a,length in ((pi*.36,.69),(pi*.85,.50)):
        part.stick((0,-.026,0),(length*r*cos(a),-.026,length*r*sin(a)),.015,'brass')
    place(g,part,x,y,z,angle)


def _belfry(g,x,y,z,span,h,spire,cross=False):
    from gen_royal import bell
    for a in (-1,1):
        for b in (-1,1):
            px,py=x+a*span*.38,y+b*span*.38
            g.box(px,py,z,.075,.075,h,'suncut')
            g.box(px,py,z+h*.67,.097,.095,.038,'lightstone')
            if cross:
                g.pillar(px,py,z+h-.045,.067,.008,.224,'suncut',4,pi/4)
    for s in (-1,1):
        for j in (-1,1):
            # Open port and pointed spandrel below the bell chamber cornice.
            for sideway in (False,True):
                port=Joinery()
                port.front([(j*span*.41,z+h*.62),(j*span*.41,z+h),
                            (0,z+h),(j*span*.16,z+h*.91)],-.03,.06,'honeyash')
                if sideway:
                    place(g,port,x+s*span*.38,y,0,s*pi/2)
                else:
                    place(g,port,x,y+s*span*.38)
    g.stick((x-span*.37,y,z+h*.77),(x+span*.37,y,z+h*.77),.057,'wood')
    bell(g,x,y,z+h*.244,span*.239)
    g.box(x,y,z+h-.018,span*1.05,span*1.05,.053,'suncut')
    rad=span*.78
    spun(g,x,y,[(z+h+.025,rad),(z+h+spire*.23,rad*.59),(z+h+spire,rad*.042)],4,
         ['slateblue','lead'],pi/4)
    for i in range(4):
        a=pi/4+i*pi/2
        u,v=cos(a),sin(a)
        g.stick((x+rad*u,y+rad*v,z+h+.029),(x+rad*.59*u,y+rad*.59*v,z+h+.23*spire),
                .024,'shale')
        g.stick((x+rad*.59*u,y+rad*.59*v,z+h+.23*spire),(x,y,z+h+spire),.019,'shale',.008)
    _civic_cross(g,x,y,z+h+spire,.161 if cross else .096)


def _civic_cross(g,x,y,z,size):
    g.stick((x,y,z-.015),(x,y,z+size),size*.126,'brass',n=5)
    g.stick((x-size*.33,y,z+size*.66),(x+size*.33,y,z+size*.66),size*.118,'brass',n=5)


def _observatory(g,x,y,z,r):
    rings=[(z,r*.82),(z+.076,r*.84),(z+.149,r*.84),(z+.173,r*1.015),
           (z+.20,r),(z+.271,r*.959),(z+.342,r*.825),(z+.410,r*.57),(z+.457,r*.17)]
    spun(g,x,y,rings,20,['honeyash','suncut','bronze','cupric','coppermoss','coppermoss',
                          'coppermoss','coppermoss'],pi/10)
    for j in range(10):
        a=j*tau/10+pi/10
        for (za,ra),(zb,rb) in zip(rings[4:],rings[5:]):
            g.stick((x+ra*cos(a),y+ra*sin(a),za+.003),(x+rb*cos(a),y+rb*sin(a),zb+.003),
                    .010,'brass' if j in (7,8) else 'cupric',n=3)
    g.pillar(x,y,z+.45,.035,.015,.09,'brass',8)


def _college(g):
    from landmark6_carving import cloth, stairs
    from royal_masonry import opening
    x,front=-.688,-1.056
    _civic_stone(g,x,0,.08,.897,2.108,1.24)
    _civic_gable(g,x,0,1.316,.899,2.11,.704)
    for s in (-1,1):
        for yy in (-.893,-.326,.288,.91):
            px=x+s*.481
            g.box(px,yy,.083,.127,.108,1.24,'honeyash')
            g.pillar(px,yy,1.305,.086,.013,.178,'suncut',4,pi/4)
        for yy in (-.613,-.005,.60):
            _civic_window(g,x+s*.451,yy,.728,.257,.489,s*pi/2)
    doorway(g,x,front-.012,.176,.350,.546)
    opening(g,x,front-.12,.166,.205,.301,.260,.054,.096,True)
    stairs(g,x,-1.321,.082,.612,3,.070,.035)
    _civic_window(g,x,front-.015,.813,.514,.800,colors=('glassblue','glasshoney'))
    for s in (-1,1):
        cloth(g,x+s*.334,front-.044,.493,.120,.486)
    _civic_cross(g,x,front,2.050,.118)
    # The rear library and its south-facing open cloister make two sides of the academic court.
    _civic_stone(g,.392,.882,.084,1.67,.471,.691)
    _civic_stone(g,.392,.694,.769,1.76,.882,.458)
    _civic_gable(g,.392,.694,1.218,.869,1.77,.377,'slate',pi/2)
    for u in (-.22,.205,.63,1.055):
        opening(g,u,.268,.09,.168,.342,.235,.037,.129,True)
        _civic_window(g,u,.249,.839,.173,.275)
    for u in (-.098,.412,.922):
        _guild_lights(g,u,1.138,.869,.203,.208,pi)
    _civic_window(g,x,1.059,.450,.293,.690,pi,('glassblue','glasshoney'))
    gallery=Joinery()
    for yy in (-.651,-.262,.127):
        opening(gallery,yy,0,.091,.154,.348,.189,.036,.093,True)
    place(g,gallery,-.019,.016,0,pi/2)
    g.box(-.144,-.250,.674,.347,1.424,.073,'suncut')
    _observatory(g,-.108,.724,1.541,.357)
    tx,ty=.994,-.270
    _civic_stone(g,tx,ty,.087,.46,.532,1.492)
    for z in (.282,1.105,1.568):
        g.box(tx,ty,z,.528,.576,.051,'suncut')
    doorway(g,tx,ty-.266,.231,.205,.371)
    stairs(g,tx,ty-.506,.082,.352,4,.060,.039)
    for dx,dy,a in ((0,-.268,0),(.231,0,pi/2)):
        _clock(g,tx+dx,ty+dy,1.374,.149,a)
    cloth(g,tx,ty-.286,.650,.144,.382)
    _belfry(g,tx,ty,1.603,.477,.365,.287)
    clipped(g,.383,-.421,.082,.511,.478,.108,'honeyash',.027)
    clipped(g,.383,-.421,.171,.459,.434,.028,'soil',.019)
    for j in range(7):
        a=j*tau/7
        g.pillar(.383+.136*cos(a),-.421+.109*sin(a),.193,.074,.046,.08+.031*(j%3),'lichen',7)
    return {'SOCKET_RALLY':(x,-1.292,.116)}


def _abbey(g):
    from gen_wave4_civic import rose
    from gen_guilds import panel
    from landmark6_carving import cloth, stairs
    from royal_masonry import opening
    x,y,fy=.092,.015,-.920
    _civic_stone(g,x,y,.084,1.16,1.87,1.336)
    _civic_gable(g,x,y,1.417,1.158,1.870,.616)
    for s in (-1,1):
        wall=x+s*.584
        out=wall+s*.311
        _civic_stone(g,(wall+out)/2,y,.080,.315,1.86,.571)
        lo,hi=fy-.047,y+.986
        g.solid([(wall+s*.007,lo,.925),(out+s*.04,lo,.664),(out+s*.04,hi,.664),(wall+s*.007,hi,.925),
                 (wall+s*.007,lo,.639),(out+s*.04,lo,.639),(out+s*.04,hi,.639),(wall+s*.007,hi,.639)],
                [(0,1,2,3),(0,4,5,1),(1,5,6,2),(2,6,7,3)],'slateblue')
        for j in range(3):
            f=(j+1)/4
            xx=wall+s*(.007+.344*f)
            zz=.925-.261*f
            g.stick((xx,lo,zz+.009),(xx,hi,zz+.009),.017,'lead')
        for j in range(4):
            yy=-.680+j*.458
            _civic_window(g,wall,yy,.941,.205,.412,s*pi/2,('glassblue','glasshoney'))
            _civic_window(g,out,yy,.230,.143,.304,s*pi/2,('glassruby','glasshoney'))
        for yy in (fy+.014,-.451,.021,.492,.931):
            xx=out+s*.046
            for z,w,h in ((.082,.155,.211),(.293,.125,.319),(.615,.11,.093)):
                g.box(xx,yy,z,w,.106,h,'honeyash' if z<.60 else 'suncut')
            g.stick((xx,yy,.662),(wall+s*.040,yy,1.313),.086,'ashlar',.064)
            g.box(wall+s*.013,yy,1.27,.116,.109,.196,'suncut')
    # A polygonal apsidal chapel closes the nave under a half-pyramidal chevet.
    outline=[(x+u,yy) for u,yy in ((-.48,.76),(.48,.76),(.48,.967),(.31,1.205),
                                    (0,1.311),(-.31,1.205),(-.48,.967))]
    g.horizontal(outline,.086,1.045,'honeyash')
    peak=(x,.838,1.543)
    for i,(a,b) in enumerate(zip(outline,outline[1:]+outline[:1])):
        panel(g,[(a[0],a[1],1.133),(b[0],b[1],1.133),peak],(0,0,1),'lead' if i%2 else 'slateblue')
        if i in (2,3,4):
            angle=atan2(b[1]-a[1],b[0]-a[0])
            _civic_window(g,(a[0]+b[0])/2,(a[1]+b[1])/2,.361,.171,.599,angle,('glassruby','glassblue'))
    stairs(g,x,-1.314,.082,.729,4,.066,.041)
    doorway(g,x,fy-.011,.244,.421,.628)
    for i in range(2):
        opening(g,x,fy-.079-.059*i,.229,.222+.047*i,.341,.292+.055*i,.044,.077,True)
    detail=Joinery()
    rose(detail,0,0,1.383,.286)
    paint={'glass':'glasshoney','rose_ruby':'glassruby','rose_lapis':'glassblue'}
    detail.materials[:]=[paint.get(t,t) for t in detail.materials]
    place(g,detail,x,fy-.064)
    for s in (-1,1):
        cloth(g,x+s*.400,fy-.064,.361,.145,.468)
        g.pillar(x+s*.537,fy+.012,1.419,.070,.005,.221,'suncut',4,pi/4)
    _civic_cross(g,x,fy,2.062,.181)
    tx,ty=-.754,-.695
    _civic_stone(g,tx,ty,.085,.438,.448,1.556)
    for z in (.228,.84,1.452,1.633):
        g.box(tx,ty,z,.487,.500,.047,'suncut')
    for dx,dy,a in ((0,-.226,0),(-.220,0,-pi/2),(.220,0,pi/2)):
        _civic_window(g,tx+dx,ty+dy,1.014,.121,.317,a,('zodiac',))
    _belfry(g,tx,ty,1.667,.457,.410,.634,True)


def civic(g,kind):
    if kind=='guild_hall':
        return _merchants(g)
    if kind=='university_west_europe_castle':
        return _college(g)
    return _abbey(g)

# End civic buildings
