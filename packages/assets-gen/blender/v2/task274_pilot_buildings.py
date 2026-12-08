"""Frostwolf's shoreline hall and Solaris's rising limestone and farm terraces."""
from functools import partial
from math import cos, sin, tau

from building_fittings import banner, foundation, team_cloth
from mesh import beam, box, material, mesh, plain, tube
from task241.identity_centers_forms import gable
from task271_desert_kit import wall


def shield(x,y,z,radius,angle,wood,iron):
    def ring(r,depth):
        return [(x+r*cos(tau*i/14)*cos(angle)+depth*sin(angle),
                 y+r*cos(tau*i/14)*sin(angle)-depth*cos(angle),
                 z+r*sin(tau*i/14)) for i in range(14)]
    hull=[*ring(radius,0),*ring(radius*.99,.04),*ring(radius*.81,.053)]
    edges=[(14*j+i,14*j+(i+1)%14,14*(j+1)+(i+1)%14,14*(j+1)+i)
           for j in range(2) for i in range(14)]
    mesh("Rim of pitch-lined plank shield",hull,edges,wood)
    mesh("Owner's painted circular shield",hull[28:], [tuple(range(14))],team_cloth())
    boss=mesh("Forged shield boss",ring(.040,.061),[tuple(range(14))],iron)
    return boss


