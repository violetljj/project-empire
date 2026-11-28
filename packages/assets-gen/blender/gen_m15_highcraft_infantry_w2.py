"""Seven M15 infantry, built from their orthographic costume sheets at 7 heads tall."""
from math import cos, pi, radians, sin, tau
from pathlib import Path
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Quaternion, Vector
import pbr_craft as pbr
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from hero_figures import OPEN, drape
from m15_humanoid_craft import bead, garment_uv, piping, refine, team_surface
from m15_humanoid_motion import ease, ground_export
from m15_infantry_w2_gear import field_gear, royal_gear
from unit_mesh import UnitMesh


# Rest-space contact points drive both the equipment sculpture and the arm solver.
FIREARM_GRIP = ((-.112,-.106,.530),(.125,-.160,.566))
GRIPS = {kind:dict(zip(('R','L'),map(Vector,points))) for kind,points in {
    'shield_swordsman': ((-.158,-.065,.400),(.152,-.095,.504)),
    'halberdier': ((-.142,-.120,.700),(.076,-.130,.480)),
    'skirmisher': ((-.169,-.052,.597),(.150,-.094,.486)),
    'heavy_crossbowman': FIREARM_GRIP,
    'hand_cannoneer': FIREARM_GRIP,
    'hand_cannoneer_guard': FIREARM_GRIP,
    'royal_longbowman': ((-.032,-.115,.551),(.155,-.105,.567)),
}.items()}
ELITES = ('hand_cannoneer_guard','royal_longbowman')
# Pigment is vertex colour; profile selects an independent measured surface swatch.
PIGMENTS = {
    'steel':('steel',(.40,.46,.50)), 'silver':('steel',(.78,.84,.84)),
    'iron':('cast_iron',(.18,.19,.21)), 'brass':('gilt_bronze',(.69,.39,.13)),
    'gold':('gold',(.88,.59,.19)), 'mail':('mail',(.40,.44,.46)),
    'lamellar':('lamellar',(.32,.32,.31)), 'leather':('leather',(.37,.17,.078)),
    'darkleather':('leather',(.115,.071,.048)), 'wood':('wood',(.42,.23,.106)),
    'wicker':('wood',(.62,.42,.21)), 'red':('cloth',(.42,.072,.055)),
    'ochre':('cloth',(.59,.33,.105)), 'olive':('cloth',(.206,.214,.09)),
    'blue':('cloth',(.052,.12,.23)), 'navy':('cloth',(.038,.053,.125)),
    'linen':('cloth',(.68,.59,.46)), 'black':('cloth',(.041,.038,.042)),
    'skin':('skin',(.61,.33,.19)), 'silk':('silk',(.23,.09,.084)),
    'quilt':('cloth',(.36,.28,.18))
}

def limb_contour(brush, start, end, stops, tag, sides=14):
    """Elliptical cross-sections normal to the limb, tapered through real joints."""
    axis=(end-start).normalized()
    tangent=axis.cross(Vector((0,1,0)))
    if tangent.length<.01:
        tangent=axis.cross(Vector((1,0,0)))
    tangent.normalize()
    normal=axis.cross(tangent)
    rings=[]
    for t, width, depth in stops:
        center=start.lerp(end,t)
        rings.append([center+width*cos(tau*j/sides)*tangent+depth*sin(tau*j/sides)*normal
                      for j in range(sides)])
    brush.sections(rings,tag)


