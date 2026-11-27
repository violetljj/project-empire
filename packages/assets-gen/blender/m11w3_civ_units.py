"""Four M11 cultural flagships; the prow faces Blender -Y and exported +Z."""
from math import cos, pi, sin, tau
from pathlib import Path

from mathutils import Vector

from common_utils import export_glb, make_pbr_material, reset_scene
from m11_ships import sail_motion, shields, stern_lamp
from m11_shipyard import (Hull, OPEN, PAINT, beam, box, mast, paint, pennant, ring,
                          rope, sheet)
from pbr_craft import finish_pbr
from unit_mesh import UnitMesh


SIZE = {  # width, length, height in Blender
    'viking_longboat': (1.25,3.10,1.85), 'treasure_junk': (1.85,3.85,2.85),
    'mamluk_dhow': (1.20,2.95,2.30), 'dromon_fire_ship': (1.35,3.25,2.15),
}
PIGMENTS = {
    'lacquer': ('aa4133','wood'), 'indigo': ('403c67','cloth'),
    'jade': ('3f796b','shingle'), 'jadeglaze': ('74a38d','shingle'),
    'bone': ('e3d8ac','wood'),
}


def stroke(b, points, radius, tag, end=None, sides=5):
    for i,(a,c) in enumerate(zip(points,points[1:])):
        b.rod(a,c,radius, end if end is not None and i==len(points)-2 else radius,tag,sides,OPEN)


def stained_hull(mesh, width, depth, stern, swap=None, open_boat=False):
    h = Hull(mesh.brush('Hull'),width,depth,stern=stern,open_boat=open_boat)
    if swap:
        mesh.face_materials[:] = [swap.get(t,t) for t in mesh.face_materials]
    return h


def fan_sail(mesh, name, y, foot, peak, width, anchor, motif=False):
    """Batten hinges gather toward the luff; each panel bellies independently."""
    b = mast(mesh,name,y,foot,peak,anchor,.027)
    def p(u,v):
        span = width*(.86+.24*sin(pi*v)-.58*v**3)
        t = (u-.17)*span
        x = .52*t + .061*sin(pi*u)*sin(pi*v) + .016*sin(6*pi*v)*sin(pi*u)
        return Vector((x,y+.82*t-.10*v*v, foot+(peak-foot)*v + .15*u*(v-.34)))
    for band in range(6):
        levels = [(band+t)/6 for t in (0,.48,1)]
        sheet(b,[[p(i/5,v) for i in range(6)] for v in levels],'team')
    for j in range(7):
        v=j/6
        points=[p(i/4,v) for i in range(5)]
        stroke(b,points,.010 if not j%3 else .007,'honey',sides=5)
    # Gold cloud-scroll embroidery follows the cloth on the broad face.
    if motif:
        serpent=[(.28,.32),(.42,.36),(.63,.34),(.75,.42),(.65,.50),(.40,.54),
                 (.36,.64),(.49,.69),(.67,.67),(.72,.72),(.61,.77)]
        def print_at(u,v):
            pt=p(u,v)
            return pt+Vector((.013,-.010,0))
        stroke(b,[print_at(u,v) for u,v in serpent],.0078,'gilt',end=.003)
        for u,v,du,dv in ((.54,.67,.078,.078),(.65,.50,.07,-.064),(.42,.36,-.06,-.055)):
            stroke(b,[print_at(u,v),print_at(u+.033,v+.012),print_at(u+du,v+dv)],.007,'gilt',end=.002)
    pennant(b,y,peak+.07,.208)
    rope(mesh.brush('Hull'),(0,y,peak-.01),(0,y-.25,foot-.035),.006)


