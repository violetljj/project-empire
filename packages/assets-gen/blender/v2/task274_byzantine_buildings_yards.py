"""Workyards and country estates of the Bosphorus: aqueducts, vineyards and workshops."""
from math import cos, pi, sin, tau

from mesh import beam, box, mesh, plain, profile_z
from task274_byzantine_buildings import course


YARDS={"aqueduct_cistern","olive_estate","terraced_vineyard","farm","market","dock","mining_camp",
       "lumber_camp","mill","iron_rail_depot","archery_range","arsenal","barracks","blacksmith",
       "siege_workshop","stable","steam_foundry","theme_barracks","war_camp"}


def water(c):
    return plain("Green reflection in the still cistern",(.055,.222,.208),.25,.12)


def cistern(c):
    w,d=c.w,c.d
    for x in (-w*.247,w*.247):
        c.arch(x,d*.213,w*.38,.060,.414,.212)
    course("Open stone aqueduct channel",(0,d*.213,.898),(w*.963,.266,.107),c.stone)
    for sign in (-1,1):
        course("Coping alongside aqueduct water",(0,d*.213+sign*.125,.982),(w*.964,.051,.126),c.chalk)
    course("Narrow aqueduct stream",(0,d*.213,.967),(w*.966,.172,.029),water(c))
    for sign in (-1,1):
        course("Reservoir edge",(0,-d*.161+sign*d*.204,.158),(w*.794,.075,.191),c.stone)
        course("Reservoir parapet",(sign*w*.376,-d*.162,.158),(.074,d*.394,.193),c.chalk)
    course("Basin beneath the aqueduct",(0,-d*.16,.192),(w*.717,d*.374,.032),water(c))
    c.standard(w*.350,d*.14,.837,.18)


def canopy(x,y,z,rx,rz,seed,surface):
    rings=((.0,-1),(.78,-.56),(1,.12),(.76,.68),(.12,1))
    sides=9
    vertices=[]
    for row,(rad,h) in enumerate(rings):
        for i in range(sides):
            a=i*tau/sides+row*.075
            ripple=1+.128*sin(5*a+seed)+.069*cos(3*a+row+seed)
            vertices.append((x+rx*rad*ripple*cos(a),y+rx*.78*rad*ripple*sin(a),
                             z+rz*h+rad*rz*.16*sin(4*a+row)))
    faces=[]
    for row in range(len(rings)-1):
        for i in range(sides):
            a=row*sides+i;b=row*sides+(i+1)%sides
            faces.extend(((a,b,b+sides),(a,b+sides,a+sides)))
    mesh("Irregular sprays of grey-green leaves",vertices,faces,surface)