def body(m,k):
    """Seven anatomical heads from boot sole to the exposed cranial mesh apex."""
    heavy=k in ('shield_swordsman','halberdier','hand_cannoneer_guard')
    light=k in ('skirmisher','royal_longbowman')
    sleeve={'royal_longbowman':'linen','skirmisher':'quilt','hand_cannoneer':'team',
            'heavy_crossbowman':'red'}.get(k,'mail')
    trouser='navy' if k in ('royal_longbowman','hand_cannoneer') else 'darkleather'
    m.bone('Root',(0,0,0)); m.bone('Chest',(0,0,.535),'Root'); m.bone('Head',(0,0,.845),'Chest')
    torso=m.brush('Chest')
    torso.loft([(0,.006,.436,.079,.052),(0,.006,.476,.092,.058),(0,.005,.511,.087,.055),
                (0,.003,.553,.077,.048),(0,.001,.613,.081,.051),(0,0,.672,.098,.060),
                (0,-.001,.72,.109,.062),(0,.001,.751,.109,.061),(0,.003,.777,.110,.056),
                (0,.005,.791,.112,.050),(0,.005,.808,.065,.041),(0,.005,.814,.039,.034)],sleeve,20)
    torso.loft([(0,.002,.793,.045,.039),(0,.002,.812,.04,.035),(0,.004,.839,.034,.035),
                (0,.004,.866,.036,.034)],'black',16)
    skull=m.brush('Head')
    chin=(0,-.026,.840); crown=(0,.004,.980)
    rings=[]
    for z,cy,w,d in ((.845,-.015,.023,.026),(.854,-.007,.032,.036),(.873,0,.042,.046),
                     (.892,.002,.048,.052),(.905,0,.051,.055),(.924,.002,.052,.056),
                     (.946,.006,.048,.052),(.964,.007,.035,.041),(.976,.006,.017,.021)):
        rings.append([(w*cos(tau*j/20),cy+d*sin(tau*j/20),z) for j in range(20)])
    skull.sections(rings,'black',(False,False))
    for ring,tip in ((rings[0],chin),(rings[-1],crown)):
        skull.solid(ring+[tip],[(j,(j+1)%20,20) for j in range(20)],'black')
    for s,side in ((-1,'R'),(1,'L')):
        hip=Vector((s*.056,.004,.490)); knee=Vector((s*.066,-.013+s*.009,.260))
        ankle=Vector((s*(.087 if light else .078),.006+s*.022,.055))
        shoulder=Vector((s*.126,0,.795)); palm=Vector(GRIPS[k][side])
        # Project the elbow toward the flank, keeping both arms anatomically comparable in length.
        ray=palm-shoulder; pole=Vector((s*.11,.15,-.19))
        bend=(pole-pole.project(ray)).normalized()
        elbow=shoulder.lerp(palm,.49)+bend*max(.001,.192**2-(ray.length*.49)**2)**.5
        wrist=elbow.lerp(palm,.85)
        joints=(('Thigh',hip,'Root'),('Shin',knee,'Thigh.'+side),('Hem',hip,'Thigh.'+side),
                ('Arm',shoulder,'Chest'),('Fore',elbow,'Arm.'+side),('Hand',wrist,'Fore.'+side))
        for name,point,parent in joints:
            m.bone(name+'.'+side,point,parent)
        thigh,shin,arm,fore,hand=(m.brush(name+'.'+side) for name in ('Thigh','Shin','Arm','Fore','Hand'))
        limb_contour(thigh,hip,knee,[(-.08,.042,.046),(.10,.053,.056),(.25,.056,.057),
                    (.47,.053,.051),(.65,.045,.043),(.82,.038,.038),(.94,.035,.035),
                    (1.05,.031,.030)],trouser)
        limb_contour(shin,knee,ankle,[(-.065,.031,.032),(.04,.033,.034),(.18,.040,.040),
                    (.30,.042,.043),(.44,.038,.038),(.57,.032,.034),(.75,.024,.026),
                    (.92,.023,.026),(1.1,.025,.027)],'leather' if light else 'darkleather')
        if heavy:
            # A creased lamina follows the shin; leather and a seam remain visible at the back.
            rows=[]
            for t,w,d in ((.07,.031,.032),(.14,.034,.038),(.30,.041,.043),(.48,.035,.039),
                          (.68,.029,.034),(.86,.023,.029),(.94,.020,.028)):
                p=knee.lerp(ankle,t)
                rows.append([(p.x+sin(a)*w,p.y-cos(a)*d-.002,p.z+.008*(1-abs(a)/1.42))
                             for a in (1.42*j/6 for j in range(-6,7))])
            pts=[p for row in rows for p in row]
            shin.solid(pts,[(r*13+j,r*13+j+1,(r+1)*13+j+1,(r+1)*13+j)
                            for r in range(len(rows)-1) for j in range(12)],'iron' if k=='hand_cannoneer_guard' else 'steel')
        else:
            for t,r in ((.28,.043),(.52,.036),(.76,.027)):
                limb_contour(shin,knee,ankle,[(t-.015,r,r+.001),(t+.025,r-.001,r+.001)],
                             'leather' if light else 'darkleather',12)
        # Hand-lasted boot with an ankle, waisted instep, flared heel and broad turned toe.
        footprint=[(-.019,.034),(.020,.034),(.024,.021),(.020,-.009),(.024,-.042),
                   (.020,-.070),(.007,-.086),(-.012,-.082),(-.023,-.062),(-.025,-.038),
                   (-.019,-.013),(-.022,.014)]
        rings=[]
        for z,w,l,y in ((0,.97,.96,0),(.010,1,1,0),(.018,1,1,0),(.028,.97,.96,.001),
                        (.041,.90,.79,.002),(.059,.83,.48,.005),(.074,.77,.40,.006)):
            rings.append([(ankle.x+s*dx*w-s*.10*dy,ankle.y+dy*l+y,
                           z+max(0.,-dy-.036)*.14*(z>.018)) for dx,dy in footprint])
        shin.sections(rings[:2],'black'); shin.sections(rings[1:],'leather' if light else 'darkleather')
        limb_contour(arm,shoulder,elbow,[(-.10,.024,.028),(.02,.043,.045),(.16,.048,.047),
                   (.33,.046,.046),(.53,.039,.041),(.73,.035,.036),(.91,.031,.032),
                   (1.055,.029,.030)],sleeve)
        limb_contour(fore,elbow,wrist,[(-.09,.026,.028),(.06,.032,.033),(.26,.035,.035),
                    (.44,.031,.031),(.63,.026,.028),(.83,.022,.023),(1.09,.019,.020)],
                    sleeve if k=='hand_cannoneer' else 'leather' if light else 'mail')
        limb_contour(fore,elbow,wrist,[(.47,.033,.032),(.51,.034,.034),(.71,.028,.029),
                    (.90,.024,.026),(.96,.023,.023)],'steel' if heavy else 'leather')
        x,y,z=palm
        hand.loft([(x,y,z-.024,.013,.013),(x,y,z-.016,.020,.019),
                   (x,y,z+.002,.022,.019),(x,y+.003,z+.018,.017,.015)],'darkleather',12)
        for j in range(4):
            dz=(j-1.5)*.009
            a=Vector((x+s*.012,y-.010,z+dz)); b=Vector((x-s*.011,y-.011,z+dz-.002))
            limb_contour(hand,a,b,[(0,.004,.005),(.20,.005,.006),(.55,.005,.006),(1,.004,.004)],
                         'iron' if heavy else 'leather',7)
        hand.rod((x-s*.013,y+.005,z+.012),(x-s*.014,y-.016,z+.004),.009,.006,'darkleather',9)

