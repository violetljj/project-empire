"""Cut the pastoral workwear around a felt cap, overlapping deel and side pouch."""

from math import cos, pi, sin, tau

from mathutils import Vector

from villagers.cloth_fit import DrapedPanel, drape, panel_mesh
from villagers.workwear_parts import cut_torso_section, hose, interpolated, rings, sleeve, surface_tree


def cap(body):
    sections = interpolated(((1.709,.098,.112,.109,.011),
                             (1.731,.087,.094,.102,.021),
                             (1.768,.068,.068,.083,.028),
                             (1.803,.039,.041,.049,.036),
                             (1.817,.013,.018,.020,.043)))
    width = 28
    rows = []
    for row, (z,radius,front,back,center) in enumerate(sections):
        ascent = row/(len(sections)-1)
        line = []
        for j in range(width):
            angle = pi-tau*j/width
            peak = .004*(1-ascent)*sin(6*angle+.4*row)
            side_drop = (.047*abs(sin(angle))**4 + .049*(1-cos(angle))/2)*(1-ascent)**2
            line.append((.006*ascent+(radius+peak)*sin(angle),
                         center-((front if cos(angle)>0 else back)+peak)*cos(angle),z-side_drop))
        rows.append(line)
    pins = {j:1 for j in range(width)} | {width+j:.85 for j in range(width)}
    felt = drape("Cap · shaped oat felt",rows,pins,"steppe_cap",mass=.25,bending=.48,
                 closed=True,layered=(body,),facing=.0045,sole=True)
    # The raised fur band follows the lower cut of the felt, including its dip over each ear.
    lower = [Vector(point) for point in rows[0]]
    upper = [Vector(point) for point in rows[1]]
    brim_rows = []
    for t, margin in ((-.13,.004),(.35,.012),(.82,.008)):
        line = []
        for j, (base, next_row) in enumerate(zip(lower,upper,strict=True)):
            angle = pi-tau*j/width
            ripple = .0021*sin(9*angle+.5)+.0013*sin(13*angle)
            line.append(base.lerp(next_row,t)+Vector(((margin+ripple)*sin(angle),
                                                     -(margin+ripple)*cos(angle),.018*t+ripple)))
        brim_rows.append(line)
    fur = drape("Cap · low wool edging",brim_rows,{j:1 for j in range(width*3)},"steppe_fur",
                mass=.23,bending=.42,closed=True,facing=.004,retain=(1,))
    return [felt,fur]


def coat(body):
    # Close shoulders and waist with enough room to layer the front wrap and seat the belt.
    tape = surface_tree(body)
    sections = interpolated((cut_torso_section(tape,1.529,.022,.024,.024),(1.481,.153,.106,.105,.026),
                             (1.410,.203,.151,.122,.022),cut_torso_section(tape,1.311,.019,.013,.018),
                             cut_torso_section(tape,1.174,.019,.012,.027),
                             cut_torso_section(tape,1.057,.022,.010,.024),
                             (.976,.196,.155,.142,.026),(.908,.217,.175,.156,.023),
                             (.824,.231,.179,.169,.021),(.748,.241,.178,.166,.020),
                             (.704,.249,.183,.177,.019),(.667,.251,.185,.179,.016)))
    width = 40
    rows = rings(sections,width,wrinkle=.012)
    waist = 10
    for row in range(waist+1,len(rows)):
        drop = (row-waist)/(len(rows)-waist-1)
        for j, (x,y,z) in enumerate(rows[row]):
            angle = pi+tau*j/width
            fullness = .024*sin(5*angle+.65*drop)*sin(pi*drop*.86)
            rows[row][j] = (x+fullness*sin(angle), y-fullness*cos(angle),
                            z+(.019*sin(angle)*cos(angle)+.009*sin(8*angle))*drop**2)
    anchors = {j:1 for j in range(width)} | {width+j:.65 for j in range(width)}
    anchors.update({waist*width+j:.94 for j in range(width)})
    body_piece = drape("Deel · gathered wool skirt and body",rows,anchors,"steppe_coat",mass=.33,bending=.34,
                       closed=True,layered=(body,),facing=.006)
    arms = [sleeve(body,side,body_piece) for side in ("L","R")]
    for arm in arms:
        arm.surface = "steppe_sleeve"
    return [body_piece,*arms,hose(body,-1),hose(body,1)]


def shoulders(body, shirt):
    cols, height = 40, 9
    rows = []
    for row in range(height):
        t = .65*row/(height-2) if row < height-1 else 1
        line = []
        for j in range(cols):
            a = pi+tau*j/cols
            front, side = cos(a), sin(a)
            crossing = .42*front+.58*max(0,side*front)
            fold = .006*sin(8*a+.4*t)*t
            r = .079+(.212-.049*abs(side)-.018*crossing)*t+fold
            hem = 1.474+.052*abs(side)-.079*max(0,front)-.026*side*front
            line.append(((.085+.123*t+fold)*side,.028-r*front,
                         1.548*(1-t)+hem*t+.008*sin(pi*t)+.006*fold*t))
        rows.append(line)
    pins = {i:1 for i in range(cols)} | {cols+j:.65 for j in range(cols)}
    return [drape("Mantle · diagonal felt shoulder wrap",rows,pins,"steppe_wrap",mass=.29,bending=.31,
                  closed=True,layered=(body,*(piece.high for piece in shirt[:3])),facing=.005,
                  hem_team=True,retain=(7,))]


def overlap(shirt):
    fabric = surface_tree(shirt.game)
    rows = []
    for row in range(11):
        t = row/10
        z = 1.432-.380*t
        x = -.120+.217*sin(.94*pi*t*.5)
        line = []
        for u in (-1,-.42,.35,1):
            across = x+(.016+.003*t)*u
            rise = z+.019*u
            point,_,_,_ = fabric.ray_cast(Vector((across,-.45,rise)),Vector((0,1,0)),.42)
            line.append((across,point.y-.007-.004*(1-u*u),rise))
        rows.append(line)
    piece = panel_mesh("Deel · turned edge of the overlap",rows)
    return [DrapedPanel(None,piece,"steppe_binding",.004)]
