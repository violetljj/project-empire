"""A six-tower barbican and a double-height royal donjon within a walkable court."""

from math import cos, pi, sin, tau

from building_craft import Joinery, plot, shield
from hero_royal import lamp
from royal_masonry import battlement, clipped, crest_banner, lancet, masonry_face, merlon, opening, place, roof_panels, spun, turret


def rampart(g, length, height):
    top = .10 + height
    clipped(g, 0, 0, .08, length, .36, height, 'mortar')
    # Move the local ashlar facing out onto the exposed face.
    facing = Joinery()
    masonry_face(facing, length-.05, height-.15, 5)
    place(g, facing, 0, -.178, .12)
    clipped(g, 0, 0, top-.11, length+.02, .45, .11, 'creamstone')
    battlement(g, 0, -.123, top, length, .16, max(2, round(length/.31)))
    for i in range(round(length/.65)):
        x = (i+.5)*length / round(length/.65)-length/2
        g.front([(x-.026,top*.49),(x+.026,top*.49),(x+.020,top*.73),
                 (x,top*.76),(x-.020,top*.73)], -.202, .007, 'dusk')


def round_bastion(g, x, y, radius, top):
    r=radius
    rings=[(.08,r*1.12),(.21,r*1.10),(.67,r*.94),(.73,r*.96),(.78,r*.89),
           (top-.32,r*.84),(top-.29,r*.90),(top-.22,r*.87),(top-.11,r),(top,r)]
    spun(g,x,y,rings,16,['mossstone','ashlar','creamstone','ashlar','mortar',
                          'creamstone','ashlar','mortar','creamstone'],pi/16)
    # Top is a recessed stone deck: the parapet has a real inner face.
    for k in range(16):
        a,b=tau*k/16,tau*(k+1)/16
        outline=[(x+rr*cos(t),y+rr*sin(t)) for rr,t in ((r,a),(r,b),(.74*r,b),(.74*r,a))]
        g.horizontal(outline,top,.10,'creamstone' if k%3 else 'ashlar')
        if k%2==0:
            merlon(g,outline,top+.096)
        mid=(a+b)/2
        corbel=Joinery()
        corbel.front([(-.035,0),(.035,0),(.061,.17),(-.061,.17)],0,.075,'ashlar')
        place(g,corbel,x+r*.949*sin(mid),y-r*.949*cos(mid),top-.26,mid)
    for i in range(6):
        a=tau*i/6
        slit=Joinery()
        slit.front([(-.03,0),(.03,0),(.023,.29),(0,.32),(-.023,.29)],0,.012,'dusk')
        slit.box(0,-.012,.17,.105,.017,.022,'dusk')
        place(g,slit,x+.876*r*sin(a),y-.876*r*cos(a),top*.53,a)


def donjon(g):
    y=.77
    clipped(g,0,y,.10,2.64,1.80,.24,'ashlar',.12)
    clipped(g,0,y,.33,2.47,1.62,1.98,'mortar',.077)
    clipped(g,0,y,2.27,2.56,1.71,.18,'creamstone',.082)
    clipped(g,0,y,2.43,2.05,1.34,1.32,'ashlar',.065)
    clipped(g,0,y,3.69,2.15,1.44,.16,'creamstone',.065)
    roof_panels(g,0,y,3.835,2.33,1.65,.83,'slate')
    for side in range(4):
        angle=side*pi/2
        w,depth=(2.34,.815) if side%2==0 else (1.51,1.236)
        face=Joinery()
        masonry_face(face,w,1.79,7)
        for s in (-1,1):
            face.front([(s*w*.44-.095,0),(s*w*.44+.095,0),
                        (s*w*.44+.055,1.48),(s*w*.44-.053,1.60)],-.071,.095,'creamstone')
            lancet(face,s*w*.29,-.043,1.02,.245,.64)
        place(g,face,depth*sin(angle),y-depth*cos(angle),.35,angle)
        width,depth=(1.94,.675) if side%2==0 else (1.18,1.026)
        upper=Joinery()
        for i in (-1,0,1):
            lancet(upper,i*width*.292,-.018,.27,.24,.68)
        for k in range(7):
            xx=(k/6-.5)*width
            upper.front([(xx-.053,1.05),(xx+.053,1.05),(xx+.066,1.25),
                         (xx-.066,1.25)],-.073,.10,'creamstone')
        place(g,upper,depth*sin(angle),y-depth*cos(angle),2.43,angle)
    # Recessed court entrance and the two-flight ceremonial stair.
    opening(g,0,-.095,.44,.29,.58,.37,.10,.16,True)
    for k in range(7):
        g.box(0,-1.04+.135*k,.085,.98,.143,.05*(k+1),'ashlar' if k%2 else 'creamstone')
    for s in (-1,1):
        g.stick((s*.51,-1.088,.16),(s*.51,-.106,.50),.063,'creamstone')
    turret(g,.91,1.27,2.43,.235,1.24,'spire')
    # Livery above the loggia is readable over the front gate from the game camera.
    shield(g,0,.065,2.75,.39,.53)


def fortress(g, gate_arch, square_flag):
    plot(g,4.99)  # 4.82 m of stone and dirt within the five-tile build grid
    clipped(g,0,.02,.083,4.28,4.06,.054,'ashlar',.13)
    for row in range(6):
        for col in range(7):
            px=(col-3)*.39+(row%2)*.12
            g.box(px,-1.37+row*.26,.136,.374,.244,.012,'mossstone' if (row+col)%5==0 else 'ashlar')
    for x,y,yaw,length,h in ((1.89,0,pi/2,3.67,1.37),(-1.89,0,-pi/2,3.67,1.37),
                             (0,1.83,pi,3.67,1.53),(-1.30,-1.82,0,1.16,1.26),(1.30,-1.82,0,1.16,1.26)):
        part=Joinery()
        rampart(part,length,h)
        place(g,part,x,y,0,yaw)
    for side in (-1,1):
        for yy in (-1.82,1.83):
            round_bastion(g,1.89*side,yy,.446,1.98 if yy<0 else 2.30)
        # Accessible covered garrison galleries inside the side walls.
        canopy=Joinery()
        roof_panels(canopy,0,0,1.38,2.98,.56,.34,'slate')
        for i in range(5):
            canopy.box((i-2)*.63,-.18,.14,.076,.075,1.23,'oak')
        place(g,canopy,side*1.59,0,0,-side*pi/2)
    top=gate_arch(g,0,-1.91,.14,1.47,.79,.46,True)
    battlement(g,0,-1.72,top,1.48,.28,5)
    shield(g,0,-1.972,top-.24,.34,.37)
    for side in (-1,1):
        round_bastion(g,side*.73,-1.83,.315,1.78)
        crest_banner(g,side*.73,-2.125,1.65,.33,.97)
        crest_banner(g,side*1.31,-2.02,1.33,.39,.73)
        hanging=Joinery()
        crest_banner(hanging,0,0,1.48,.46,.89)
        place(g,hanging,side*2.09,.35,0,side*pi/2)
        lamp(g,side*.49,-1.966,1.03)
    for t in range(7):
        g.box(0,-1.91-t*.073,.09,.86,.068,.063,'sap' if t%3==1 else 'oak')
    for side in (-1,1):
        g.stick((side*.41,-2.37,.153),(side*.51,-1.90,.91),.025,'iron',n=6)
    donjon(g)
    square_flag(g,0,.77,4.645,.748,.90)
    return (0,-1.83,top+.21),(0,.77,3.83)
