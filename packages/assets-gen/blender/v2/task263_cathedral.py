"""Aegis wonder: a twin-towered cathedral with a high crossing and flying buttresses."""

from math import acos, cos, pi, sin, tau

from building_fittings import banner
from mesh import mesh, plain, profile_z
from task263_castle import stone_courses
from task263_eco import prism
from task263_west_military import block, octagonal_course, timber, yard
from west_europe import SLATE, STONE, WOOD


LIME = "stone_limestone"
LEAD = "metal_iron"
COPPER = "metal_copper"


def offset(origin, axis, along=0, out=0):
    x,y = origin
    dx,dy = axis
    return x+dx*along+dy*out, y+dy*along-dx*out


def ogive(radius, floor, spring):
    # Two circular arcs spring from vertical jambs and meet at a pointed crown.
    sweep = acos(.55/1.55)
    left = [(radius*(.55-1.55*cos(sweep*i/7)),spring+radius*1.55*sin(sweep*i/7))
            for i in range(8)]
    return [(-radius,floor),*left,*[(-x,z) for x,z in reversed(left[:-1])],(radius,floor)]


def molding(origin, axis, inner, outer, depth, surface):
    """Extrude a continuous open arch ring; the space below the intrados stays empty."""
    verts = []
    for (u,z),(v,h) in zip(inner,outer,strict=True):
        for s,level,front in ((u,z,-depth/2),(v,h,-depth/2),(v,h,depth/2),(u,z,depth/2)):
            verts.append((*offset(origin,axis,s,front),level))
    faces = [(3,2,1,0),tuple(range(len(verts)-4,len(verts)))]
    for i in range(0,len(verts)-4,4):
        faces.extend((i+j,i+(j+1)%4,i+4+(j+1)%4,i+4+j) for j in range(4))
    mesh("Chiselled continuous archivolt",verts,faces,surface)


def lancet(origin, axis, base, spring, radius, *, door=False, open_light=False):
    opening = ogive(radius,base,spring)
    frame = ogive(radius+.058,base-.015,spring)
    if not open_light:
        glazing = WOOD if door else plain("Deep smoky cathedral glazing",(.055,.088,.095),.41,.12)
        prism("Oak leaves" if door else "Recessed leaded glass",opening,origin,axis,.043,glazing)
    molding(offset(origin,axis,out=.028),axis,opening,frame,.112,LIME)
    if not door:
        face = offset(origin,axis,out=.073)
        fork = spring-.07
        timber("Cut stone central mullion",(*face,base),(*face,fork),.031,surface=LIME)
        for sign in (-1,1):
            end = offset(face,axis,sign*radius*.62)
            timber("Fork of the window tracery",(*face,fork),(*end,spring+radius*.49),.027,surface=LIME)
    else:
        inner = offset(origin,axis,out=.03)
        for z in (base+.19,spring-.095):
            for s in (-1,1):
                a = offset(inner,axis,s*radius*.86)
                b = offset(inner,axis,s*radius*.32)
                timber("Raised strap hinge",(*a,z),(*b,z),.031,.024,LEAD)


def hall(center, axis, width, length, eaves, rise):
    """Complete pitched body with overhanging roof and moulded eave courses."""
    x,y = center
    transverse = bool(axis[1])
    w,d = (length,width) if transverse else (width,length)
    block("Hewn rubble plinth",(x,y,.25),(w+.13,d+.13,.37),"stone_rough")
    prism("Cut-stone gabled hall",[(-width/2,.39),(width/2,.39),(width/2,eaves),
          (0,eaves+rise),(-width/2,eaves)],center,axis,length,STONE)
    block("Weathering below the eaves",(x,y,eaves-.11),(w+.08,d+.08,.12),LIME)
    for side in (-1,1):
        slope = [(0,eaves+rise+.06)]
        for f in (.30,.53,.76,1.):
            span = side*(width/2+.12)*f
            z = eaves+rise+.06-(rise+.11)*f
            slope.extend(((span,z+.026),(span+side*.008,z)))
        shape = slope+[(slope[-1][0],slope[-1][1]-.085),(0,eaves+rise-.026)]
        prism("Lapped neutral slate slope",shape,center,axis,length+.16,SLATE)
    block("Lead ridge roll",(x,y,eaves+rise+.076),
          (length+.21,.075,.059) if transverse else (.075,length+.21,.059),LEAD)


def rosette(origin, axis, z, radius):
    """Bronze radial tracery, an outer stone ring and individual amber glass lights."""
    glass = plain("Muted amber west window",(.195,.113,.049),.44,.10)
    circle = [(radius*cos(tau*i/32),z+radius*sin(tau*i/32)) for i in range(32)]
    prism("Glazed roundel",circle,origin,axis,.054,glass)
    outer = [(u*1.19,z+(h-z)*1.19) for u,h in circle]
    molding(offset(origin,axis,out=.059),axis,circle+[circle[0]],outer+[outer[0]],.10,LIME)
    for i in range(8):
        a = tau*i/8
        pos = lambda d: (*offset(origin,axis,radius*d*cos(a),.069),z+radius*d*sin(a))
        timber("Rose window spoke",pos(.12),pos(.98),radius*.067,surface=LIME)
    center = [(u*.24,z+(h-z)*.24) for u,h in circle]
    edge = [(u*.32,z+(h-z)*.32) for u,h in circle]
    molding(offset(origin,axis,out=.079),axis,center+[center[0]],edge+[edge[0]],.049,COPPER)