def palace_roof(b, y, z, width, depth, rise):
    def slope(u,v,side):
        # Convex ridge to recessed mid-slope to recurved flying eaves.
        return Vector((side*v*width*.5*(.74+.26*v), y+u*depth*.5*(.72+.28*v),
                    z+rise*(1-v)**1.8 + .065*abs(u)**3*v*v))
    for sign in (-1,1):
        for j,tag in enumerate(('jadeglaze','jade','jade','jadeglaze')):
            sheet(b,[[slope(-1+i/4,v,sign) for i in range(9)]
                     for v in (j/4,(j+1)/4)],tag)
        for j in range(9):
            stroke(b,[slope(j/4-1,t/4,sign) for t in range(5)],.009,'jadeglaze',sides=4)
        stroke(b,[slope(j/4-1,1,sign) for j in range(9)],.016,'gilt',sides=5)
        for u in (-1,1):
            q=slope(u,1,sign)
            beam(b,q,q+Vector((sign*.036,u*.024,.050)),.015,'gilt',.003)
    beam(b,slope(-1,0,1),slope(1,0,1),.018,'gilt')


def pavilion(b,y,z,width,depth,h):
    box(b,0,y,z,width,depth,.036,'gilt')
    box(b,0,y,z+.066,width*.82,depth*.84,h,'lacquer')
    for sign in (-1,1):
        for i in range(4):
            yy=y+(i-1.5)*depth*.195
            box(b,sign*width*.42,yy,z+.084,.014,.133*depth,h*.55,'amber')
            beam(b,(sign*width*.435,yy,z+.050),(sign*width*.435,yy,z+.12),.006,'gilt',sides=4)
        for j in range(5):
            x=(j-2)*width*.174
            box(b,x,y+sign*depth*.429,z+.083,width*.122,.012,h*.53,'amber')
        for yy in (y-depth*.40,y+depth*.40):
            beam(b,(sign*width*.433,yy,z+.01),(sign*width*.433,yy,z+h+.015),.015,
                 'lacquer',sides=6)
    palace_roof(b,y,z+h+.023,width*1.18,depth*1.18,h*.62)


def treasure_junk(mesh):
    h=stained_hull(mesh,.35,.382,.78,{'strake':'lacquer','honey':'lacquer'})
    b=mesh.brush('Hull')
    for s in (-1,1):
        for i in range(5):
            y=-.60+i*.243
            x=s*(h.width(y)+.006); z=h.sheer(y)-.08
            box(b,x,y,z,.024,.118,.099,'gilt')
            box(b,x+s*.015,y,z,.014,.098,.078,'tar')
            beam(b,(x,y,z),(x+s*.060,y,z+.002),.033,'bronze',.028,8)
            beam(b,(x+s*.060,y,z+.002),(x+s*.064,y,z+.002),.019,'tar',sides=8)
        for j in range(9):
            y=-.82+j*.185; x=s*h.width(y)*.96; z=h.sheer(y)
            beam(b,(x,y,z),(x,y,z+.085),.012,'lacquer',sides=5)
        for lift,tag in ((.046,'lacquer'),(.091,'gilt')):
            stroke(b,[(s*h.width(yy)*.96,yy,h.sheer(yy)+lift)
                      for yy in (-.83,-.61,-.35,0,.36,.69,.85)],.011,tag)
        # Bold wake-shaped painted eye on either side of the merchant prow.
        x,y,z=s*h.width(-.795),-.795,h.sheer(-.795)-.06
        b.jewel((x,y,z),(.024,.064,.029),'cream')
        b.jewel((x+s*.019,y-.012,z),(.012,.022,.021),'tar')
    for j in range(4):
        box(b,0,.38+j*.045,.40+j*.038,.144,.053,.028,'teak')
    pavilion(b,.703,.52,.534,.47,.184)
    pavilion(b,.76,.789,.385,.31,.131)
    for sign in (-1,1):
        stern_lamp(b,sign*.23,.92,.635,.57)
        # Long silk panels drop from the gallery onto the painted hull.
        x=sign*.26
        b.plate([(x,.68,.63),(x,.81,.63),(x,.81,.40),(x,.745,.43),(x,.68,.40)],(.012,0,0),'team')
    fan_sail(mesh,'Fore fan',-.60,.54,1.55,.72,.26,True)
    fan_sail(mesh,'Middle fan',.067,.49,1.24,.58,.28)
    fan_sail(mesh,'After fan',.63,.998,1.37,.36,.21)
    for xx in (-.10,.10):
        rope(b,(0,-.60,1.53),(xx,-.91,.50),.007)


