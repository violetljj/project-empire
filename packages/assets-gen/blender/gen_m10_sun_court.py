"""Mesoamerican castle-age solar court: limestone terraces and a gold roof comb."""
from math import ceil, cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from mathutils import Vector
from building_craft import Joinery
from common_utils import add_socket, export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from m9c_eco_helpers import finish_building
from pbr_craft import SURFACES
from royal_masonry import clipped, crest_banner, place, spun

ID = 'town_center_meso_sun_castle'
SURFACES['hammered sun gold'] = (.28,.23,.39,.46,.28)
PAINT = {
    'tufa':('ac9d84','masonry'), 'tufalight':('bfaf93','masonry'),
    'tufacool':('a9a18d','masonry'), 'tufadark':('948978','masonry'),
    'grout':('796d5c','masonry'), 'coping':('d8c29a','stone'),
    'ivory':('e7cfa4','stone'), 'copper':('ad7541','bronze'),
    'jade':('237971','stone'), 'azurite':('429c91','stone'), 'jadepale':('76bbac','marble'),
    'serpent':('b8aa8a','stone'), 'shrine':('cf9d59','masonry'),
    'shadowgold':('ac7c3b','hammered sun gold'), 'leaf':('e9ae47','hammered sun gold'),
    'honey':('f3c66a','hammered sun gold'), 'night':('373d3e','stone'),
    'darkred':('913f35','cloth'), 'quill':('d6694e','cloth'), 'greenfeather':('328c83','cloth'),
    'lightfeather':('6dbeb1','cloth'), 'deepfeather':('246964','cloth'),
}
CY=.14
SUMMIT=1.942


def patch(g,points,tag):
    start=len(g.verts)
    g.verts.extend(Vector(p) for p in points)
    g.faces.append(tuple(range(start,start+len(points))))
    g.materials.append(tag)


def batter(g,x,y,z,w,d,h,inset,material):
    def ring(a,b,z):
        c=.038
        return [(x+u,y+v,z) for u,v in ((-a+c,-b),(a-c,-b),(a,-b+c),(a,b-c),
                                          (a-c,b),(-a+c,b),(-a,b-c),(-a,-b+c))]
    g.rings([ring(w/2,d/2,z),ring(w/2-inset,d/2-inset,z+h)],material)


def face_block(g,u,d,z,w,h,batter_rate,color,depth=.034):
    """A slightly battered dressed ashlar; the bevel catches light along the joints."""
    c=min(.018,.12*h,.07*w)
    contour=[(-w/2+c,0),(w/2,0),(w/2,h-c),(w/2-c,h),(-w/2,h),(-w/2,c)]
    flat=[(u+a*.958,d-.0045+b*batter_rate,z+b) for a,b in contour]
    rim=[(u+a,d+depth+b*batter_rate,z+b) for a,b in contour]
    # Only the face and dressed returns are exposed against the pyramid's solid core.
    patch(g,flat,color)
    for i in range(len(flat)):
        j=(i+1)%len(flat)
        patch(g,[flat[j],flat[i],rim[i],rim[j]],color)


def frieze(g,u,y,z,scale,tag):
    """Single continuous raised stepped-fret in a recessed panel."""
    line=[(-.46,-.27),(.44,-.27),(.44,.34),(-.08,.34),(-.08,-.03),(.18,-.03)]
    for (a,b),(c,d) in zip(line,line[1:]):
        ax,bz=u+a*scale,z+b*scale
        cx,dz=u+c*scale,z+d*scale
        width=.10*scale
        dx=max(abs(cx-ax)+width,width)/2
        dh=max(abs(dz-bz),width)/2
        u0,u1=(ax+cx)/2-dx,(ax+cx)/2+dx
        z0,z1=(bz+dz)/2-dh,(bz+dz)/2+dh
        patch(g,[(u0,y-.006,z0),(u1,y-.006,z0),(u1,y-.006,z1),(u0,y-.006,z1)],tag)
        patch(g,[(u0,y-.006,z1),(u1,y-.006,z1),(u1,y+.003,z1),(u0,y+.003,z1)],tag)


