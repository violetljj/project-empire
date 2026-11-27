"""The village goodwife's wool kirtle, flax apron and tied linen coif.

Sculpt coordinates are standing heights on the M9 worker's bind skeleton.
"""
from math import cos, pi, sin, tau

from gen_m9_organic_core import OPEN, belt_pouch, garment_bands
from hero_figures import drape


FABRICS = {
    'russet': ('945739', 'cloth'), 'selvedge': ('694335', 'cloth'),
    'flax': ('d6c19a', 'cloth'), 'bleached': ('efe0bc', 'cloth'),
    'linen_shadow': ('bdac8c', 'cloth'), 'chestnut_hair': ('67402c', 'hair'),
}


def ease(value):
    t = min(1., max(0., value))
    return t*t*(3-2*t)


# z, half-width, half-depth, fold depth. Fullness fans out below the hip;
# the small asymmetry in the hem stops the drape looking like a turned bell.
SKIRT = (
    (.086,.210,.161,.012), (.097,.211,.161,.012), (.108,.207,.160,.012),
    (.129,.203,.158,.011), (.235,.190,.148,.010), (.355,.169,.130,.008),
    (.475,.139,.106,.005), (.535,.118,.086,.004), (.581,.096,.074,.002),
)


def skirt_point(z, a, offset=0):
    for low, high in zip(SKIRT, SKIRT[1:]):
        if z <= high[0]:
            break
    t = min(1., max(0., (z-low[0])/(high[0]-low[0])))
    w,d,flute = (l+(h-l)*t for l,h in zip(low[1:],high[1:]))
    fall = (.581-z)/.495
    pleat = flute*(cos(8*a+.45*fall)+.26*sin(5*a-.42))
    scallop = fall*fall*(.005*sin(3*a+.2)+.004*cos(5*a-.3))
    return ((w+pleat+offset)*sin(a), .008*fall-(d+pleat+offset)*cos(a), z+scallop)


def lower_dress(mesh):
    cloth = mesh.brush('Chest')
    start = len(mesh.vertices)
    count = 32
    rings = [[skirt_point(z, i*tau/count) for i in range(count)] for z,*_ in SKIRT]
    garment_bands(cloth,rings,['selvedge','ochre','russet','russet','russet','russet','russet','russet'])
    # Turn the hem inwards: a lifted foot reveals a dark cloth lining, not a solid disk.
    garment_bands(cloth, [[(x*.94,y*.94,z+.011) for x,y,z in rings[0]], rings[0]], ['selvedge'])

    # A separate gathered panel with narrow woven blue courses and a flax selvage.
    columns = 12
    rows = []
    for z, width in ((.181,.76),(.192,.77),(.201,.78),(.212,.78),(.222,.79),
                     (.247,.80),(.355,.85),(.475,.90),(.535,.94),(.582,.99)):
        row = []
        for i in range(columns+1):
            u = 2*i/columns-1
            a = u*width+.050*(.581-z)
            zz = z + (.581-z)*(.027*u*u+.015*u)
            row.append(skirt_point(zz,a,.008+.004*cos(u*3*pi)**2))
        rows.append(row)
    for i,tag in enumerate(('flax','team','flax','team','flax','flax','flax','flax','flax')):
        drape(cloth,rows[i:i+2],tag)
    # The belt, apron and kirtle meet at a single moving waist. The apron uses
    # exactly the same weight field as the fabric beneath it, including the trim.
    weights = {}
    for i in range(start,len(mesh.vertices)):
        x,_,z = mesh.vertices[i]
        chest = ease((z-.375)/.194)
        shin = .83*ease((.345-z)/.228)
        left = ease(.5+x/.215)
        influences = {'Chest':chest}
        for side,share in (('L',left),('R',1-left)):
            influences['Thigh.'+side] = (1-chest)*(1-shin)*share
            influences['Shin.'+side] = (1-chest)*shin*share
        weights[i] = {name:w for name,w in influences.items() if w>0}
    return weights


def bind_cloth(obj, weights):
    # The shortened stockings end below the knee; only the skirt uses these bones.
    for side in ('L','R'):
        obj.vertex_groups.new(name='Thigh.'+side)
    for index, influences in weights.items():
        obj.vertex_groups['Chest'].remove([index])
        for name,weight in influences.items():
            obj.vertex_groups[name].add([index],weight,'REPLACE')


def bodice(mesh):
    chest = mesh.brush('Chest')
    rings = []
    for z,w,d,cy,neckline in (
        (.552,.093,.068,0,0),(.574,.095,.074,0,0),(.602,.093,.073,0,0),
        (.664,.111,.084,-.002,0),(.714,.130,.094,-.007,0),(.758,.139,.086,-.003,0),
        (.785,.125,.069,0,.028),(.797,.102,.063,0,.049),(.810,.050,.046,0,.010),
    ):
        row = []
        for i in range(20):
            a = tau*i/20
            fore = max(0,cos(a))
            row.append((w*sin(a),cy-d*cos(a),z-neckline*fore**2))
        rings.append(row)
    garment_bands(chest,rings,['team']*6+['ochre','bleached'],True)
    # Working kirtle with a narrow laced opening, not a stiff armoured corset.
    lacing = [(.605,-.075),(.638,-.082),(.668,-.089),(.702,-.100),(.734,-.100)]
    drape(chest,[[(-.012,y-.002,z),(.012,y-.002,z)] for z,y in lacing], 'selvedge')
    for (z0,y0),(z1,y1) in zip(lacing,lacing[1:]):
        chest.rod((-.013,y0-.005,z0),(.013,y1-.005,z1),.0028,.0028,'oat',4,OPEN)
    belt = []
    for z,w,d in ((.566,.108,.086),(.571,.108,.087),(.589,.102,.084),(.594,.101,.082)):
        belt.append([(w*sin(a),-d*cos(a),z-.008*sin(a))
                     for a in (tau*i/20 for i in range(20))])
    garment_bands(chest,belt,['ochre','welt','hide'])
    chest.plate([(-.025,-.087,.572),(.004,-.088,.570),(.006,-.088,.590),
                 (-.024,-.087,.591)],(0,.004,0),'gilt')
    chest.plate([(-.019,-.090,.575),(-.002,-.091,.574),(-.001,-.091,.586),
                 (-.019,-.090,.587)],(0,.002,0),'welt')
    belt_pouch(chest,1,.107,.028,.493)

    # Narrow the cloth cap of the shoulder, not the underlying pivot or the grip.
    for sign,side in ((1,'L'),(-1,'R')):
        for i in mesh.groups['Arm.'+side]:
            v = mesh.vertices[i]
            v.x -= sign*.017*ease((v.z-.640)/.145)