def ring_angles(count):
    return [tau*i/count for i in range(count)]

def armour_shell(brush, rows, tag, sides=24, pleats=0, flute=0):
    """Turn rolled plates and fitted cloth around the front-to-back torso oval."""
    def point(z,w,d,cy,a):
        relief=1+flute*cos(pleats*a)
        return (w*sin(a)*relief,cy-d*cos(a)*relief,z)
    angles=ring_angles(sides)
    brush.sections([[point(*row,a) for a in angles] for row in rows],tag,(False,True))

def headwear(m,k,royal,guard):
    h=m.brush('Head')
    kettle=k=='heavy_crossbowman'
    morion=k=='hand_cannoneer'
    sallet=k=='halberdier'
    count=40 if guard or royal else 24
    armour_shell(h,[(.846,.032,.046,-.002),(.858,.044,.063,-.003),(.897,.053,.071,0),
                    (.919,.053,.069,0),(.930,.052,.064,.001)],'black',count)
    if royal or k=='skirmisher':
        # Open the cowl around the cheeks, then close its rim above the brow.
        rows=[(.824,.073,.076,.012,.40),(.848,.069,.073,.008,.52),(.877,.063,.070,.004,.69),
              (.907,.060,.073,.002,.69),(.931,.060,.077,0,.50),(.945,.058,.077,-.002,.08),
              (.958,.053,.064,.002,0),(.974,.041,.050,.009,0),(.983,.026,.035,.015,0),(.989,.004,.010,.023,0)]
        def hood_point(z,w,d,cy,a):
            fold=1+.035*cos(8*a)
            brow=.007*max(0,cos(a))**6 if .930<z<.95 else 0
            return (w*sin(a)*fold,cy-d*cos(a)*fold,z-brow)
        loops=[[hood_point(z,w,d,cy,gap+(tau-2*gap)*j/count) for j in range(count+1)]
               for z,w,d,cy,gap in rows]
        drape(h,loops,'navy' if royal else 'olive')
        trim='gold' if royal else 'ochre'
        for j in (0,-1):
            piping(h,[r[j] for r in loops[:6]],.0015,trim,5)
        armour_shell(h,[(.835,.040,.045,0),(.853,.052,.065,0),(.875,.054,.072,-.001),
                        (.899,.050,.072,-.002),(.905,.051,.073,-.002)],'black' if royal else 'linen',count)
        for z in (.867,.888):
            piping(h,[(.047*sin(a),-.008-.065*cos(a),z+.004*sin(a)) for a in (-.88,-.55,0,.55,.88)],
                   .0015,'navy' if royal else 'ochre',5)
        return
    steel='iron' if guard else 'steel'
    trim='brass' if guard else 'silver'
    rear=.020 if sallet else .004
    upper=[(.918,.058,.066,.002),(.927,.060,.071,.002),(.948,.056,.066,.004),
           (.969,.044,.055,.005),(.981,.029,.037,.005),(.989,.010,.013,.005),(.992,.002,.003,.005)]
    armour_shell(h,upper,steel,count,12 if guard else 0,.034 if guard else 0)
    if kettle or morion or sallet:
        def brim(scale,drop,a):
            lift=.028*abs(cos(a))**4 if morion else -.024*max(0,-cos(a))**2 if sallet else -.008
            return (.077*scale*sin(a),.003-(.081+rear*max(0,-cos(a)))*scale*cos(a),.924+drop+lift*(scale-.70)/.32)
        rings=[[brim(scale,drop,a) for a in ring_angles(count)] for scale,drop in ((.71,0),(.85,-.002),(1,-.006),(1.018,-.008))]
        h.sections(rings,steel,OPEN)
        piping(h,rings[-1]+[rings[-1][0]],.0017,trim,5)
    if morion:
        outline=[(0,-.066,.931),(0,-.042,.967),(0,.008,.998),(0,.052,.973),(0,.068,.932)]
        h.plate(outline,(.005,0,0),'silver')
    if kettle or morion:
        armour_shell(h,[(.844,.040,.050,-.001),(.865,.048,.066,-.001),(.892,.053,.072,-.002),
                         (.899,.052,.071,-.002)],'mail' if kettle else 'black',count)
        if kettle:
            for sign in (-1,1):
                h.plate([(sign*x,y,z) for x,y,z in ((.050,-.022,.920),(.058,-.007,.914),(.050,.018,.873),(.042,-.032,.861))],
                        (sign*.004,0,0),'steel')
    else:
        armour_shell(h,[(.839,.024,.036,-.002),(.849,.039,.057,-.003),(.864,.049,.067,-.004),
                        (.891,.055,.077,-.005),(.909,.056,.076,-.004)],steel,count,12,.030 if guard else .008)
        armour_shell(h,[(.909,.056,.076,-.004),(.912,.057,.077,-.004)],trim,count)
        if guard:
            for z in (.865,.879,.893):
                for sign in (-1,1):
                    line=[(sign*.055*sin(a),-.007-.074*cos(a),z+.002*sin(a)) for a in (.12,.33,.54,.75,1.)]
                    piping(h,line,.0018,'black',6)
        elif not sallet:
            h.plate([(0,-.081,.875),(-.0025,-.084,.925),(0,-.081,.938),(.0025,-.084,.925)],
                    (0,.002,0),'silver')