def terrace(g,level,width,depth,z):
    h=.454
    # The two front cheeks leave a real stair well through each retaining wall.
    half=width/2
    opening=.723
    back=CY+depth/2
    cut_y=-.47
    face_y=CY-depth/2
    batter(g,0,(back+cut_y)/2,z,width,back-cut_y,h,.073,'grout')
    clipped(g,0,(back+cut_y)/2,z+h-.037,width-.05,back-cut_y-.034,.038,'tufalight',.024)
    for s in (-1,1):
        w=half-opening
        batter(g,s*(half-w/2),(face_y+cut_y+.16)/2,z,w,cut_y+.16-face_y,h,.065,'grout')
        clipped(g,s*(half-w/2),(face_y+cut_y+.024)/2,z+h-.028,w-.037,
                cut_y+.024-face_y,.035,'tufalight',.024)
    for side in range(4):
        local=Joinery()
        reach=(depth if side%2==0 else width)/2
        span=(width if side%2==0 else depth)
        extents=[(-span/2+.047,-opening),(opening,span/2-.047)] if side==0 else [(-span/2+.047,span/2-.047)]
        for lo,hi in extents:
            # Stagger real facet edges and true recessed joints across both stone courses.
            for row in range(2):
                length=hi-lo
                n=max(1,ceil(length/.37))
                breaks=[lo]+[lo+length*(j+(.24 if row else -.17))/n for j in range(1,n)]+[hi]
                for j,(a,b) in enumerate(zip(breaks,breaks[1:])):
                    tint=('tufa','tufalight','tufa','tufacool','tufadark')[(j+level+2*side+row)%5]
                    face_block(local,(a+b)/2,-reach+.028*row,z+row*.16+.008,b-a-.006,.154,.17,tint)
            # Mosaic band: jade backing, with separate irregular light and amber tesserae.
            local.box((lo+hi)/2,-reach+.060,z+.320,hi-lo,.052,.060,'jade')
            n=max(1,round((hi-lo)/.107))
            for j in range(n):
                t=lo+(hi-lo)*(j+.5)/n
                a,b=t-(hi-lo)/n*.435,t+(hi-lo)/n*.435
                panel=[(a,-reach+.030,z+.330),(b,-reach+.030,z+.330),
                       (b,-reach+.030,z+.369),(a,-reach+.030,z+.369)]
                patch(local,panel,('azurite','jadepale','azurite','shadowgold','azurite')[j%5])
            n=max(1,ceil((hi-lo)/.37))
            for j in range(n):
                a=lo+(hi-lo)*j/n
                b=lo+(hi-lo)*(j+1)/n
                face_block(local,(a+b)/2,-reach+.012,z+.380,b-a-.004,.074,.14,'coping',.11)
        place(g,local,0,CY,0,side*pi/2)
    # Bind the four corner joints where the painted frieze turns.
    for x in (-half+.049,half-.049):
        for y in (face_y+.049,back-.049):
            clipped(g,x,y,z+.374,.132,.132,.080,'ivory',.019)


def leaf(g,start,end,side,width,color,rib='jadepale'):
    a,b=Vector(start),Vector(end)
    u=Vector(side)
    axis=(b-a).normalized()
    u=(u-u.dot(axis)*axis).normalized()
    n=axis.cross(u)
    rings=[]
    for t,span in ((0,.12),(.26,.81),(.53,1),(.78,.58),(1,.018)):
        p=a.lerp(b,t)+n*.013*sin(t*pi)
        rings.append([p-u*span*width,p+n*span*.015,p+u*span*width,p-n*.010*span])
    g.rings(rings,[color]+[tag for _ in range(4) for tag in (color,rib,color,color)]+[color])


def disk(g,x,y,z,r,depth,material,n=24):
    points=[(x+r*cos(i*tau/n),z+r*sin(i*tau/n)) for i in range(n)]
    g.front(points,y,depth,material)


