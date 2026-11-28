"""Ten late-medieval buildings, from the orthographic sheets in concepts/m18_age_evolution."""
import sys
from importlib import import_module
from math import cos, pi, sin, tau
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
from building_craft import Joinery, palette
from common_utils import add_socket, export_glb, reset_scene
from gen_m15_core_buildings import HOUSE_PAINT, YARD_PAINT, house_roof
from gen_wave2_timber import breeze
from generator_cli import generator_args, selected_assets
from m9c_fort_helpers import COLORS, PROFILES, oak_portal, relief
from pbr_craft import finish_pbr
from royal_masonry import clipped, lancet, place, spun


MILL_PAINT = {
    'limestone': ('c6a978', 'stone'), 'sunstone': ('cfb78d', 'stone'),
    'ochreblock': ('ae926b', 'masonry'), 'milljoint': ('8d775b', 'masonry'),
    'millplaster': ('d0a063', 'plaster'), 'oldshake': ('655540', 'shingle'),
    'endshake': ('7c684d', 'shingle'), 'dryshake': ('826e55', 'shingle'),
    'sailcloth': ('f2dfbc', 'cloth'), 'seam': ('c8ae81', 'cloth'),
    'rope': ('ac8961', 'rope'), 'floursack': ('d9c39e', 'cloth'),
}
CX, CY = -.29, .02
HUB = (CX, -.64, 1.94)


def drum(g):
    """Bonded voussoirs follow the eight battered faces, with an actual mortar bed between courses."""
    rings = ((0, .494), (.17, .488), (1.05, .43), (1.90, .351))
    spun(g, CX, CY, rings, 8, ['milljoint']*3, pi/8)
    for row in range(19):
        z0, z1 = row*.099+.002, (row+1)*.099-.002
        for face in range(8):
            yaw = face*tau/8
            def wall(t, z, lip):
                r = (.495-.144*z/1.90)
                u = (2*t-1)*r*sin(pi/8)
                v = -(r*cos(pi/8)+lip)
                return (CX+u*cos(yaw)-v*sin(yaw), CY+u*sin(yaw)+v*cos(yaw), z)
            cuts = [0., .21, .60, 1.] if (row+face)%2 else [0., .39, .79, 1.]
            for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
                a += .004
                b -= .004
                shade = ('limestone','sunstone','limestone','ochreblock')[(face+2*j+row*7)%4]
                rise = .0015*sin(row*7+face*13+j)
                outline = [(a,z0+.006),(a+.014,z0),(b-.012,z0+rise),(b,z0+.007),
                           (b,z1-.006),(b-.015,z1),(a+.012,z1+rise),(a,z1-.008)]
                g.rings([[wall(t,z,lip) for t,z in outline] for lip in (-.004,.009+rise)], shade)
    # Each buttress flares towards the soil. Its coping sheds water clear of the base.
    for face in (0,2,4,6):
        pier = Joinery()
        for i in range(6):
            z = i*.109
            width = .122-.038*z
            depth = .182-.15*z
            clipped(pier,0,-.403-depth/2,z,width,depth,.109,'sunstone' if i%3 else 'ochreblock',.009)
        place(g,pier,CX,CY,0,(face+.5)*pi/4)
    doors = Joinery()
    oak_portal(doors,0,0,.163,.32)
    for side in (-1,1):
        for course in range(4):
            clipped(doors,side*.098,-.007,course*.061,.034,.038,.058,'sunstone',.004)
    for i in range(9):
        a,b=(i+.025)*pi/9,(i+.975)*pi/9
        doors.front([(r*cos(t),.236+r*sin(t)) for r,t in
                     ((.082,a),(.082,b),(.119,b),(.119,a))],-.023,.041,'limestone')
    place(g,doors,CX,CY-.466,.01)
    lancet(g,CX,CY-.408,.72,.098,.238,'sunstone',False)
    lancet(g,CX,CY-.347,1.51,.087,.21,'sunstone',False)
    for k in (2,4,6):
        shutter = Joinery()
        lancet(shutter,0,-.382,1.23,.113,.23,'sunstone',False)
        place(g,shutter,CX,CY,0,k*pi/4)