def upper_armour(m,k,royal,guard):
    c=m.brush('Chest')
    tag={'shield_swordsman':'blue','halberdier':'steel','heavy_crossbowman':'lamellar',
         'hand_cannoneer':'leather','skirmisher':'leather','hand_cannoneer_guard':'iron','royal_longbowman':'navy'}[k]
    n=40 if royal or guard else 24
    profile=[(.511,.092,.062,0),(.551,.084,.062,0),(.598,.092,.071,0),(.664,.107,.081,-.001),
             (.715,.119,.085,-.001),(.756,.116,.077,0),(.784,.107,.064,0),(.803,.060,.047,.001)]
    armour_shell(c,profile,tag,n)
    if k in ('halberdier','hand_cannoneer_guard'):
        # Flutes fan outward from the fitted waist to the pectoral curve.
        for j in range(-6 if guard else -4,7 if guard else 5):
            path=[]
            for i,(z,w,d,cy) in enumerate(profile[1:]):
                a=j*(.12 if guard else .16)*(.38+.61*sin(i*pi/10))
                path.append((w*sin(a),cy-d*cos(a)-.0015,z))
            piping(c,path,.0025 if j%2 else .003,('brass' if j%3==0 else 'steel') if guard else 'silver',6)
        for z,w,d in ((.549,.088,.066),(.531,.093,.067),(.514,.099,.069)):
            armour_shell(c,[(z-.010,w,d,0),(z-.006,w+.002,d+.002,0),(z+.010,w-.006,d-.004,0)],
                         'brass' if guard and z==.531 else 'steel',n)
    if k=='heavy_crossbowman':
        for z,w,d in ((.582,.093,.068),(.634,.104,.078),(.692,.116,.085),(.749,.119,.084)):
            armour_shell(c,[(z-.006,w+.003,d+.003,0),(z+.003,w,d,0)],'darkleather',24)
            for a in (-1.02,-.68,-.34,0,.34,.68,1.02):
                c.jewel((w*sin(a),-d*cos(a)-.004,z),(.0025,.002,.0025),'brass')
    if k in ('skirmisher','royal_longbowman'):
        def cape_point(z,w,d,a):
            fall=-(.84*max(0,-cos(a))**4+.07*cos(6*a)) if royal else .38*sin(a+.6)+.09*cos(7*a)
            return (w*sin(a),.003-d*cos(a),z+(.817-z)*fall)
        rows=((.817,.053,.054),(.799,.081,.065),(.779,.121,.080),(.752,.150,.086),(.727,.157,.092))
        rings=[[cape_point(*row,a) for a in ring_angles(n)] for row in rows]
        c.sections(rings,'navy' if royal else 'olive',OPEN)
        piping(c,rings[-1]+[rings[-1][0]],.002,'gold' if royal else 'ochre',6)
    else:
        armour_shell(c,[(.770,.121,.073,.002),(.781,.115,.068,.002),(.797,.088,.056,.002),
                        (.813,.058,.052,.002),(.824,.048,.047,.002)],'mail' if k!='hand_cannoneer' else 'darkleather',n)
    if k in ('shield_swordsman','royal_longbowman'):
        def jewelpoint(r,theta):
            x=r*sin(theta)
            return (x,-.088+.26*abs(x)**1.3,.684+r*cos(theta))
        for j,a in enumerate(ring_angles(12 if royal else 9)):
            c.plate([jewelpoint(.016,a-.15),jewelpoint(.042 if j%2==0 else .031,a),jewelpoint(.016,a+.15)],
                    (0,.002,0),'gold' if royal else 'linen')
        bead(c,(0,-.087,.684),(.016,.004,.016),'gold' if royal else 'linen',12)
    if guard or k in ('shield_swordsman','halberdier','heavy_crossbowman'):
        for sign,side in ((-1,'R'),(1,'L')):
            shoulder=m.brush('Arm.'+side)
            for i in range(3 if guard or k=='halberdier' else 2):
                z=.796-i*.022
                courses=((.129,.001,-.019,.041,.050),(.129,.001,-.015,.045,.053),(.126,.002,.001,.043,.050),
                         (.124,.003,.012,.028,.034),(.124,.003,.017,.008,.011))
                rows=[(sign*(x+i*.006),y,z+dz,w,d) for x,y,dz,w,d in courses]
                shoulder.loft(rows,'iron' if guard else 'steel',20)
                ring=[(rows[1][0]+.045*sin(a),.001-.053*cos(a),z-.015) for a in ring_angles(20)]
                piping(shoulder,ring+[ring[0]],.0017,'brass' if guard else 'silver',5)