def serpent(g,x,side):
    # Both jaws taper forward. The dark triangle between their arcades is open.
    def jaw(sections,color):
        rings=[]
        for y,w,base,top in sections:
            c=.18*w
            rings.append([(x+a,y,b) for a,b in ((-w+c,base),(w-c,base),(w,base+.023),
                (w,top-.024),(w-c,top),(-w+c,top),(-w,top-.024),(-w,base+.023))])
        g.rings(rings,color)
    jaw([(-1.89,.094,.12,.186),(-1.83,.108,.105,.164),(-1.66,.115,.104,.192),
         (-1.49,.128,.14,.273),(-1.44,.118,.22,.31)],'serpent')
    jaw([(-1.90,.082,.325,.385),(-1.85,.125,.316,.417),(-1.74,.131,.332,.444),
         (-1.62,.114,.370,.516),(-1.52,.145,.318,.526),(-1.42,.105,.244,.434)],'ivory')
    for s in (-1,1):
        for y,z,r,h in ((-1.831,.329,.026,.085),(-1.736,.343,.021,.060)):
            g.pillar(x+s*.082,y,z-h,.002,r,h,'ivory',6)
        # Carved scroll ear and eye read on the exposed cheek.
        cheek=Joinery()
        disk(cheek,0,-.004,0,.101,.034,'coping',16)
        disk(cheek,0,-.012,0,.080,.017,'shadowgold',16)
        disk(cheek,0,-.025,0,.060,.019,'jade',12)
        place(g,cheek,x+s*.141,-1.53,.374,pi*s/2)
        eye=Joinery()
        for y,r,tag in ((0,.047,'grout'),(-.009,.036,'honey'),(-.017,.021,'night')):
            disk(eye,0,y,0,r,.015,tag,12)
        place(g,eye,x+s*.124,-1.651,.441,pi*s/2)
        for j in range(6):
            t=j/5
            a=(x+s*.089,-1.624+.014*j,.424+.011*j)
            b=(x+s*(.34-.20*t),-1.410+.019*j,.520+.34*t)
            leaf(g,a,b,(s*.70,-.19,.60),.048,'lightfeather' if j%2 else 'greenfeather')
    for s in (-1,1):
        g.pillar(x+s*.055,-1.852,.407,.022,.015,.008,'night',8)


def staircase(g):
    front,run=-1.87,1.39
    z0=.087
    rise=SUMMIT-z0
    n=23
    for j in range(n):
        y=front+run*j/n
        z=z0+rise*j/n
        for s in (-1,1):
            g.box(s*.286,y+run/(2*n),z-.062,.472,run/n+.002,.062+rise/n,'coping' if j%3 else 'ivory')
    def ramp(x,w,shade,zlift=0,start=0):
        loops=[]
        for t in (start,1):
            z=z0+rise*t
            y=front+run*t
            loops.append([(x-w/2,y,z-.05),(x+w/2,y,z-.05),(x+w/2,y,z+zlift+.058),
                          (x+w*.37,y,z+zlift+.084),(x-w*.37,y,z+zlift+.084),(x-w/2,y,z+zlift+.058)])
        g.rings(loops,shade)
    ramp(0,.094,'leaf')
    for s in (-1,1):
        x=.621*s
        ramp(x,.198,'coping',.085,.245)
        for j in range(4,18):
            def top(t,u):
                return (x+u,front+run*t-.002,z0+rise*t+.171)
            t=(j+.015)/18
            q=(j+.975)/18
            panel=[top(t,-.064),top(t,.064),top(q,.064),top(q,-.064)]
            g.solid(panel,[(0,1,2,3)],'jade')
            l=[top(t+.009,-.052),top(t+.009,.036),top(q-.010,.036),top(q-.010,-.018)]
            for a,b in zip(l,l[1:]):
                u=Vector(b)-Vector(a)
                lateral=u.cross(Vector((0,-rise,run))).normalized()*.008
                a,b=Vector(a)+Vector((0,-.002,.002)),Vector(b)+Vector((0,-.002,.002))
                patch(g,[a-lateral,b-lateral,b+lateral,a+lateral],'honey')
        figure=Joinery()
        serpent(figure,0,s)
        for v in figure.verts:
            v.x*=1.58
            v.y=-1.90+(v.y+1.90)*1.42
            v.z=.096+(v.z-.096)*1.52
        place(g,figure,s*.67,0)