def broach_spire(x,y,radius,base,height):
    # The wide double skirt steps back into a steep octagonal needle.
    octagonal_course("Eight slate faces of the broach spire",x,y,
                     [(radius,radius,base-.07),(radius*1.035,radius*1.035,base),
                      (radius*.75,radius*.75,base+height*.15),
                      (radius*.27,radius*.27,base+height*.67),
                      (.050,.050,base+height)],SLATE)
    for i in range(8):
        a = tau*(i+.5)/8
        p = (x+.75*radius*cos(a),y+.75*radius*sin(a),base+.15*height)
        q = (x+.27*radius*cos(a),y+.27*radius*sin(a),base+.67*height)
        t = (x+.05*cos(a),y+.05*sin(a),base+height)
        timber("Lead hip of the spire",p,q,.023,surface=LEAD)
        timber("Lead ridge descending from the finial",q,t,.016,surface=LEAD)
    top = base+height
    profile_z("Civic finial",[(.070,top-.03),(.052,top+.045),(.074,top+.079),
              (.039,top+.135),(.008,top+.235)],COPPER,center=(x,y),sides=10,cap=True)


def west_tower(x, review):
    y = -2.17
    stone_courses("Stepped stone base of western tower",x,y,
                  [(1.55,1.63,.09,.09),(1.55,1.63,.48,.09),(1.34,1.40,.64,.065)],"stone_rough")
    stone_courses("Massive westwork tower",x,y,
                  [(1.34,1.40,.58,.062),(1.28,1.34,3.73,.055)],STONE)
    for floor in (1.30,2.62,3.56):
        stone_courses("Tower string and drip course",x,y,
                      [(1.31,1.37,floor,.052),(1.43,1.48,floor+.065,.062),
                       (1.40,1.45,floor+.126,.059)],LIME)
    for sx in (-1,1):
        for sy in (-1,1):
            xx,yy = x+sx*.57,y+sy*.60
            stone_courses("Quoin and clustered westwork pier",xx,yy,
                          [(.35,.37,.11,.040),(.35,.37,1.51,.040),
                           (.23,.25,1.66,.035),(.23,.25,3.70,.035)],LIME)
            block("Belfry pier",(xx,yy,4.12),(.22,.23,.86),STONE)
            block("Belfry pier capital",(xx,yy,4.37),(.31,.31,.09),LIME)
    for axis in ((1,0),(-1,0),(0,1),(0,-1)):
        face = offset((x,y),axis,out=.594)
        lancet(face,axis,3.78,4.21,.44,open_light=True)
        if axis == (1,0) or axis == (0,(1 if x>0 else -1)):
            face = offset((x,y),axis,out=.696)
            for u in (-.229,.229):
                lancet(offset(face,axis,u),axis,2.82,3.14,.145)
    stone_courses("Octave of carved tower overhangs",x,y,
                  [(1.33,1.39,4.79,.060),(1.49,1.52,4.89,.072),
                   (1.49,1.52,4.99,.072)],LIME)
    for sx in (-1,1):
        for sy in (-1,1):
            xx,yy = x+sx*.615,y+sy*.63
            octagonal_course("Pinnacle on tower corner",xx,yy,
                             [(.147,.147,4.97),(.147,.147,5.18),(.16,.16,5.20),(.015,.015,5.55)],LIME)
    broach_spire(x,y,.782,5.00,1.05)
    banner("west_europe",review,(x,y-.77,2.65),.45,.91)


def outer_aisle(side):
    near,far = 1.24,2.53
    base_z = .12
    section = [(side*near,base_z),(side*far,base_z),(side*far,1.72),(side*near,2.53)]
    prism("Vaulted side aisle",section,(0,-.03),(1,0),4.88,STONE)
    roof = [(side*(near-.03),2.62),(side*(far+.09),1.79),
            (side*(far+.09),1.69),(side*(near-.03),2.50)]
    prism("Continuous leaded lean-to roof",roof,(0,-.03),(1,0),5.00,SLATE)
    for wy in (-.94,-.01,1.61,2.19):
        lancet((side*far,wy),(0,side),.53,1.19,.219)
    # Tallest run of the flyers clears the aisle roof. The curved soffit rises
    # away from each exterior pier with blue sky visible beneath the span.
    for wy in (-1.30,-.38,1.48,2.32):
        x = side*3.02
        stone_courses("Stepped flying-buttress abutment",x,wy,
                      [(.52,.50,.085,.039),(.52,.50,.43,.039),(.40,.38,.57,.033),
                       (.39,.36,1.71,.033),(.29,.30,1.82,.026),(.28,.29,2.32,.026)],STONE)
        octagonal_course("Gabled limestone pinnacle",x,wy,
                         [(.223,.223,2.29),(.223,.223,2.47),(.26,.26,2.50),(.031,.031,2.96)],LIME)
        span = [(side*1.23,3.57),(side*3.02,2.27),(side*3.02,1.78),
                (side*2.86,1.835),(side*2.70,2.08),(side*2.45,2.36),
                (side*2.11,2.63),(side*1.72,2.86),(side*1.23,3.02)]
        prism("Curved open stone flyer above side aisle",span,(0,wy),(1,0),.21,STONE)
        timber("Hewn coping on sloping flyer",(side*1.23,wy,3.585),(side*3.02,wy,2.28),
               .128,.244,LIME)
        block("Receiving pier on the upper nave",(side*1.23,wy,3.26),(.23,.29,.81),LIME)