def waist_and_coat(m,k,royal,guard):
    hems={'shield_swordsman':(.300,'blue'),'halberdier':(.287,'red'),'skirmisher':(.399,'linen'),
          'heavy_crossbowman':(.335,'red'),'hand_cannoneer':(.342,'leather'),'hand_cannoneer_guard':(.312,'red'),
          'royal_longbowman':(.242,'blue')}
    floor,tag=hems[k]
    trim='gold' if royal or guard or k=='halberdier' else 'linen' if k=='shield_swordsman' else 'darkleather'
    for sign,side in ((-1,'R'),(1,'L')):
        hem=m.brush('Hem.'+side)
        n=24 if royal or guard else 14
        heights=(.557,.526,.493,.445,.394,(floor+.394)/2,floor) if floor<.39 else (.557,.526,.493,.455,.421,floor)
        def panel(a,z):
            t=(.557-z)/(.557-floor)
            w,d=.088+.049*t,.065+.030*t
            fold=1+.043*cos(8*a+.5)*t
            return (sign*w*sin(a)*fold,-d*cos(a)*fold,z+.007*cos(5*a+.7)*t)
        loops=[[panel(.045+(pi-.090)*j/n,z) for j in range(n+1)] for z in heights]
        drape(hem,loops,tag)
        piping(hem,loops[-1],.0027,trim,6)
        for j in (0,-1):piping(hem,[r[j] for r in loops],.0027,trim,5)
        if royal or guard:
            for z in (floor+.009,floor+.017):
                piping(hem,[panel(.045+(pi-.090)*j/n,z) for j in range(n+1)],.0019,'brass',5)
            for j in range(9):
                a=.17+j*(pi-.34)/8; z=floor+.032
                path=[panel(a-.061,z),panel(a,z+.012),panel(a+.061,z),panel(a,z-.012),panel(a-.061,z)]
                piping(hem,path,.0015,'gold',5)
    chest=m.brush('Chest')
    armour_shell(chest,[(.548,.090,.067,0),(.554,.091,.068,0),(.568,.088,.067,0),(.572,.085,.064,0)],
                 'darkleather',24)
    for w,y,lo,hi,depth,tag in ((.016,-.068,.551,.570,.004,'brass'),(.011,-.071,.555,.566,.002,'leather')):
        chest.plate([(-w,y,lo),(w,y,lo),(w,y,hi),(-w,y,hi)],(0,depth,0),tag)
    if k in ('shield_swordsman','halberdier','royal_longbowman','hand_cannoneer_guard'):
        for flip in (1,-1):
            line=[(.079,-.050*flip,.781),(.056,-.074*flip,.740),(.022,-.085*flip,.691),
                  (-.011,-.081*flip,.645),(-.046,-.065*flip,.599),(-.071,-.052*flip,.565)]
            drape(chest,[[(x-.006,y,z-.003),(x+.006,y,z+.003)] for x,y,z in line],'team')