def coif(mesh):
    head = mesh.brush('Head')
    # The face opening climbs above the brows and drops over the temples. The
    # crown is linen over the hair, rather than a dome balanced atop the skull.
    def course(a, width, depth, z, drop, pleat):
        front = max(0,cos(a))
        f = 1+pleat*cos(8*a+.38)
        return (width*f*sin(a),.002-depth*f*cos(a),
                z+drop*(front**1.7-.88*abs(sin(a))**1.6)+.002*sin(2*a))
    n = 20
    angles = [i*tau/n for i in range(n)]
    crown = [[course(a,*shape) for a in angles] for shape in (
        (.072,.070,.916,.034,.02),(.077,.075,.922,.032,.03),
        (.083,.077,.933,.032,.028),(.082,.076,.951,.024,.023),
        (.078,.072,.968,.020,.019),(.066,.062,.985,.010,.018),
        (.045,.045,.998,.004,.017),(.016,.017,1.003,.001,.01))]
    garment_bands(head,crown,['linen_shadow','bleached','bleached','team','bleached','bleached','bleached'],True)

    # Parted chestnut waves peek out below the coif and tuck behind the ears.
    for s in (-1,1):
        drape(head,[
            [(s*.005,-.069,.958),(s*.039,-.063,.955),(s*.063,-.048,.944),(s*.074,-.028,.926)],
            [(s*.021,-.069,.949),(s*.045,-.064,.944),(s*.065,-.047,.933),(s*.074,-.027,.910)],
            [(s*.035,-.067,.947),(s*.053,-.058,.937),(s*.068,-.039,.923),(s*.069,-.021,.904)],
        ],'chestnut_hair')
    # The wimple is pinned under the coif at either ear. Its upper folded edge
    # traces the underside of the chin, leaving both cheeks and the lips bare.
    sweep = []
    for w,d,z,sag in ((.073,.048,.889,.060),(.077,.054,.896,.064),
                      (.078,.059,.904,.066),(.076,.058,.908,.066)):
        sweep.append([(w*sin(a),.008-d*cos(a),z-sag*max(0,cos(a))**.80)
                      for a in (-1.86+j*3.72/16 for j in range(17))])
    for j,tag in enumerate(('linen_shadow','bleached','flax')):
        drape(head,sweep[j:j+2],tag)
    # A second fold falls loosely over the collar and stays with the shoulders.
    chest = mesh.brush('Chest')
    rings = []
    for z,w,d,front_drop in ((.790,.092,.063,.043),(.799,.099,.064,.033),
                             (.808,.080,.059,.025),(.822,.059,.048,.010),
                             (.843,.053,.047,.005)):
        rings.append([(w*sin(a),.002-d*cos(a)-front_drop*.59*max(0,cos(a)),
                       z-front_drop*max(0,cos(a))**2+.005*sin(a))
                      for a in angles[::2]])
    garment_bands(chest,rings,['linen_shadow','bleached','flax','bleached'])

    # A compact coiled plait nestled against the nape. Alternating strands
    # give it a braided edge rather than a smooth hair ball.
    head.loft([(0,.073,.870,.025,.022),(0,.083,.882,.043,.031),
               (0,.087,.903,.047,.032),(0,.078,.928,.040,.025),
               (0,.070,.935,.021,.016)],'chestnut_hair',10)
    for strand,tag in enumerate(('chestnut_hair','beard_brown')):
        rings = []
        for j in range(19):
            a = j*tau/18
            twist = 6*a+strand*pi
            r = .030+.004*cos(twist)
            x,y,z = r*cos(a),.105+.005*sin(twist),.902+.80*r*sin(a)
            rings.append([(x+.006*cos(b)*cos(a),y+.006*sin(b),
                           z+.006*cos(b)*sin(a)) for b in (tau*k/3 for k in range(3))])
        head.sections(rings,tag,OPEN)
    # Two tapered tails, tied off to one side rather than covering the braid.
    for s in (-1,1):
        drape(head,[[(.040,.068,.943),(.064,.061,.944)],
                    [(.040+s*.012,.094,.918),(.062+s*.012,.090,.921)],
                    [(.038+s*.025,.099,.881),(.058+s*.025,.094,.889)],
                    [(.039+s*.029,.091,.857+.009*s),(.051+s*.029,.093,.860+.009*s)]],'team')
    head.jewel((.052,.070,.936),(.017,.014,.013),'team')


def dress(mesh):
    weights = lower_dress(mesh)
    bodice(mesh)
    coif(mesh)
    return weights
