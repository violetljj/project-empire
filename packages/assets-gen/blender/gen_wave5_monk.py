"""A travelling illuminator with a pleated habit, an open missal and a sun reliquary."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common_utils import export_glb, make_pbr_material, reset_scene
from generator_cli import generator_args, selected_assets
from gen_elite_infantry import perform
from hero_figures import BASE_PROFILE, COLORS, OPEN, braid, drape, face, limbs, pigments
from pbr_craft import finish_pbr
from unit_mesh import UnitMesh


def vestments(b):
    # Pleats fan out below the cincture. The parted front clears the walking boots.
    rings = []
    for z, rx, ry, depth in [
        (.079,.152,.122,.017), (.095,.153,.121,.017), (.223,.134,.106,.012),
        (.344,.103,.080,.004), (.389,.111,.088,.004),
        (.453,.138,.101,.008), (.479,.142,.089,.005), (.504,.083,.060,.002)
    ]:
        ring = []
        for i in range(24):
            a = i*tau/24
            fold = depth*(cos(6*a+.52*z)+.18*cos(3*a-.7))
            rise = max(0, (.30-z)/.221)*(.039*max(0,-sin(a))**5+.010*sin(3*a))
            ring.append(((rx+fold)*cos(a),.004+(ry+fold)*sin(a),z+rise))
        rings.append(ring)
    b.sections(rings[:2], 'ochre', OPEN)
    b.sections(rings[1:], 'oat', (False, True))
    b.loft([(0,.002,.339,.109,.086),(0,.002,.35,.110,.087)], 'welt', 14, OPEN)

    # Two embroidered stole ends are separate ribbons over the skirt pleats.
    for s in (-1,1):
        panels = []
        for z,x,y,w in ((.495,.061,-.075,.012),(.453,.073,-.099,.016),
                        (.348,.061,-.083,.016),(.245,.064,-.103,.019),(.164,.064,-.122,.020)):
            panels.append([(s*x+t*w,y+.004*t*t,z-.004*(1-t*t)) for t in (-1,0,1)])
        drape(b, panels, 'team')
        braid(b, [row[0] for row in panels], .003, 'gilt')
        for j in range(3):
            x,y,z = panels[-1][j]
            b.rod((x,y,z),(x+.002*s,y-.002,z-.022+.004*j),.003,.0015,'gilt',4)

    cape = []
    for radius, ry, z in ((.064,.061,.535),(.123,.086,.498),(.164,.110,.455),(.168,.114,.439)):
        row = []
        for i in range(17):
            a = -1.13+(pi+2.26)*i/16
            fold = (1-z/.54)*.036*cos(7*a)
            row.append(((radius+fold)*cos(a),.007+(ry+fold)*sin(a),
                        z-max(0,sin(a))*(.54-z)*.67))
        cape.append(row)
    drape(b, cape[:-1], 'madder')
    drape(b, cape[-2:], 'ochre')
    b.jewel((0,-.106,.467),(.012,.007,.015),'gilt')


def cowl(head):
    # The raised lip is open at the face; the seam sweeps back into a bent liripipe.
    outline = [(-.044,.539),(-.085,.565),(-.095,.604),(-.090,.645),
               (-.067,.681),(-.032,.702),(0,.709),(.032,.702),(.067,.681),
               (.090,.645),(.095,.604),(.085,.565),(.044,.539),(0,.533)]
    inner = [(x*.94,-.092-.043*(z-.54)/.17,.620+(z-.62)*.94) for x,z in outline]
    lip = [(x*1.06,y+.004,.621+(z-.62)*1.08) for x,y,z in inner]
    head.sections([inner,lip],'ochre',OPEN)
    head.sections([lip,[(x*1.12,-.024,.620+(z-.62)*1.13) for x,z in outline],
                   [(x*.99,.056,.629+(z-.62)*.93) for x,z in outline],
                   [(x*.42,.118,.638+(z-.62)*.48) for x,z in outline],
                   [(x*.10,.132,.589+(z-.62)*.15) for x,z in outline]],'madder',(False,True))
    for s in (-1,1):
        head.loft([(s*.020,-.072,.503,.013,.017),(s*.028,-.077,.519,.028,.028),
                   (s*.045,-.069,.539,.031,.034),(s*.063,-.050,.571,.020,.032)],
                  'salt',7)


def missal(b):
    # Split page blocks and two slightly cambered parchment leaves catch the top light.
    def page(s,u,v):
        return Vector((.164+s*.078*u,-.163+.120*v+.006*u,
                       .435+.055*v+.017*u+.009*sin(pi*u)))
    for s in (-1,1):
        corners = [page(s,0,0),page(s,1,0),page(s,1,1),page(s,0,1)]
        b.plate([p-Vector((0,0,.009)) for p in corners],(0,0,-.005),'madder')
        b.plate(corners,(0,0,-.008),'gilt')
        rows = [[page(s,u,v)+Vector((0,0,.001)) for u in (0,.48,1)] for v in (0,1)]
        drape(b,rows,'quill')
        for j in range(4):
            v=.23+.16*j
            start=.17 if s>0 or j<2 else .40
            end=.84 if j!=1 else .68
            line = [[page(s,u,t)+Vector((0,0,.0025)) for u in (start,.49,end)]
                    for t in (v,v+.023)]
            drape(b,line,'madder' if j==3 else 'welt')
        if s<0:
            b.jewel(page(s,.23,.67)+Vector((0,0,.003)),(.008,.007,.004),'gilt')
    b.plate([(.174,-.165,.438),(.185,-.165,.440),(.185,-.183,.415),(.174,-.181,.418)],
            (0,.001,0),'madder')


def reliquary(b):
    grip = Vector((-.169,-.105,.419))
    axis = Vector((-.065,-.075,1)).normalized()
    socket = grip+axis*.281
    b.rod(grip-axis*.306,socket,.010,.012,'bark',8)
    b.rod(grip-axis*.306,grip-axis*.278,.012,.011,'gilt',7)
    b.rod(socket-axis*.045,socket,.017,.013,'gilt',8)
    center = socket+axis*.062
    def point(a, r):
        return center+Vector((r*cos(a),r*.20*cos(a),r*sin(a)))
    hoop = [point(tau*i/16,.060) for i in range(17)]
    braid(b,hoop,.005,'gilt')
    # Four pierced petals surround one amber cut stone. Open sky separates the tips.
    for i in range(4):
        a = pi/2*i
        petal = [point(a,.015),point(a-.32,.035),point(a,.056),
                 point(a+.32,.035),point(a,.015)]
        middle = [p.lerp(center,.10)+Vector((0,-.002,0)) for p in petal]
        drape(b,[petal,middle],'gilt')
        b.jewel(point(a,.062),(.006,.006,.008),'glory')
    b.jewel(center,(.021,.012,.025),'glory')


def build():
    reset_scene()
    mesh = UnitMesh('monk')
    pigments(mesh)
    light = make_pbr_material('MAT_VOTIVE_GOLD',(.96,.49,.08,1),roughness=.34,
                              emission_color=(1,.49,.09,1),emission_strength=1.8)
    mesh.palette['glory'] = light
    mesh.bone('Root',(0,0,0))
    mesh.bone('Chest',(0,0,.295),'Root')
    mesh.bone('Head',(0,0,.530),'Chest')
    vestments(mesh.brush('Chest'))
    head = mesh.brush('Head')
    face(head,True)
    cowl(head)
    for index in mesh.groups['Head']:
        v=mesh.vertices[index]
        y, z = v.y, v.z-.535
        v.y = y*.985+z*.174-.013
        v.z = .541-y*.174+z*.985
    limbs(mesh,'monk',0)
    missal(mesh.brush('Fore.L'))
    reliquary(mesh.brush('Fore.R'))
    rig = mesh.assemble()
    surfaces = BASE_PROFILE | {k:v[1] for k,v in COLORS.items()} | {'gilt':'gold','glory':'glory'}
    finish_pbr(rig.children[0],[surfaces[m] for m in mesh.face_materials],
               emissive_materials={'glory':light})
    perform(rig,'monk')
    return rig


if __name__=='__main__':
    output, only = generator_args()
    for name in selected_assets(('monk',), only, key=str):
        build()
        export_glb(str(output/(name+'.glb')),rigid_parts=True,export_animation_mode='ACTIONS',
                   export_skins=True,export_force_sampling=False,export_tangents=True,export_vertex_color='ACTIVE')