def solar_crest(g):
    badge=Joinery()
    for i in range(15):
        a=tau*i/15+pi/2
        def ray(r,da,d):
            return (r*cos(a+da),d,r*sin(a+da))
        pts=[ray(.285,-.18,.008),ray(.485 if i%2 else .538,0,.020),ray(.285,.18,.008),
             ray(.295,0,-.040),ray(.285,0,.062)]
        badge.solid(pts,[(0,1,3),(1,2,3),(2,0,3),(0,4,1),(1,4,2),(2,4,0)],
                    ['leaf','honey','shadowgold','shadowgold','leaf','shadowgold'])
    for dy,r,t,tag in ((.0,.319,.082,'shadowgold'),(-.020,.308,.039,'honey'),(-.035,.277,.035,'shadowgold'),
                         (-.045,.240,.035,'leaf'),(-.057,.194,.034,'honey')):
        disk(badge,0,dy,0,r,t,tag,32)
    for s in (-1,1):
        badge.stick((s*.041,-.073,.060),(s*.121,-.073,.081),.021,'shadowgold',n=6)
        badge.front([(s*.047,.043),(s*.080,.056),(s*.111,.046),(s*.082,.032)],-.078,.009,'night')
        badge.front([(s*.048,-.068),(s*.111,-.011),(s*.153,-.021),(s*.100,-.078)],-.070,.014,'leaf')
    badge.front([(-.043,-.030),(.002,.063),(.044,-.030),(.013,-.039)],-.090,.028,'leaf')
    badge.front([(-.081,-.107),(-.043,-.091),(.050,-.093),(.076,-.107),(.003,-.114)],-.074,.010,'shadowgold')
    for i in range(16):
        a=tau*i/16
        disk(badge,.289*cos(a),-.031,.289*sin(a),.009,.011,'shadowgold',7)
    # Rake the disk backwards so its face is visible from the elevated gameplay camera.
    rake=-.19
    for v in badge.verts:
        v*=1.17
        v.y,v.z=v.y*cos(rake)-v.z*sin(rake),v.y*sin(rake)+v.z*cos(rake)
    place(g,badge,0,.224,3.290)


def offering(g,x,y):
    z=SUMMIT
    spun(g,x,y,[(z,.080),(z+.040,.115),(z+.070,.060),(z+.095,.052),
                (z+.132,.140),(z+.174,.164),(z+.184,.150)],14,
         ['shadowgold','copper','copper','copper','leaf','honey'])
    g.pillar(x,y,z+.182,.128,.115,.009,'coalglow',14)
    for dx,dy,h in ((-.052,0,.154),(.037,.019,.205),(0,-.040,.130)):
        g.rings([[(x+dx+f*r*cos(a),y+dy+r*sin(a),z+b) for a in (i*tau/7 for i in range(7))]
                 for r,b,f in ((.048,.187,1),(.041,.224,1),(.026,.24+.13*h,.86),(.001,.19+h,.65))],
                'firegold' if dx<0 else 'coalglow')