def square_cloth(mesh, name, y, bottom, peak, width, drop, striped=False):
    b=mast(mesh,name,y,bottom,peak,width*.30,.027)
    def p(u,v):
        x=u*width*(.43+.07*v)
        return Vector((x,y+.38*x-.115*(1-u*u)*sin(pi*v)-.04*(1-u*u)*(1-v),
                       peak-drop*(1-v)-.035*u*u*(1-v)))
    for k in range(7):
        for j in range(8):
            if not striped and j in (0,7):
                tone='indigo'
            else:
                tone=('cream' if striped and k%2 else 'team')
            sheet(b,[[p(-1+2*t/7,v/8) for t in (k,k+.5,k+1)] for v in (j,j+1)],tone)
    beam(b,p(-1.09,1),p(1.09,1),.023,'honey',.015,8)
    for s in (-1,1):
        stroke(b,[p(s,j/5) for j in range(6)],.007,'rope')
        rope(b,p(s,0),(s*width*.30,y+.21,bottom+.05),.008,sag=.022)
        if not striped:
            stroke(b,[p(s*.93,j/5) for j in range(6)],.009,'gilt')
    if not striped:
        # Gilt crosses with flaring terminals sewn into both faces of the silk.
        for normal in (-1,1):
            for pts in [[(-.091,.31),(.09,.31),(.062,.39),(.063,.66),(.13,.74),
                         (-.133,.74),(-.062,.66),(-.062,.39)],
                        [(-.34,.61),(-.27,.586),(.27,.586),(.34,.61),(.34,.49),(.27,.515),
                         (-.27,.515),(-.34,.49)]]:
                positions=[p(u,v)+Vector((0,normal*.007,0)) for u,v in pts]
                b.plate(positions,(0,normal*.004,0),'gilt')
    return b


def sweep_oars(mesh,hull,count,reach,levels=1,tag='teak'):
    for s in (-1,1):
        name='Oars starboard' if s>0 else 'Oars port'
        mesh.bone(name,(s*hull.halfbeam,0,hull.depth-.035),'Hull')
        b=mesh.brush(name)
        for row in range(levels):
            for j in range(count-row):
                y=-.69+(j+.5*row)*1.36/(count-1)
                x=hull.width(y); z=hull.sheer(y)-.038-.046*row
                r=reach*(1-.15*row)
                beam(b,(s*(x-.042),y,z),(s*(x+r*.68),y+.107,z*.43),.009,'honey',.008,5)
                tip=Vector((s*(x+r),y+.17,.012+.014*row))
                root=Vector((s*(x+r*.61),y+.091,z*.48))
                perp=Vector((s*.004,-.018,0))
                b.plate([root-perp*.23,root.lerp(tip,.34)-perp,tip-perp*.82,
                         tip+perp*.82,root.lerp(tip,.30)+perp,root+perp*.23],
                        (0,.004,.009),tag)