def estate(c,role):
    w,d=c.w,c.d
    leaf=plain("Olive leaves with sunlit silver backs",(.25,.325,.156),.88)
    pale=plain("Pale sun-facing leaf tips",(.35,.423,.221),.86)
    vine=plain("Deep green vine leaves on high summer cordons",(.137,.246,.079),.94)
    fruit=plain("Dark wine grapes",(.117,.052,.084),.8)
    if role=="olive_estate":
        for i,(xr,yr) in enumerate(((-.28,.29),(.24,.31),(-.28,-.093),(.22,-.16))):
            x,y=w*xr,d*yr
            beam("Gnarled olive trunk",(x-.042,y,.067),(x+.023,y+.021,.46),.097,.109,c.wood,bevel=.007)
            for j in range(3):
                a=j*2.11+i*.64;xx=x+.127*cos(a);yy=y+.135*sin(a)
                beam("Splayed olive bough",(x+.012,y,.275),(xx,yy,.526),.057,.055,c.wood,bevel=0)
                canopy(xx,yy,.59+.057*(j==1),.23,.162,a,leaf if j!=2 else pale)
        profile_z("Oil storage pithos",[(.09,.064),(.18,.17),(.19,.29),(.102,.40),(.091,.439)],
                  c.brick,center=(0,-d*.326),sides=12,cap=True)
        c.standard(-w*.38,-d*.266,.475,.144)
    elif role=="terraced_vineyard":
        for row in range(3):
            z=.16+.13*row
            y=d*(row*.29-.266)
            course("Retaining riser of a planted terrace",(0,y,z*.54),(w*.876,d*.253,z),c.stone)
            course("Soil bed",(0,y,z+.025),(w*.836,d*.21,.066),c.wood)
            # The vines are trained as one hanging curtain along each bank,
            # not round single crowns. Show daylight below the leafy cordon.
            for sign in (-1,1):
                beam("Tall end-post of the vineyard", (sign*w*.374,y,z+.050),
                     (sign*w*.393,y,z+.607),.060,.056,c.wood,bevel=0)
            for h in (.391,.525):
                course("Stretched trellis wire",(0,y,z+h),(w*.785,.025,.026),c.wood)
            for i in range(5):
                x=(i-2)*w*.171
                beam("Pruned vine stock",(x-.027,y,z+.055),(x+.027,y,z+.44),.049,.051,c.wood,bevel=0)
            for i in range(19):
                x=(i-9)*w*.039
                peak=z+.51+.057*sin(i*2.40+row)
                dx=w*(.030+.004*(i%3))
                mesh("Saw-toothed hanging vine leaves",
                     [(x-dx,y,z+.408),(x-dx*.45,y+.089,peak-.012),(x+dx*.36,y+.060,peak+.042),
                      (x+dx,y,z+.422),(x+dx*.54,y-.090,peak-.046),(x+dx*.10,y-.103,peak-.112),
                      (x-dx*.7,y-.062,peak-.074),(x,y,peak+.066)],
                     [(7,j,(j+1)%7) for j in range(7)]+[(6,5,4,3,2,1,0)],vine if i%3 else leaf)
                if i%3==0:
                    profile_z("Pendant dark grapes below the canopy",[(.038,z+.414),(.069,z+.377),(.058,z+.326),(.019,z+.274)],
                              fruit,center=(x,y-.108),sides=7,cap=True)
        c.standard(-w*.37,-d*.32,.529,.158)
    else:
        straw=plain("Gold awns on ripening wheat",(.61,.427,.181),.91)
        for row in range(5):
            y=d*(-.28+.134*row)
            course("Furrow of hoed soil",(0,y,.089),(w*.82,d*.086,.058),c.wood)
            for i in range(11):
                x=(i-5)*w*.073
                mesh("Forked heads of wheat",[(x-.052,y,.111),(x+.052,y,.111),(x+.083,y-.029,.306),
                     (x,y+.030,.328),(x-.079,y+.039,.265)],[(0,1,2),(0,1,3),(0,1,4)],straw)
        c.standard(w*.32,-d*.377,.395,.15)


def wheel(c,x,y,r):
    z=r+.128
    for i in range(10):
        a=tau*i/10;b=a+tau/10
        start=(x+r*cos(a),y,z+r*sin(a))
        end=(x+r*cos(b),y,z+r*sin(b))
        beam("Mortised mill wheel rim",start,end,.045,.064,c.wood,bevel=0)
        beam("Driven spoke",(x,y,z),start,.038,.045,c.wood,bevel=0)
        course("Lift paddle",start,(.065,.147,.071),c.wood)


def landing(c):
    w,d=c.w,c.d
    course("Shallow water at the harbour",(0,-d*.162,.072),(w*.99,d*.628,.025),water(c))
    for side in (-1,1):
        x=side*w*.276
        for j in range(9):
            y=d*(.145-.069*j)
            course("Individual landing plank",(x,y,.202),(w*.229,d*.065,.059),c.wood)
        for j in range(3):
            course("Shipping bollard",(x+w*.091,d*(-.39+.241*j),.267),(.088,.084,.274),c.wood)
    c.hall(-w*.141,d*.30,w*.52,d*.276,.553)
    beam("Hanging cargo yard",(w*.248,d*.31,.06),(w*.248,d*.31,1.03),.089,.091,c.wood)
    beam("Cargo boom",(w*.248,d*.31,.954),(w*.045,-d*.08,.887),.065,.070,c.wood)
    c.standard(w*.244,d*.264,.934,.175)