def gallery(g):
    # A ring of individually laid deck boards with knee braces and two handrail courses.
    sides, inner, outer, z = 12,.40,.611,.95
    def p(a,r,h):
        return (CX+r*cos(a), CY+r*sin(a), h)
    for i in range(sides):
        a,b = (i+.5)*tau/sides,(i+1.5)*tau/sides
        for j in range(4):
            t,u = a+(b-a)*(j+.015)/4,a+(b-a)*(j+.985)/4
            g.horizontal([p(t,inner,z)[:2],p(t,outer,z)[:2],p(u,outer,z)[:2],p(u,inner,z)[:2]],
                         z,.037,'wood' if (j+i)%3 else 'oak')
        g.stick(p(a,outer-.03,z+.009),p(a,outer-.03,z+.24),.024,'oak')
        g.stick(p(a,inner,.70),p(a,outer-.015,z-.009),.046,'wood',n=5)
        for h,w in ((z-.008,.059),(z+.124,.017),(z+.232,.03)):
            g.stick(p(a,outer-.025,h),p(b,outer-.025,h),w,'wood')


def mill_cap(g):
    # The ogee hood is clad with oversailing courses of oak shakes.
    profile = [(1.865,.420),(1.916,.464),(1.975,.405),(2.049,.352),(2.128,.321),
               (2.214,.292),(2.288,.244),(2.352,.171),(2.409,.093),(2.45,.033)]
    spun(g,CX,CY,profile,32,['oldshake']*(len(profile)-1),pi/32)
    for row,((low,wide),(high,narrow)) in enumerate(zip(profile,profile[1:])):
        count = max(9,round(wide*88))
        def shingle(angle,r,h):
            return (CX+r*cos(angle),CY+r*sin(angle),h)
        for j in range(count):
            a = tau*(j+.43*(row%2)+.012)/count
            b = a+tau*.971/count
            mid = (a+b)/2
            front = [shingle(a,narrow+.006,high+.003),shingle(b,narrow+.006,high+.003),
                     shingle(b,wide+.012,low),shingle(mid,wide+.017,low-.009),
                     shingle(a,wide+.012,low)]
            back = [shingle(angle,wide-.001,low-.004) for angle in (b,mid,a)]
            g.solid(front+back,[(0,1,2,3,4),(2,5,6,3),(3,6,7,4)],('oldshake','dryshake','endshake','oldshake')[(j*7+row)%4])
    g.stick((CX,CY,2.41),(CX,CY,2.68),.024,'bronze',.017,n=10)
    breeze(g,CX,CY,2.67,.235,.072)
    g.stick((CX,-.28,HUB[2]),HUB,.138,'wood',.112,n=12)