def crossing():
    x,y = 0,.53
    stone_courses("Square crossing over the transept roofs",x,y,
                  [(1.83,1.84,3.65,.076),(1.83,1.84,4.50,.076),
                   (1.98,1.98,4.60,.088),(1.98,1.98,4.71,.088)],STONE)
    for i in range(8):
        angle = tau*(i+.5)/8
        xx,yy = x+.788*cos(angle),y+.788*sin(angle)
        octagonal_course("Free lantern column",xx,yy,
                         [(.123,.123,4.66),(.144,.144,4.79),(.110,.110,4.86),
                          (.107,.107,5.40),(.146,.146,5.45)],LIME)
        a = tau*i/8
        axis = (-sin(a),cos(a))
        origin = (x+.726*cos(a),y+.726*sin(a))
        lancet(origin,axis,4.80,5.29,.229,open_light=True)
    octagonal_course("Lantern crown and spire sill",x,y,
                     [(.85,.85,5.63),(.95,.95,5.72),(.95,.95,5.84)],LIME)
    broach_spire(x,y,1.025,5.85,1.915)
    for sx in (-1,1):
        for sy in (-1,1):
            xx, yy = sx*.841, y+sy*.841
            octagonal_course("Pinnacle behind the crossing lantern",xx,yy,
                             [(.148,.148,4.67),(.148,.148,4.95),(.163,.163,4.99),(.023,.023,5.53)],LIME)


def east_end():
    x,y = 0,2.21
    octagonal_course("Choir ambulatory with polygonal apse",x,y,
                     [(1.89,1.29,.09),(1.93,1.33,.27),(1.82,1.27,.40),(1.82,1.27,1.69)],STONE)
    octagonal_course("Slate skirt of the eastern ambulatory",x,y,
                     [(1.93,1.35,1.67),(1.93,1.35,1.76),(1.20,.84,2.47)],SLATE)
    octagonal_course("Lit eastern choir",x,y,[(1.18,.87,2.26),(1.18,.87,3.65)],STONE)
    octagonal_course("Faceted eastern choir roof",x,y,
                     [(1.26,.92,3.61),(1.26,.92,3.70),(.14,.10,4.52)],SLATE)
    for sign in (-1,1):
        cx, cy = sign*1.76,2.57
        octagonal_course("Radiating chapel beyond the aisle",cx,cy,
                         [(.73,.67,.08),(.74,.68,.35),(.66,.62,.46),(.66,.62,1.40)],STONE)
        octagonal_course("Slate apsidal chapel cap",cx,cy,
                         [(.75,.69,1.38),(.75,.69,1.46),(.17,.16,1.96)],SLATE)
        lancet((cx,cy+.572),(-1,0),.48,.98,.16)


def build(footprint, review):
    yard(footprint,"stone_rough")
    hall((0,-.14),(1,0),2.54,5.10,3.58,1.12)
    for side in (-1,1):
        outer_aisle(side)
        for wy in (-.96,-.01,1.91):
            lancet((side*1.27,wy),(0,side),2.57,3.12,.218)
    hall((0,.53),(0,1),1.58,6.50,2.98,.98)
    for side in (-1,1):
        axis = (0,side)
        face = (side*3.25,.53)
        lancet(face,axis,.32,1.18,.418,door=True)
        rosette(offset(face,axis,out=.023),axis,2.54,.40)
        for u in (-.665,.665):
            cx,cy = offset(face,axis,u)
            block("Transept portal pier",(cx,cy,1.42),(.245,.19,2.65),LIME)
    east_end()
    for side in (-1,1):
        west_tower(side*1.80,review)
    # Broad westwork linking the two towers, over a triple order of carved stone.
    front = -2.72
    hall((0,-2.49),(1,0),2.31,.47,3.62,1.045)
    portal = (0,front-.071)
    lancet(portal,(1,0),.31,1.36,.515,door=True)
    for band in range(2):
        r = .636+.145*band
        origin = offset(portal,(1,0),out=.10+.105*band)
        molding(origin,(1,0),ogive(r,.26,1.36),ogive(r+.095,.26,1.36),.161,LIME)
    rosette((0,front-.10),(1,0),3.31,.63)
    for step in range(4):
        block("Worn processional stair",(0,-3.335+.121*step,.082+.052*step),
              (2.30-.10*step,.27,.11+.090*step),LIME)
    crossing()