def workshop(c,role):
    w,d=c.w,c.d
    if role in {"blacksmith","steam_foundry"}:
        c.hall(-w*.206,d*.197,w*.48,d*.381,.63)
        x,y=w*.233,d*.150
        size=.32 if role=="blacksmith" else .439
        for low,high,rb,rt in ((.06,.33,1,.92),(.33,.62,.91,.70),(.62,1,.69,.49)):
            profile_z("Brick furnace at the yard edge",[(size*rb,low),(size*rt,high)],
                      c.brick,center=(x,y),sides=10,cap=True)
        c.arch(x,y-size*.82,size*.78,.06,.215,.086)
        course("Orange opening beneath the arch",(x,y-size*.87,.228),(size*.55,.042,.216),
               plain("Fire behind the kiln throat",(.531,.111,.031),.72))
        if role=="steam_foundry":
            wheel(c,-w*.18,-d*.207,.26)
        else:
            course("Anvil base",(-w*.1,-d*.211,.163),(.22,.19,.190),c.wood)
            course("Iron anvil face",(-w*.1,-d*.21,.292),(.344,.179,.069),c.dark)
    elif role in {"mill","iron_rail_depot"}:
        c.hall(-w*.160,d*.187,w*.56,d*.44,.68)
        if role=="mill":
            wheel(c,w*.185,-d*.035,min(.391,w*.166))
            course("Millrace under paddles",(w*.189,-d*.04,.09),(w*.398,d*.426,.034),water(c))
        else:
            for s in (-1,1):
                course("Timber skidway",(.215*w+s*.12,-.03*d,.165),(.057,d*.80,.065),c.wood)
            for i in range(5):
                course("Transfer sleepers",(w*.215,-d*.31+d*.142*i,.120),(.419,.081,.056),c.stone)
    elif role in {"arsenal","siege_workshop"}:
        c.hall(-w*.133,d*.201,w*.62,d*.383,.68)
        if role=="arsenal":
            # A high, windowless vaulted store beside the low inventory shed.
            x,y=w*.245,d*.193
            course("Strengthened central store",(x,y,.60),(w*.292,d*.382,1.07),c.stone)
            for z in (.38,.87,1.12):
                course("Raised copper bands around the store",(x,y,z),(w*.308,d*.40,.057),c.gold)
            c.dome(x,y,1.132,w*.138)
            for j in range(3):
                xx=w*(j*.211-.21)
                for i in range(3):
                    course("Iron-bound crates in the arsenal court",(xx,-d*.214,.156+i*.13),(.35-.037*i,.28,.117),c.wood)
                course("Bronze marked crate spine",(xx,-d*.268,.311),(.036,.036,.352),c.gold)
        else:
            for s in (-1,1):
                beam("Raking yard hoist leg",(w*.25+s*.245,-d*.235,.067),(w*.25,-d*.165,.807),.079,.077,c.wood)
            beam("Yard hoist boom",(w*.18,-d*.15,.768),(w*.34,-d*.355,1.011),.067,.071,c.wood)
            for i in range(4):
                course("Long timbers under the hoist",(0,-d*.33+i*.085,.115),(w*.413,.062,.071),c.wood)
    else:
        raise KeyError(role)
    c.standard(-w*.291,-d*.002,.607,.16)