def grain_store(g):
    cx,cy=.51,.12
    clipped(g,cx,cy,0,.79,1.107,.094,'ochreblock',.026)
    g.front([(cx-.377,.087),(cx+.377,.087),(cx+.377,.708),(cx,.997),(cx-.377,.708)],
            cy-.535,1.07,'millplaster')
    house_roof(g,cx,cy,.708,.814,1.16,.305,False,8,13)
    # Pilaster quoins return around the corners. Windows and shutters are inset in stone frames.
    for s in (-1,1):
        for t in (-1,1):
            for i in range(7):
                clipped(g,cx+s*.36,cy+t*.516,.092+i*.087,.09 if i%2 else .115,
                        .107 if i%2 else .083,.085,'sunstone' if i%3 else 'limestone',.006)
    for k in range(2):
        yy=cy+(k-.5)*.50
        frame=Joinery()
        lancet(frame,0,0,0,.14,.22,'limestone',False)
        place(g,frame,cx+.38,yy,.34,pi/2)
    # Sack hoist and open, plank-shuttered loading bay in the south gable.
    front=cy-.553
    g.box(cx,front,.085,.47,.029,.52,'dark')
    for side in (-1,1):
        for j in range(4):
            x=cx+side*(.244+.027*j)
            g.bevel_box(x,front-.016,.092,.026,.036,.52,'wood' if j%2 else 'adze',.004)
        for z in (.20,.47):
            g.box(cx+side*.286,front-.037,z,.102,.022,.025,'iron')
    g.bevel_box(cx,front-.026,.607,.63,.09,.057,'oak',.008)
    g.stick((cx,front+.06,.67),(cx,front-.235,.67),.041,'wood')
    g.stick((cx,front-.02,.54),(cx,front-.148,.665),.026,'oak')
    g.stick((cx,front-.208,.672),(cx,front-.208,.354),.012,'rope',n=8)
    for j,(x,y,z) in enumerate([(-.13,0,.071),(.019,0,.071),(.148,0,.071),(-.062,0,.168),
                                (.088,0,.179),(.019,0,.265),(0,-.207,.257)]):
        bag=[]
        for t,rad in ((0,.69),(.18,.99),(.53,1),(.85,.76),(.935,.23),(1,.37)):
            bag.append([(cx+x+rad*.082*cos(a*tau/12),front-.022+y+rad*.067*sin(a*tau/12),
                         z+t*.101+.002*sin(a*tau/4+j)) for a in range(12)])
        g.rings(bag,'floursack')
    # Treads sit directly on the soil and follow the loading-bay sill.
    for i in range(2):
        clipped(g,cx,front-.101+.049*i,.003,.422,.071,.028+i*.027,'limestone',.006)
    # A spare runner stone rests on its skids by the tower. Leave the eye open;
    # the spiral furrows on the grinding face catch a sliver of light.
    mx,my=-.91,.218
    for off in (-.080,.080):
        g.box(mx+off,my,0,.049,.298,.035,'wood')
    for i in range(24):
        a,b=tau*i/24,tau*(i+1)/24
        def rim(t,r):
            return (mx+r*cos(t),my+r*sin(t))
        g.horizontal([rim(a,.037),rim(a,.158),rim(b,.158),rim(b,.037)],
                     .035,.062,'sunstone' if i%7==0 else 'limestone')
        if i%2:
            g.stick((*rim(a,.053),.098),(*rim(a+.19,.146),.098),.005,'milljoint',n=4)


def mill_sails():
    g=Joinery()
    for blade in range(4):
        angle=(blade+.50)*pi/2
        def p(r,u,y):
            return (r*sin(angle)+u*cos(angle),y,r*cos(angle)-u*sin(angle))
        def canvas(r,t):
            u=t*(.064+.05*(r-.234)/.672)
            # Cloth bows between the sewn cross seams and twisted leeches.
            sag=.018*(1-t*t)+.007*sin(pi*(r-.234)/.084)**2
            return p(r,u,-.021-sag)
        g.stick(p(.024,0,0),p(.908,0,-.012),.046,'wood',.020,8)
        for side in (-1,1):
            g.stick(p(.227,side*.066,-.014),p(.909,side*.112,-.015),.019,'oak',.012,6)
        for j in range(9):
            r=.234+j*.0834
            w=.064+.049*j/8
            g.stick(p(r,-w,-.011),p(r,w,-.011),.013,'oak',n=5)
        for row in range(8):
            for col in range(4):
                r=.237+row*.0834
                t=-1+col*.5
                face=[canvas(r,t),canvas(r,t+.5),canvas(r+.080,t+.5),canvas(r+.080,t)]
                g.rings([face,[(x,y+.006,z) for x,y,z in face]],'sailcloth')
            for side in (-1,1):
                a,b=canvas(r,side),p(r,side*(.067+row*.006),-.005)
                g.stick(a,b,.009,'rope',n=5)
        # The working face shows the hemp bolt ropes and battens over the flax.
        # Carry the binding over the camber, so it reads from the game camera.
        for row in range(1,8):
            r=.235+row*.0834
            left=canvas(r,-1)
            mid=canvas(r,0)
            right=canvas(r,1)
            for a,b in ((left,mid),(mid,right)):
                g.stick((a[0],a[1]-.004,a[2]),(b[0],b[1]-.004,b[2]),.011,'rope',n=5)
        for side in (-1,1):
            g.stick(p(.232,.067*side,-.029),p(.913,.115*side,-.03),.012,'oak',n=6)
    for a,b,width,mat in ((-.11,-.081,.095,'bronze'),(-.081,-.039,.167,'wood'),
                           (-.039,.022,.145,'iron'),(.022,.093,.117,'wood')):
        g.stick((0,a,0),(0,b,0),width,mat,n=16)
    return g