def viking_longboat(mesh):
    h=stained_hull(mesh,.232,.233,.046,open_boat=True)
    b=mesh.brush('Hull')
    # The headpost and the returning tail grow out of the sheer at its two ends.
    neck=[(-.957,.194,.051,.065),(-1.008,.33,.058,.070),(-1.075,.49,.053,.057),
          (-1.060,.606,.043,.059),(-1.011,.716,.044,.054),(-1.019,.790,.055,.079)]
    b.loft([(0,y,z,rx,ry) for y,z,rx,ry in neck],'honey',10)
    b.loft([(0,-1.06,.733,.042,.077),(0,-1.103,.773,.063,.097),
            (0,-1.081,.820,.062,.102),(0,-1.043,.842,.042,.064)],'honey',10)
    b.plate([(0,-1.053,.734),(0,-1.117,.708),(0,-1.188,.718),
             (0,-1.198,.740),(0,-1.141,.727),(0,-1.084,.750)],(.061,0,0),'gilt')
    for s in (-1,1):
        b.jewel((s*.052,-1.096,.806),(.009,.017,.013),'tar')
        stroke(b,[(s*.045,-1.071,.821),(s*.055,-1.010,.847),
                  (s*.065,-.955,.886)],.018,'bone',end=.002)
        for j in range(4):
            y,z,rx,_=neck[j+1]
            b.plate([(s*rx,y-.018,z),(s*(rx+.006),y+.003,z+.026),
                     (s*rx,y+.025,z+.001),(s*rx,y+.003,z-.022)],(.006,0,0),'wale')
    scroll=[(0,.954,.259),(0,1.028,.372),(0,1.067,.51),(0,1.065,.603),
            (0,1.025,.651),(0,.986,.634),(0,.985,.597),(0,1.010,.583)]
    for j,(a,c) in enumerate(zip(scroll,scroll[1:])):
        beam(b,a,c,.048-.0048*j,'honey',.043-.0048*j,8)
    for y in (-.80,-.56,-.32,-.08,.16,.40,.64,.81):
        box(b,0,y,h.sheer(y)-.074,h.width(y)*1.75,.049,.027,'teak')
    shields(b,h,[-.71+i*.176 for i in range(9)],.070,True)
    sweep_oars(mesh,h,9,.279,tag='lacquer')
    square_cloth(mesh,'Striped wool',-.042,.22,1.38,.94,.73,True)
    for y in (-.98,.98):
        rope(b,(0,-.042,1.375),(0,y,.39),.009,sag=.021)
    ring(b,.046,.406,.208,.063,.009,'rope')


def crescent(b, y, z, radius):
    # Raised horns and a tapering inner arc leave real sky through the ornament.
    outer=[]; inner=[]
    for i in range(16):
        t=i/15; a=pi*(.25+1.50*t)
        outer.append(Vector((0,y+radius*cos(a),z+radius*sin(a))))
        inner.append(Vector((0,y+radius*(1-.32*sin(pi*t))*cos(a),
                             z+radius*sin(a)+.047*sin(pi*t))))
    for i in range(15):
        b.plate([outer[i],outer[i+1],inner[i+1],inner[i]],(.044,0,0),'gilt')


def mamluk_dhow(mesh):
    h=stained_hull(mesh,.252,.292,.39,{'honey':'wale'})
    b=mesh.brush('Hull')
    beam(b,(0,-.89,.285),(0,-1.13,.619),.042,'honey',.026,8)
    crescent(b,-1.144,.706,.127)
    for s in (-1,1):
        for level in (.56,.91):
            stroke(b,[(s*h.width(t),t,h.sheer(t)*level) for t in
                      (-.99,-.91,-.74,-.52,-.24,0,.26,.50,.74,.92,.98)],.011,'gilt')
        for i in range(11):
            y=-.68+i*.134; x=s*h.width(y); z=h.sheer(y)
            b.jewel((x,y,z-.086),(.014,.036,.014),'gilt')
        for y in (-.46,.30):
            x=s*h.width(y)*1.05
            emblem=[(x,y-.066,.35),(x,y+.066,.35),(x,y+.067,.226),(x,y,.196),(x,y-.066,.226)]
            b.plate(emblem,(.008,0,0),'team')
    # A carved stern divan under a shallow blue pavilion. Its side gallery is open.
    box(b,0,.665,.365,.375,.46,.042,'honey')
    for s in (-1,1):
        for yy in (.466,.624,.83):
            beam(b,(s*.173,yy,.383),(s*.173,yy,.59),.015,'gilt',sides=6)
        for a,c in ((.466,.624),(.624,.83)):
            stroke(b,[(s*.173,a,.512),(s*.173,a+.026,.550),(s*.173,(a+c)/2,.565),
                      (s*.173,c-.026,.55),(s*.173,c,.512)],.012,'gilt',sides=5)
        stern_lamp(b,s*.184,.869,.548,.48)
    for s in (-1,1):
        rows=[[(s*.212*t,yy,.624+.085*(1-t)**2) for t in (0,.33,.66,1)] for yy in (.411,.63,.87)]
        sheet(b,rows,'team')
        beam(b,rows[0][-1],rows[-1][-1],.011,'gilt')
    # The long spar runs from the bow to the high leech over the afterdeck.
    sail=mast(mesh,'Lateen silk',-.025,.276,1.395,.230)
    a=Vector((-.24,-.894,.475)); apex=Vector((.086,.689,1.778)); c=Vector((.22,.345,.405))
    def p(u,v):
        t=v*.998
        return a.lerp(c,u).lerp(apex,t)+Vector((.122*sin(pi*u)*(1-t)*sin(pi*(.15+.8*v)),
                                               -.016*sin(pi*u)*(1-t),.081*sin(pi*u)*(1-t)))
    for j in range(7):
        sheet(sail,[[p(i/10,v) for i in range(11)] for v in (j/7,(j+1)/7)],'team')
    stroke(sail,[a.lerp(apex,t) for t in (-.036,.30,.64,1.048)],.019,'honey',end=.013)
    for u in (.03,.966):
        stroke(sail,[p(u,j/7)+Vector((.004,-.003,0)) for j in range(8)],.007,'gilt')
    # Eight-point star of the merchant guild on both sides.
    outline=[]
    for j in range(17):
        t=tau*j/16; rad=.162 if not j%2 else .104
        outline.append((.52+rad*cos(t),.48+.67*rad*sin(t)))
    for sign in (-1,1):
        stroke(sail,[p(u,v)+Vector((sign*.012,-sign*.003,0)) for u,v in outline],.006,'gilt')
    for y in (-.91,.82): rope(b,(0,-.025,1.38),(0,y,h.sheer(y)+.06),.008,sag=.019)