def bulged_stave_wall(name,x,y,width,thickness,foot,mat,*,height=.65):
    # Convex plank wall: outboard at the waist, tucked under eave and sill.
    rings=((.0,0),(.17,.066),(.40,.083),(.65,.012))
    pts=[(x+sx*width/2,y+sy*thickness/2-amount,foot+z*height/.65)
         for z,amount in rings for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    quads=[(4*k+i,4*k+(i+1)%4,4*(k+1)+(i+1)%4,4*(k+1)+i)
           for k in range(3) for i in range(4)]
    return mesh(name,pts,[(3,2,1,0),*quads,(12,13,14,15)],mat)


def carved_crossheads(x,y,mat):
    # Paired finials follow the bargeboards and face away from one another.
    profile=((.09,1.74),(.15,1.96),(.29,2.035),(.40,1.99),(.45,1.919),
             (.36,1.917),(.411,1.884),(.309,1.880),(.243,1.842),(.197,1.734))
    for side in (-1,1):
        vertices=[(x+dx,y+side*a,z) for dx in (-.028,.028) for a,z in profile]
        n=len(profile)
        faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
        faces.extend((j,n+j,n+(j+1)%n,(j+1)%n) for j in range(n))
        if side<0:
            faces=[tuple(reversed(f)) for f in faces]
        mesh("Split dragon-head rake carving",vertices,faces,mat)


def mead_hall(fp,work):
    soil=material("terrain_talus")
    stone=material("stone_rough")
    plank=material("wood_old_planks")
    bark=material("wood_bark")
    shingle=material("wood_shingles")
    turf=material("terrain_grass")
    iron=material("metal_iron")
    shade=plain("Hearth-lit doorway recess",(.021,.017,.013),1.)
    foundation("Uneven shoreline court",fp,.075,soil)
    base=.16
    wall("Battered granite hall foot",0,.16,2.66,1.54,.057,base,stone,taper=.065)
    # The entrance is a real recessed bay between the staves.
    for s in (-1,1):
        bulged_stave_wall("Convex seaward staves",s*.73,-.56,.97,.139,base,plank)
        box("End wall of split staves",(s*1.21,.16,.49),(.137,1.43,.68),plank,bevel=.015)
    bulged_stave_wall("Curved leeward staves",0,.82,2.44,.108,base,plank)
    box("Opaque back of central hearth",(0,.30,.48),(1.10,.11,.67),shade)
    box("Stone threshold to open bay",(0,-.68,.137),(.73,.58,.145),stone,bevel=.025)
    for y in (-.60,.82):
        for j,x in enumerate((-1.22,-.84,-.47,-.27,.27,.47,.84,1.22)):
            beam("Hand split upright", (x,y,.14),(x-.015*sin(2*j),y,.88),.082,.083,bark,bevel=.010)
        beam("Continuous wind tie",(-1.26,y,.817),(1.26,y,.817),.091,.111,bark)
    for x in (-1.28,1.28):
        carved_crossheads(x,.14,bark)
        for side in (-1,1):
            beam("Crossed gable rakes",(x,.14+side*.884,.775),(x,.14-side*.140,1.92),.079,.092,bark)
    gable("Pitch-dark split roof deck",(0,.14),2.69,1.88,.823,.859,shingle,upsweep=.188)
    gable("Cut turf blanket",(0,.14),2.52,1.80,.965,.792,turf,upsweep=.188)
    ridge=[(x,.14,1.737+.209*(abs(x)/1.39)**1.8) for x in (-1.39,-1.04,-.69,-.35,0,.35,.69,1.04,1.39)]
    tube("Bent keel-like ridge timber",ridge,.055,plank,sides=7)
    for index,x in enumerate((-.98,-.68,.68,.98)):
        shield(x,-.693,.53+sin(index*4)*.035,.143,0,bark,iron)
    for side in (-1,1):
        for j in range(4):
            x=side*(1.25+.042*sin(j*4))
            y=-.58+.43*j
            box("Stone courses with split edges",(x,y,.119),(.22,.29,.14+.04*cos(j*3)),stone,bevel=.027)


def pyramid(stage,fp,work,*,bare_base=False):
    cut=material("stone_limestone")
    seam=material("stone_ashlar")
    chalk=material("plaster_lime")
    ink=plain("Doorway into unlit temple",(.024,.020,.016),.97)
    terra=plain("Ground iron-oxide stuc",(.55,.069,.029),.89)
    blue=plain("Turquoise mineral inlay",(.035,.43,.319),.82)
    ochre=plain("Yellow ground around the altar",(.66,.34,.035),.82)
    foundation("Weight-bearing limestone precinct",fp,.162,seam)
    box("Wide talus-cut stone socle",(0,.19,.158),(2.79,2.37,.143),seam,bevel=.018)
    origin_y=.23
    for i in range(stage):
        width=2.69-i*.520
        depth=2.29-i*.393
        floor=.147+i*.333
        ceiling=floor+.333
        wall("Battered stone terrace",0,origin_y,width,depth,floor,ceiling,cut,taper=.047)
        box("Drip edge on separate stone course",(0,origin_y,ceiling-.022),(width-.030,depth-.030,.067),chalk,bevel=.013)
        # Full-length applied mineral bands continue around each return.
        y=origin_y-depth/2
        for n,(mat,ht) in enumerate(((terra,.040),(ochre,.028),(blue,.036))):
            rim_width=width-.039+n*.021
            rim_depth=depth-.041+n*.018
            z=ceiling-.063-n*.034
            box("Wraparound band of mineral stuc",(0,origin_y,z),
                (rim_width,rim_depth,ht),mat,bevel=0)
        for side in (-1,1):
            for n in range(3):
                x=side*(.47+(.12+n*.15)*(width-.65)/2)
                box("Stepped turquoise fret tile",(x,y-.018,ceiling-.041),(.071,.027,.036),blue,bevel=0)
    level=.147+stage*.333
    crown=2.69-(stage-1)*.520
    step_count=4*stage
    y_back,run,rise_from=.17,1.50,.147
    nosing_offset,tread_depth=.065,.154
    rail_front,rail_back,rail_top=-1.40,.173,level+.134
    if bare_base:
        # Terminate at the front lip of the first terrace, not the upper shrine.
        # Four treads fill the apron between the precinct and the plaster coping.
        y_back,run,rise_from=-.875,.548,.162
        level=.4915
        nosing_offset=run/(2*step_count)
        tread_depth=run/step_count+.004
        rail_front,rail_back,rail_top=y_back-run,y_back,level+.072
    for step in range(step_count):
        end=y_back-run*(1-step/step_count)
        z=rise_from+(level-rise_from)*(step+1)/step_count
        box("Individual worn stair nosing",(0,end+nosing_offset,(z+.071)/2),
            (.66,tread_depth,z-.071),cut if step%4 else seam,bevel=0)
    for x in (-.413,.413):
        # The sloping wall has exposed stone sides and a separately capped top.
        verts=[(x+s*.081,y,z) for s in (-1,1)
               for y,z in ((rail_front,.145),(rail_back,.145),(rail_back,rail_top),(rail_front,.286))]
        mesh("Solid raised stair balustrade",verts,
             [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],cut,bevel=.011)
        beam("Cap of the stair balustrade",(x,rail_front,.295),(x,rail_back,rail_top+.014),
             .185,.073,ochre,bevel=.008)
        box("Pigmented foot of stair",(x,-1.30,.138),(.185,.23,.155),terra,bevel=.011)
    if stage==1 and not bare_base:
        box("Low sacrificial table with corners",(0,.31,level+.128),(.64,.57,.255),chalk,bevel=.014)
        box("Mineral lip of the altar",(0,.30,level+.258),(.73,.66,.055),ochre,bevel=.008)
    elif stage>1:
        w=min(crown-.365,.97)
        for side in (-1,1):
            box("Pier of the open ritual chamber",(side*w*.39,.31,level+.247),(.17,.66,.491),chalk,bevel=.016)
            box("Red mineral jamb",(side*w*.39,-.029,level+.245),(.12,.023,.40),terra,bevel=.005)
        box("Inner stepped shrine panel",(0,.489,level+.231),(w-.16,.085,.442),ink)
        for j,(ww,h) in enumerate(((w+.112,.472),(w+.198,.529),(w+.127,.596))):
            box("Projecting temple cornice",(0,.31,level+h),(ww,.78-.052*j,.065),
                chalk if j!=1 else terra,bevel=.011)
        for side in (-1,1):
            box("Raised fret silhouette above the roof",(side*.191,.16,level+.722),
                (.151,.147,.223),cut,bevel=.009)
            box("Fret ear", (side*.255,.160,level+.780),(.190,.160,.070),chalk,bevel=.009)
    banner("meso_sun",work,(-.76,-1.07,.59),.34,.40,support="wood_old_planks",floor=.075)


def farm(fp,work):
    soil=material("terrain_dirt_road")
    rock=material("stone_limestone")
    base=material("terrain_talus")
    water=plain("Upland irrigation channel",(.073,.192,.168),.40)
    leaves=plain("Maize leaves",(.17,.33,.055),.85)
    pale=plain("Maize tops in afternoon sun",(.275,.342,.075),.76)
    w,d=fp
    banks=((-.5*d,.018),(-.35*d,.067),(-.10*d,.23),(.19*d,.42),(.5*d,.586))
    # The cut banks become continuous ground on both sides and behind the
    # terraces. Preserve flat source origin at the downhill toe.
    verts=[]
    for y,z in banks:
        verts.extend(((-w/2,y,0),(-w/2,y,z-.012),(-w*.427,y,z+.015),
                      (w*.428,y,z+.014),(w/2,y,z-.012),(w/2,y,0)))
    faces=[(6*i+j,6*i+j+1,6*(i+1)+j+1,6*(i+1)+j) for i in range(4) for j in (0,1,3,4)]
    faces.extend(((0,1,2,3,4,5),(29,28,27,26,25,24),(0,5,29,24)))
    for i in range(4):
        a=6*i
        faces.append((a+2,a+3,a+9,a+8))
    mesh("Continuous cut slope and earth shoulders",verts,faces,base)
    for tier in range(3):
        y=-.884+.83*tier
        z=.13+.203*tier
        dx=(.12,-.05,-.19)[tier]
        wall("Retaining wall with pale dress stones",dx,y,2.42,.89,.047,z,rock,taper=.045)
        box("Damp tilth", (dx,y+.026,z+.018),(2.30,.71,.042),soil,bevel=.012)
        box("Narrow in-slope irrigation", (dx-.94,y,z+.046),(.121,.711,.014),water,bevel=.004)
        for j in range(7):
            x=dx-1.02+.315*j
            box("Alternating retaining header", (x,y-.441,z-.071+.013*sin(j*4)),
                (.304,.064,.115),rock,bevel=.012)
        for line in (-.19,.07,.28):
            verts=[];faces=[]
            for j in range(10):
                cx=dx-.72+.178*j
                cy=y+line+.018*sin(j*6)
                tall=.165+.053*cos(j+line*3-tier)
                for i in range(3):
                    n=len(verts); a=i*tau/3+j*.697
                    u,v=.115*cos(a),.106*sin(a)
                    verts.extend(((cx,cy-.018,z+.041),(cx,cy+.018,z+.041),
                                  (cx+u,cy+v,z+tall),(cx,cy,z+tall*.84)))
                    faces.extend(((n,n+1,n+2,n+3),(n+3,n+2,n+1,n)))
            mesh("Upland maize blowing at different heights",verts,faces,pale if tier==2 else leaves)
        for j in range(3):
            box("Rough switchback step on the outside", (1.13,y-.235+.23*j,z-.146+.065*j),
                (.262,.286,.116),rock,bevel=.019)
    banner("meso_sun",work,(.92,.87,.93),.295,.33,support="wood_old_planks",floor=.535)


pyramid_1=partial(pyramid,1)
pyramid_2=partial(pyramid,2)
pyramid_3=partial(pyramid,3)
pyramid_4=partial(pyramid,4)