def shrine(g):
    z=SUMMIT
    clipped(g,0,.235,z,1.64,1.05,.115,'ivory',.04)
    # Sanctuary walls enclose the rear; the deep three-bay porch is open at the front.
    g.box(0,.570,z+.115,1.24,.27,.538,'shrine')
    # The rear audience-chamber carries a broad mask lintel. Its green and ochre
    # stepped keys pick up the sanctuary's heraldry even from the reverse camera.
    relief=Joinery()
    clipped(relief,0,0,z+.198,1.117,.045,.392,'shadowgold',.024)
    for j in range(5):
        frieze(relief,(j-2)*.202,-.029,z+.431,.180,'honey')
        relief.front([(j*.202-.403,z+.336),(j*.202-.435,z+.305),
                      (j*.202-.403,z+.274),(j*.202-.371,z+.305)],-.032,.012,
                     'jade' if j%2 else 'leaf')
    place(g,relief,0,.705,0,pi)
    for s in (-1,1):
        g.box(s*.626,.266,z+.115,.170,.662,.538,'shrine')
    for x in (-.655,-.219,.219,.655):
        for base,w,h,tag in ((.115,.233,.065,'leaf'),(.180,.187,.048,'shadowgold'),
                             (.223,.156,.350,'shrine'),(.567,.206,.060,'leaf'),(.624,.241,.056,'honey')):
            clipped(g,x,-.197,z+base,w,w,h,tag,.016)
        for k in (0,1):
            frieze(g,x,-.285,z+.316+.118*k,.097,'leaf')
    for base,w,d,h,tag in ((.665,1.63,1.02,.072,'shadowgold'),(.732,1.73,1.11,.068,'honey'),
                            (.797,1.68,1.08,.140,'shrine'),(.931,1.79,1.16,.060,'honey')):
        clipped(g,0,.234,z+base,w,d,h,tag,.024)
    for side in range(4):
        facade=Joinery()
        count=9 if side%2==0 else 6
        span=1.59 if side%2==0 else 1.01
        reach=.551 if side%2==0 else .848
        for j in range(count):
            u=span*((j+.5)/count-.5)
            frieze(facade,u,-reach,z+.866,.124,'shadowgold')
        place(g,facade,0,.234,0,side*pi/2)
    for j in range(9):
        h=.165+.045*(4-abs(j-4))
        batter(g,(j-4)*.14,.375,z+.988,.134,.267,h,.018,'shrine' if j%2 else 'leaf')
    solar_crest(g)
    for s in (-1,1):
        x=s*.935
        g.pillar(x,.487,z,.049,.020,1.349,'shadowgold',9)
        spun(g,x,.487,[(z+1.335,.011),(z+1.369,.039),(z+1.425,.001)],8,['leaf','honey'])
        banner=Joinery()
        crest_banner(banner,.084*s,0,z+1.258,.420,.723)
        place(g,banner,x,.462,0,-.24*s)
        for j in range(5):
            t=(j-2)/2
            leaf(g,(s*.794,-.145,z+.664),(s*(.932+.161*abs(t)),-.130+.229*t,z+.987+.210*(1-abs(t))),
                 (s*.45,1,.05),.065,'darkred' if j%2 else 'quill','leaf')
        offering(g,s*.740,-.462)


def build(outdir):
    reset_scene()
    g=Joinery()
    clipped(g,0,0,0,3.84,3.84,.090,'tufadark',.055)
    for i in range(4):
        terrace(g,i,3.72-.550*i,3.46-.525*i,.088+i*.454)
    # Crown landing and the stair's short final bridge above the notched retaining walls.
    clipped(g,0,.307,SUMMIT-.042,2.055,1.526,.042,'coping',.028)
    for s in (-1,1):
        clipped(g,s*.870,-.598,SUMMIT-.042,.316,.389,.042,'coping',.022)
    staircase(g)
    shrine(g)
    obj=finish_building(g,ID,PAINT)
    obj.data.calc_loop_triangles()
    print(f'{ID}: {len(obj.data.loop_triangles)} sculpted triangles; {tuple(obj.dimensions)}',flush=True)
    add_socket('SOCKET_RALLY',(0,-1.87,.085))
    add_socket('SOCKET_FIRE_01',(-.74,-.462,SUMMIT+.214))
    outdir.mkdir(parents=True,exist_ok=True)
    export_glb(str(outdir/(ID+'.glb')),export_yup=True,export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    directory,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/buildings')
    for _ in selected_assets((ID,),only,key=str):
        build(directory)