def lion_mask(b):
    # Broad cheeks, a radiating mane and gilded fangs frame a dark ceramic mouth.
    b.loft([(0,-.94,.24,.055,.091),(0,-.981,.349,.078,.126),
            (0,-1.002,.465,.103,.129),(0,-1.062,.557,.102,.13),
            (0,-1.069,.608,.078,.087)],'bronze',12)
    for j in range(12):
        a=tau*j/12
        x,z=.11*cos(a),.485+.124*sin(a)
        tip=(x*1.31,-.915+.04*sin(a),z+.091*sin(a)-.034)
        b.loft([(tip[0],tip[1],tip[2]-.010,.009,.016),
                (x*1.12,-.972,z+.005,.049,.075),
                (x,-1.035,z+.046,.024,.067)],'gilt' if j%3 else 'bronze',7)
    b.loft([(0,-1.114,.50,.062,.074),(0,-1.125,.557,.095,.10),
            (0,-1.093,.614,.075,.098),(0,-1.075,.646,.055,.061)],'gilt',10)
    for s in (-1,1):
        b.jewel((s*.062,-1.092,.636),(.027,.027,.036),'bronze')
        b.jewel((s*.072,-1.143,.587),(.016,.025,.012),'tar')
        beam(b,(s*.051,-1.192,.535),(s*.049,-1.198,.488),.011,'bone',.002)
    beam(b,(0,-1.098,.49),(0,-1.200,.506),.044,'bronze',.041,10)
    beam(b,(0,-1.201,.507),(0,-1.208,.508),.032,'tar',.030,10)
    b.jewel((0,-1.206,.555),(.050,.028,.024),'bronze')


def imperial_gallery(b):
    y=.766
    box(b,0,y,.445,.44,.48,.16,'wale')
    box(b,0,y,.542,.491,.51,.041,'gilt')
    for s in (-1,1):
        for yy in (.558,.697,.836,.976):
            beam(b,(s*.204,yy,.552),(s*.204,yy,.795),.018,'bone',sides=8)
        for j in range(3):
            a=.558+j*.139
            points=[(s*.204,a+.139*(.5-.5*cos(i*pi/6)),.699+.077*sin(i*pi/6)) for i in range(7)]
            stroke(b,points,.015,'gilt',sides=5)
    box(b,0,y,.809,.488,.51,.042,'indigo')
    box(b,0,y,.843,.498,.519,.018,'gilt')
    b.loft([(0,y,.850,.173,.174),(0,y,.889,.165,.162),
            (0,y,.943,.138,.133),(0,y,.985,.078,.079),(0,y,1.016,.017,.018)],'gilt',16)
    for j in range(8):
        a=j*tau/8
        stroke(b,[(r*cos(a),y+r*sin(a),z) for r,z in ((.171,.854),(.157,.903),
                                             (.116,.962),(.064,.994),(.012,1.017))],.005,'bronze',sides=4)
    beam(b,(0,y,1.01),(0,y,1.089),.012,'gilt')
    beam(b,(-.027,y,1.066),(.027,y,1.066),.010,'gilt')