def archer_vambrace(m):
    # The stays and raised scrolls follow the forearm throughout the draw.
    for side in ('L','R'):
        b=m.brush('Fore.'+side)
        elbow=Vector(m.bones['Fore.'+side][0])
        palm=Vector(m.bones['Hand.'+side][0])
        axis=(palm-elbow).normalized()
        across=axis.cross(Vector((0,1,0))).normalized()
        out=axis.cross(across)
        def at(t,a,relief=0):
            return elbow.lerp(palm,t)+(.033-.012*t+relief)*(across*cos(a)+out*sin(a))
        def cuff(rows,relief,tag):
            b.sections([[at(t,a,relief) for a in ring_angles(24)] for t in rows],tag,OPEN)
        cuff((.18,.22,.31,.44,.61,.72,.81,.84),0,'leather')
        for t in (.215,.48,.81):
            cuff((t-.014,t+.014),.0018,'brass' if t!=.48 else 'darkleather')
        for j in range(6):
            a=tau*j/6
            piping(b,[at(t,a+.12*cos((t-.2)*9),.0018) for t in (.235,.33,.44,.53,.63,.73,.79)],
                   .0014,'gold',5)


def apparel(m,k):
    royal,guard=k=='royal_longbowman',k=='hand_cannoneer_guard'
    headwear(m,k,royal,guard)
    upper_armour(m,k,royal,guard)
    waist_and_coat(m,k,royal,guard)
    if royal:
        archer_vambrace(m)