def animate_sails(obj, first_vertex, pivot):
    # The sails retain world-space bind coordinates so the static asset validator
    # and the animated client agree on the envelope at frame zero.
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.object.mode_set(mode='OBJECT')
    for v in obj.data.vertices:
        v.select=v.index>=first_vertex
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.separate(type='SELECTED')
    bpy.ops.object.mode_set(mode='OBJECT')
    sails=next(o for o in bpy.context.scene.objects if o.type=='MESH' and o!=obj)
    sails.name='Canvas_Sails'
    axle=add_socket('Mill_Axle',pivot)
    sails.parent=axle
    sails.location=-pivot
    scene=bpy.context.scene
    scene.render.fps=24
    scene.frame_start,scene.frame_end=0,120
    for frame in (0,30,60,90,120):
        axle.rotation_euler.y=tau*frame/120
        axle.keyframe_insert(data_path='rotation_euler',index=1,frame=frame)
    action=axle.animation_data.action
    action.name='idle'
    for curve in action.layers[0].strips[0].channelbag(axle.animation_data.action_slot).fcurves:
        for key in curve.keyframe_points:
            key.interpolation='LINEAR'
    scene.frame_set(0)


RECIPES=(
    ('house_west_europe_imperial','m18_residences_and_barracks','house',()),
    ('barracks_west_europe_imperial','m18_residences_and_barracks','barracks',()),
    ('archery_range_west_europe_castle','m18_archery_courts','archery',(False,)),
    ('archery_range_west_europe_imperial','m18_archery_courts','archery',(True,)),
    ('stable_west_europe_castle','m18_stables','stable',(False,)),
    ('stable_west_europe_imperial','m18_stables','stable',(True,)),
    ('blacksmith_west_europe_imperial','m18_forge_and_exchange','smith',()),
    ('market_west_europe_imperial','m18_forge_and_exchange','market',()),
    ('mill_castle',None,None,()), ('watch_tower_imperial','m18_watchtower','tower',()),
)


def build(directory, name, module, recipe, args):
    reset_scene()
    geometry=Joinery()
    extra=HOUSE_PAINT | YARD_PAINT
    rotor_start=None
    if module:
        parts=import_module(module)
        getattr(parts,recipe)(geometry,*args)
        extra |= getattr(parts,'PAINT',{})
    else:
        drum(geometry)
        gallery(geometry)
        mill_cap(geometry)
        grain_store(geometry)
        rotor_start=len(geometry.verts)
        place(geometry,mill_sails(),*HUB)
        extra |= MILL_PAINT
    lo=[min(p[axis] for p in geometry.verts) for axis in range(3)]
    hi=[max(p[axis] for p in geometry.verts) for axis in range(3)]
    offset=Vector(((lo[0]+hi[0])/2,(lo[1]+hi[1])/2,lo[2]))
    for p in geometry.verts:
        p-=offset
    for socket in bpy.context.scene.objects:
        if socket.type=='EMPTY':
            socket.location-=offset
    pigments=palette(COLORS | {k:v[0] for k,v in extra.items()})
    profiles=PROFILES | {k:v[1] for k,v in extra.items()}
    obj=geometry.object(name,pigments,ao=True)
    finish_pbr(obj,[profiles[tag] for tag in geometry.materials],texture_size=1024)
    if rotor_start is not None:
        animate_sails(obj,rotor_start,Vector(HUB)-offset)
    total=0
    for obj in bpy.context.scene.objects:
        if obj.type=='MESH':
            obj.data.calc_loop_triangles()
            total+=len(obj.data.loop_triangles)
    if not 16000<=total<=36000:
        raise ValueError(f'{name}: {total} triangles, expected 16000–36000')
    export_glb(str(directory/(name+'.glb')),export_tangents=True,export_vertex_color='ACTIVE')
    print(f'[blender-gen] {name}: {total:,} triangles',flush=True)


if __name__=='__main__':
    out,only=generator_args(default_directory=Path(__file__).resolve().parents[2]/'client/public/assets/models/buildings')
    for asset_id,module,recipe,args in selected_assets(RECIPES,only):
        build(out,asset_id,module,recipe,args)