def dromon_fire_ship(mesh):
    h=stained_hull(mesh,.259,.325,.39,{'strake':'wale','honey':'strake'})
    b=mesh.brush('Hull')
    for s in (-1,1):
        stations=[-.91+i*.145 for i in range(13)]
        def ledge(y,z):
            return (s*(h.width(y)+.014),y,h.sheer(y)+z)
        sheet(b,[[ledge(y,z) for y in stations] for z in (-.073,.046)],'indigo')
        for z in (-.075,.048):
            stroke(b,[ledge(y,z) for y in stations],.012,'gilt',sides=5)
        for k in range(4):
            y=-.64+k*.368; x=s*(h.width(y)+.025); z=h.sheer(y)+.052
            b.plate([(x,y-.054,z),(x,y+.054,z),(x,y+.054,z-.093),
                     (x,y,z-.131),(x,y-.054,z-.093)],(.012,0,0),'team')
            beam(b,(x+s*.009,y,z-.025),(x+s*.009,y,z-.084),.006,'gilt',sides=4)
            beam(b,(x+s*.009,y-.021,z-.045),(x+s*.009,y+.021,z-.045),.006,'gilt',sides=4)
    lion_mask(b)
    imperial_gallery(b)
    sweep_oars(mesh,h,10,.286,2)
    square_cloth(mesh,'Fore labarum',-.50,.315,1.335,.84,.67)
    square_cloth(mesh,'Aft labarum',.232,.318,1.23,.679,.554)
    for a,c in [((0,-.91,.448),(0,-.50,1.332)),((0,-.50,1.332),(0,.23,1.23)),
                ((0,.23,1.23),(0,.76,.867))]:
        rope(b,a,c,.007,sag=.024)


SCULPTS = {'treasure_junk':treasure_junk, 'viking_longboat':viking_longboat,
           'mamluk_dhow':mamluk_dhow, 'dromon_fire_ship':dromon_fire_ship}


def build_ship(asset_id, outdir):
    reset_scene()
    mesh=UnitMesh(asset_id)
    mesh.bone('Hull',(0,0,.11))
    paint(mesh)
    for tag,(color,_) in PIGMENTS.items():
        rgb=[int(color[i:i+2],16)/255 for i in (0,2,4)]
        linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in rgb]
        mesh.palette[tag]=make_pbr_material('SHIP_'+tag,(*linear,1))
    SCULPTS[asset_id](mesh)
    axes=list(zip(*mesh.vertices))
    factors=Vector([size/(max(coords)-min(coords)) for coords,size in zip(axes,SIZE[asset_id])])
    mesh.vertices[:]=[v*factors for v in mesh.vertices]
    mesh.bones={name:(pivot*factors,parent) for name,(pivot,parent) in mesh.bones.items()}
    rig=mesh.assemble()
    obj=next(o for o in rig.children if o.type=='MESH')
    inks=PAINT|PIGMENTS
    finish_pbr(obj,['team' if tag=='team' else inks[tag][1] for tag in mesh.face_materials])
    sail_motion(rig,'cannon_galleon' if asset_id=='treasure_junk' else asset_id, factors.z)
    export_glb(str(Path(outdir)/(asset_id+'.glb')),rigid_parts=True,export_skins=True,
               export_animation_mode='ACTIONS',export_force_sampling=True,export_tangents=True,
               export_vertex_color='ACTIVE')