def w2_arm(p, side, palm, target, twist, frame):
    """Two-link wrist solve in chest space, with the grip offset kept rigid."""
    upper,lower,hand = (p.bones[n+'.'+side] for n in ('Arm','Fore','Hand'))
    shoulder,elbow,wrist = (b.bone.head_local for b in (upper,lower,hand))
    a,b = elbow-shoulder,wrist-elbow
    ray = target - twist @ (palm-wrist) - shoulder
    direction = ray.normalized()
    d = max(abs(a.length-b.length)+1e-6,min(a.length+b.length-1e-6,ray.length))
    transport = (wrist-shoulder).rotation_difference(direction)
    pole = transport @ a
    bend = (pole-direction*direction.dot(pole)).normalized()
    along = (d*d+a.length_squared-b.length_squared)/(2*d)
    lifted = direction*along + bend*max(0.,a.length_squared-along*along)**.5
    q1 = a.rotation_difference(lifted)
    q2 = b.rotation_difference(direction*d-lifted)
    p.key(upper.name,'location',frame,ray-direction*d)
    for bone,rot in ((upper,q1),(lower,q1.inverted()@q2),(hand,q2.inverted()@twist)):
        p.key(bone.name,'rotation_euler',frame,rot.to_euler('XYZ',bone.rotation_euler))


def w2_attack(p,k,palms):
    from unit_ground_actions import specialist_body
    from unit_motion import STRIKE, attack
    if k in ('shield_swordsman','skirmisher'):
        if k=='shield_swordsman':
            attack(p,k,False)
        else:
            for f,wind,hit in STRIKE:
                p.turn('Chest',f,-10*wind+18*hit,4*wind,-28*wind+22*hit)
                p.turn('Head',f,5*wind-10*hit,0,12*wind-9*hit)
                p.turn('Arm.R',f,-112*wind-62*hit,16*wind,-18*wind)
                p.turn('Fore.R',f,-33*wind+39*hit)
                p.turn('Arm.L',f,-16*wind+15*hit)
            specialist_body(p,k,(11,16,21))
        return
    bow = k=='royal_longbowman'
    pole = k=='halberdier'
    heavy = k=='hand_cannoneer_guard'
    wind,impact,recover = (12,18,23) if pole else (15,19,23)
    R,L = palms['R'],palms['L']
    axis = Vector((-.034,.016,1)).normalized() if pole else L-R
    aim = axis.rotation_difference(Vector((-.20,-.96,.21 if pole else .09)))
    center = R if pole else (R+L)*.5
    for f in range(1,33):
        lift = ease((f-1)/(wind-1))*(1-ease((f-recover)/(32-recover)))
        punch = ease((f-wind)/(impact-wind))*(1-ease((f-impact)/(recover-impact)))
        flash = ease((f-impact+1)/2)*(1-ease((f-impact-1)/6))
        q = Quaternion().slerp(aim,lift*(.88 if pole else .95))
        q = Quaternion((1,0,0),radians((25 if pole else -9)*flash)) @ q
        dy = -.042*punch if pole else (.06 if heavy else .032)*flash
        shift = Vector(((.095 if pole else -.024)*lift,dy-.032*lift,(.142 if not pole else .088)*lift))
        goals = {s:center+shift+q@(v-center) for s,v in palms.items()}
        if pole:
            # The free left hand meets a second point on the shaft as it levels.
            goals['L'] = goals['L'].lerp(goals['R']+q@(axis*.096),lift)
        string_join = goals['R'].copy()
        if bow:
            draw = ease((f-4)/(wind-4))*(1-ease((f-recover-1)/(32-recover-1)))
            goals['R'] += Vector((-.10,.112,.085))*draw
            fraction = 1-ease((f-impact)/1.5)
            string_join = string_join.lerp(goals['R'],fraction)
        for side in ('R','L'):
            w2_arm(p,side,palms[side],goals[side],q,f)
        if bow:
            for name in ('UpperString','LowerString'):
                tip = p.bones[name].bone.head_local
                original = R-tip
                target = q.inverted()@(string_join-goals['L']) + L-tip
                p.key(name,'rotation_euler',f,original.rotation_difference(target).to_euler('XYZ'))
                p.key(name,'scale',f,(target.length/original.length,)*3)
        p.turn('Chest',f,(8 if pole else -4)*lift+6*punch,2*lift,-8*lift+8*punch)
        p.turn('Head',f,-4*lift,0,7*lift)
    specialist_body(p,k,(wind,impact,recover))