def yard(c,role):
    w,d=c.w,c.d
    if role=="aqueduct_cistern":
        return cistern(c)
    if role in {"olive_estate","terraced_vineyard","farm"}:
        return estate(c,role)
    if role=="dock":
        return landing(c)
    if role in {"arsenal","blacksmith","iron_rail_depot","mill","siege_workshop","steam_foundry"}:
        return workshop(c,role)
    if role=="market":
        for j,(x,y) in enumerate(((-.245,.22),(.207,.253),(-.19,-.23),(.26,-.164))):
            xx,yy=w*x,d*y
            c.hall(xx,yy,w*.30,d*.28,.326)
            for i in range(3):
                course("Small stalls of coloured fruit and bread",(xx+w*.067*(i-1),yy-d*.15,.185),
                       (.126,.123,.096),c.brick if i%2 else c.gold)
        c.standard(-w*.307,-d*.358,.489,.163)
        return
    if role=="archery_range":
        # A long open-sided gallery and its target line, not another barracks.
        for side in (-1,1):
            for i in range(4):
                x=w*(i*.192-.324);y=d*(.228+side*.105)
                course("Shooting shelter oak post",(x,y,.367),(.069,.076,.598),c.wood)
        c.roof(-w*.035,d*.228,w*.73,d*.27,.686,.173)
        for i in range(3):
            course("Shadowed hurdle backing the archers",(w*(i*.195-.22),d*.322,.299),
                   (w*.194,.057,.313),c.wood)
    elif role=="barracks":
        c.hall(-w*.155,d*.225,w*.55,d*.355,.60)
        # Gated muster yard with a single white watch tower.
        from task274_byzantine_buildings_defense import tower
        tower(c,w*.229,d*.147,w*.243,d*.283,1.09)
        c.arch(w*.186,-d*.191,w*.22,.064,.433,.176)
        course("Low masonry mustering wall",(-w*.155,-d*.191,.227),(w*.44,.14,.325),c.stone)
    else:
        c.hall(-w*.133,d*.204,w*.61,d*.397,.563 if role in {"lumber_camp","mining_camp","war_camp"} else .717)
    if role in {"archery_range","theme_barracks","barracks","war_camp"}:
        for i in range(3 if role!="war_camp" else 2):
            x=(i-1)*w*.21; y=-d*.237
            if role=="archery_range":
                beam("Foot of woven straw butt",(x,y,.068),(x,y+.044,.46),.045,.067,c.wood)
                for width,depth,z,mat in ((.261,.088,.423,c.wood),(.163,.025,.426,c.chalk),(.069,.025,.433,c.brick)):
                    course("Painted target panels",(x,y-depth*.1-.065*(width<.2)-.014*(width<.1),z),
                           (width,depth,width),mat)
            else:
                beam("Drill-court standard",(x,y,.06),(x,y,.525),.041,.044,c.wood)
                course("Issued shields by the barracks",(x,y-.037,.292),(.164,.066,.237),c.brick if i%2 else c.stone)
        if role=="theme_barracks":
            c.arch(w*.225,d*.048,w*.23,.069,.557,.141)
            c.standard(w*.214,d*.009,.516,.183)
    elif role=="stable":
        for j in range(3):
            x=w*(j*.151-.08)
            course("Horse-stall partition",(x,-d*.103,.288),(.043,d*.33,.37),c.wood)
        course("Water trough",(.193*w,-d*.260,.15),(w*.34,.142,.124),c.stone)
        c.roof(.132*w,-d*.057,w*.543,d*.285,.633,.133)
    elif role=="mining_camp":
        for i in range(8):
            x=w*(-.255+.068*i); y=-d*.221+.056*sin(i*2)
            profile_z("Broken ore and stone",[(.114,.066),(.121,.126),(.040,.197+.030*(i%3))],
                      c.stone,center=(x,y),sides=5,cap=True)
        beam("Yard lifting tripod",(w*.252,d*.185,.064),(w*.243,-d*.133,.718),.069,.069,c.wood)
        beam("Yard lifting tripod",(w*.361,-d*.188,.064),(w*.243,-d*.133,.718),.069,.069,c.wood)
    elif role=="lumber_camp":
        for i in range(6):
            y=-d*.39+d*.083*i
            beam("Long hewn timbers awaiting cartage",(-w*.29,y,.130),(w*.34,y+.019,.13),
                 .078,.093,c.wood,bevel=.007)
    c.standard(-w*.262,d*.005,.596,.166)