def animate_w2(rig,k,palms):
    """Bake four slotted actions; aim and recoil share one carrier between both hands."""
    from m15_humanoid_motion import smooth_skin, cloth_take
    from unit_motion import Pose, idle, foot_run, fall, ground_fall
    from mathutils import Matrix
    import bpy
    bpy.context.scene.render.fps=24
    smooth_skin(rig,k,palms,Vector((0,0,0)))
    rig.animation_data_create()
    p=Pose(rig)
    carry=k if k!='halberdier' else 'heavy_crossbowman'
    for clip in ('idle','walk','attack','death'):
        p.begin(clip)
        if clip=='idle':
            idle(p,carry,False)
        elif clip=='walk':
            foot_run(p,carry)
        elif clip=='attack':
            w2_attack(p,k,palms)
        else:
            fall(p,False)
            if k not in ('shield_swordsman','skirmisher'):
                # Both hands fall with their shared weapon.
                for f in (1,6,13,19,22,26,34):
                    p.turn('Arm.R',f)
        p.ease()
        cloth_take(rig,rig.animation_data.action,k)
        if clip=='death':
            ground_fall(rig,34)
    p.clear()
    bpy.context.scene.frame_set(1)

def build(directory, kind):
    reset_scene()
    mesh = UnitMesh(kind)
    for tag,(profile,color) in PIGMENTS.items():
        mesh.palette[tag] = make_pbr_material('W2 '+tag, (*color,1),
                                               pbr.SURFACES[profile][2],pbr.SURFACES[profile][3])
    body(mesh,kind)
    apparel(mesh,kind)
    if kind in ('hand_cannoneer','hand_cannoneer_guard','royal_longbowman'):
        royal_gear(mesh,kind,GRIPS)
    else:
        field_gear(mesh,kind,GRIPS)
    rig = mesh.assemble()
    model = rig.children[0]
    profiles = ['team' if tag=='team' else PIGMENTS[tag][0] for tag in mesh.face_materials]
    profiles = refine(model,profiles)
    with patch.object(pbr,'face_uv',garment_uv):
        pbr.finish_pbr(model,profiles,texture_size=1024)
    team_surface(model,profiles)
    if kind in ('skirmisher','heavy_crossbowman','hand_cannoneer_guard'):
        shader = model.data.materials['MAT_TEAM_COLOR'].node_tree.nodes['Principled BSDF']
        shader.inputs['Base Color'].default_value = (*PIGMENTS['red'][1],1)
    root = rig.data.bones['Root'].head_local
    rig['m15_chin'] = tuple(root+Vector((0,-.026,.840)))
    rig['m15_crown'] = tuple(root+Vector((0,.004,.980)))
    model.data.calc_loop_triangles()
    triangles = len(model.data.loop_triangles)
    low,high = (20000,32000) if kind in ELITES else (10000,14500)
    if not low<=triangles<=high:
        raise ValueError(f'{kind}: sculpt has {triangles} triangles; target {low}..{high}')
    animate_w2(rig,kind,{side:root+p for side,p in GRIPS[kind].items()})
    path = directory/(kind+'.glb')
    export_glb(str(path),export_animation_mode='ACTIONS',export_skins=True,
               export_force_sampling=True,export_tangents=True,export_vertex_color='ACTIVE')
    ground_export(path,kind)
    print(f'[blender-gen] {kind}: {triangles} tris, four clips, {path.stat().st_size} bytes')


if __name__=='__main__':
    destination,only=generator_args()
    for kind in selected_assets(GRIPS,only,key=str):
        build(destination,kind)
