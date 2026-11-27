"""Botanical studies for the M9 map. Distances are local to each specimen."""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random

import imbuf
import numpy as np
from mathutils import Vector

from building_craft import Joinery
from common_utils import make_pbr_material
from gen_wave4_plants import fruit, sheet
from hero_ecology import limb, oak_lobe
from pbr_craft import UV_NAME
from wilds_paint import texture_image


UP = Vector((0, 0, 1))
PAINTS = {
    'bark': {'wood': '866342', 'furrow': '533d32', 'ridge': 'b29262',
             'pinewood': 'ae6843', 'pineshade': '743e2c', 'scale': 'c58352',
             'cane': '815036', 'coir': 'ab8557', 'scar': '785638'},
    'wood': {'break': 'd0aa6b', 'twig': 'a07749'},
    'leaf': {'canopy': '838746', 'shadowleaf': '59623c', 'fern': '99a151',
             'olive': '8d913f', 'lime': 'b1b254', 'sunleaf': 'c8b75e',
             'leaf_card': 'ffffff', 'bushdeep': '456341', 'bush': '648547',
             'bushlit': '91a04c', 'bud': 'b3a454', 'petal': 'fff4d6', 'rachis': 'b2a360'},
    'needle': {'fir': '506a56', 'firlight': '7e956d'},
    'berry_skin': {'wine': '932341', 'berry': 'c72b4b', 'carmine': 'e04253',
                   'date': 'edaa37', 'honey': 'ffcb55', 'russet': 'ca7d2e',
                   'pollen': 'e6b23c'},
}
SWATCHES = {tag: (rgb, profile) for profile, colors in PAINTS.items()
            for tag, rgb in colors.items()}


def axis(angle):
    return Vector((cos(angle), sin(angle), 0))


def segments(g, points, radii, sides, shade, phase=0):
    limb(g, [(*p, r) for p, r in zip(points, radii, strict=True)], sides, shade, phase)


def fluted_trunk(g, course, rib, colors, sides=12):
    rings = []
    for x, y, z, radius in course:
        ring = []
        for k in range(sides):
            a = tau*k/sides + .35*z
            r = radius*(1 + rib*cos(5*a-.8*z) + .035*sin(3*a+2*z))
            ring.append((x+r*cos(a), y+r*sin(a), z))
        rings.append(ring)
    stripes = [colors[i % len(colors)] for i in range(sides)]
    g.rings(rings, [colors[0]] + stripes*(len(rings)-1) + ['break'])


def leaf_card(g, root, direction, cross, length, width, camber):
    """A four-corner, slightly twisted spray. UV starts at the woodward edge."""
    tip = root + direction*length
    start = len(g.verts)
    g.verts.extend((root-cross*width*.47, tip-cross*width*.54 + UP*camber,
                    tip+cross*width*.48 - UP*camber, root+cross*width*.46))
    g.faces.append((start, start+1, start+2, start+3))
    g.materials.append('leaf_card')


def folded_spray(g, spine, cross, width, vault, steps=1):
    """Two curved surfaces meet along the midrib. UV runs stem to tip."""
    first = len(g.verts)
    for j in range(steps+1):
        t = j/steps
        p = spine(t)
        dip = UP*vault*(.55+.45*sin(pi*t))
        g.verts.extend((p-cross*width*.5-dip,p,p+cross*width*.5-dip))
    for j in range(steps):
        for half in (0,1):
            k = first+j*3+half
            g.faces.append((k,k+3,k+4,k+1))
            g.materials.append('leaf_card')


def oak_root(g, route, widths, heights):
    """Ground-hugging channel with a shallow ridge and a buried underside."""
    rows=[]
    for i,(p,w,h) in enumerate(zip(route,widths,heights,strict=True)):
        tangent=route[min(i+1,len(route)-1)]-route[max(i-1,0)]
        cross=Vector((-tangent.y,tangent.x,0)).normalized()
        rows.extend(p+cross*(w*u)+UP*(h*v) for u,v in
                    ((-1,0),(-.65,.59),(-.14,1),(.57,.68),(1,0)))
    faces=[]; shades=[]
    for j in range(len(route)-1):
        for i in range(4):
            k=j*5+i
            faces.append((k,k+5,k+6,k+1))
            shades.append('ridge' if i==2 else 'wood')
    sheet(g,rows,faces,shades)


def oak():
    wood = Joinery()
    parts = {'Trunk': wood}
    rng = Random(5901)
    course = [(0,0,0,.19), (-.008,.005,.10,.159), (-.034,.018,.28,.137),
              (.020,.005,.49,.126), (-.014,.032,.68,.093), (.065,.066,.87,.074),
              (.098,.040,1.06,.051), (.077,.055,1.26,.024)]
    fluted_trunk(wood, course, .14, ['wood','ridge','wood','wood','furrow','wood'], 16)
    for k in range(8):
        a = k*tau/8 + rng.uniform(-.17,.17)
        f, s = axis(a), axis(a+pi/2)
        toe = f*rng.uniform(.33,.41)-s*.03
        path = [f*.098+UP*.075,f*.145+s*.013+UP*.037,
                f*.21+s*.028+UP*.008,f*.29-.007*s,toe]
        oak_root(wood,path,[.051,.049,.035,.020,.003],[.11,.073,.048,.024,.003])
        oak_root(wood,[path[2],path[2]+f*.057+s*.034,toe+s*.077-f*.035],
                 [.024,.016,.003],[.035,.016,.002])
    for tier, (a, reach, base, height) in enumerate([
            (3.72,.52,.40,.66), (-.32,.55,.48,.79), (2.55,.43,.57,1.02),
            (.68,.43,.65,1.12), (-1.17,.18,.83,1.31)], 1):
        leaves = parts[f'Canopy_{tier}'] = Joinery()
        f, s = axis(a), axis(a+pi/2)
        root = Vector((.020,.022,base))
        bend = root + f*.18 - s*.027 + UP*(height-base)*.36
        fork = root + f*(reach*.66) + s*.039 + UP*(height-base)*.53
        end = root + f*reach + UP*(height-base)
        other = end - f*.101 + s*(.182 if tier%2 else -.195) + UP*.055
        leader = end - f*(.115 if tier!=5 else .03) - s*.09 + UP*.135
        segments(wood, [root,bend,fork,end], [.087,.074,.048,.016], 7, 'wood', a)
        segments(wood, [bend,fork-s*.037,other], [.047,.040,.013], 5, 'ridge', a)
        segments(wood, [fork,leader], [.039,.012], 5, 'wood', a)
        # Dense inner twigs take the contact shadow. Individual sprays break the
        # outline beyond them, with different pitch around each growing point.
        for j, (p, w, h) in enumerate(((end,.205,.105),(other,.187,.101),(leader,.215,.119))):
            shade = ('olive','canopy','fern','lime','sunleaf')[min(4,tier-1+j//2)]
            oak_lobe(leaves, rng, p-UP*h*.09, w*.59, w*.57, h*.49, shade)
            for k in range(12):
                turn = k*2.39996 + a + j*.64
                radial, tang = axis(turn), axis(turn+pi/2)
                high = k%3
                origin = p + radial*(w*(.22-.14*high)) + UP*h*(.03+.35*high)
                aim = radial + UP*(-.55+.45*high+rng.uniform(-.11,.11))
                lateral = tang + UP*rng.uniform(-.65,.65)
                ln = w*rng.uniform(.90,1.15)
                folded_spray(leaves,lambda t: origin+aim*ln*t,lateral,
                             w*rng.uniform(.95,1.3), w*.21)
    return parts


def pine():
    wood = Joinery()
    parts = {'Trunk': wood}
    course = [(-.06,0,0,.098), (-.056,0,.21,.076), (-.052,-.006,.50,.066),
              (-.046,-.01,.82,.059), (-.029,0,1.14,.049), (-.034,0,1.47,.038),
              (-.004,.016,1.74,.029), (.103,.031,1.91,.021), (.275,.052,2.01,.004)]
    fluted_trunk(wood, course, .09, ['pineshade','pinewood','scale','pinewood'], 10)
    for k in range(17):
        a, z = k*2.40, .08+(k%8)*.166
        f, s = axis(a), axis(a+pi/2)
        r = .080-.027*z
        p = Vector((-.05,-.005,z))+f*r
        wood.solid([p-s*.026,p+UP*.106,p+s*.026,p-UP*.042,p+f*.013+UP*.016],
                   [(0,1,4),(1,2,4),(2,3,4),(3,0,4)], ['pinewood','scale','pinewood','pineshade'])
    rng = Random(5902)
    for i,(base,height,reach,count) in enumerate([
            (.53,.72,.535,3),(.82,.99,.55,3),(1.13,1.25,.465,3),
            (1.44,1.56,.39,3),(1.72,1.87,.31,4)]):
        group = parts[f'Canopy_{i+1}'] = Joinery()
        for j in range(count):
            a = 2.74*i + j*tau/count + rng.uniform(-.16,.16)
            if i==4:
                a = (-.16, .69, -.72, 2.75)[j]
            f,s = axis(a),axis(a+pi/2)
            stem = Vector((-.05+.015*i+(i==4)*.085,.012,base+.036*j))
            length = reach*rng.uniform(.81,1.14)
            elbow = stem + f*(length*.37) + UP*(height-base)*.74
            tip = stem + f*length + s*.029 + UP*(height-base-.045)
            segments(wood,[stem,elbow,tip], [.035-.003*i,.022,.005], 5, 'pinewood', a)
            for side in (-1,1):
                joint = elbow.lerp(tip,.49)
                bud = joint + s*(side*.26*length)+f*.06-UP*.024
                segments(group,[elbow,joint,bud],[.011,.008,.003], 3, 'twig', a)
            # A fold of needles backs every main fan, with the comb-like outer
            # growth hanging free of the shoulder as on the windward reference.
            mid = elbow.lerp(tip,.53)
            half = s*length*.18
            sheet(group, [elbow,mid-half,mid+UP*.03,mid+half,tip],
                  [(0,1,2),(1,4,2),(0,2,3),(2,4,3)], ['fir','fir','firlight','fir'])
            for k in range(14):
                along = .06+.85*(k//2)/6
                sign = -1 if k%2 else 1
                turn = a + sign*(.87-.45*along)
                start = stem.lerp(elbow,min(1,along*3)) if along<.32 else elbow.lerp(tip,(along-.32)/.68)
                start += UP*(.035*sin(pi*along))
                size = length*(.58-.25*along)
                leaf_card(group,start,axis(turn)+UP*(-.41+.09*i),axis(turn+pi/2)+UP*(sign*.31),
                          size,size*.61,.012*sign)
    return parts


def palm_frond(g, crown, angle, length, arch, fall, rng):
    f, s = axis(angle), axis(angle+pi/2)
    sideways = rng.uniform(-.09,.09)
    def spine(t):
        return crown+f*(length*t)+s*sideways*t*t+UP*(arch*sin(pi*t*.76)-fall*t*t)
    folded_spray(g,spine,s+UP*rng.uniform(-.30,.30),length*.50,length*.076,8)


def palm():
    trunk = Joinery()
    parts = {'Trunk':trunk}
    rng = Random(5903)
    def center(t):
        return Vector((-.035-.145*sin(pi*1.39*t)+.04*t,.036*sin(pi*t),1.35*t))
    loops, colors = [], ['scar']
    for j in range(15):
        t = j/14
        r = .055+.060*(1-t)**5+.007*sin(t*pi)
        for row,flare in ((0,1),(.020,.88)):
            if j==14 and row:
                break
            ring = []
            for k in range(9):
                a = (k+.46*(j%2))*tau/9
                point = center(t+row)+axis(a)*r*flare
                point.z += (.014*sin(2*a+.69*j) if j else 0)
                ring.append(point)
            loops.append(ring)
            if len(loops)>1:
                colors.extend(('wood' if row else 'coir') for _ in range(9))
    trunk.rings(loops,colors+['coir'])
    # Raised remnants of the diamond leaf bases wrap in alternating spirals.
    for j in range(14):
        t=(j+.42)/14
        r=.056+.060*(1-t)**5+.007*sin(pi*t)
        for k in range(5):
            a=(k+.49*(j%2))*tau/5
            f,s=axis(a),axis(a+pi/2)
            p=center(t)+f*r
            trunk.solid([p-UP*.044,p-s*r*.54,p+UP*.053,
                         p+s*r*.54,p+f*.014+UP*.005],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],
                        ['coir','ridge','coir','wood'])
    foot = center(0)
    for k in range(6):
        f = axis(k*tau/6+.28)
        oak_root(trunk,[foot+f*.061+UP*.047,foot+f*.103+UP*.018,foot+f*.15],
                 [.024,.021,.004],[.091,.044,.005])
    crown = center(1)
    # Ripe dates hang on the mature leaf axils, so the bunch goes with its frond.
    for i,(count,length,arch,fall) in enumerate([
            (4,.64,.23,.50),(4,.63,.26,.38),(4,.62,.32,.26),
            (4,.51,.40,.17),(3,.35,.44,.09)]):
        group = parts[f'Frond_{i+1}'] = Joinery()
        for j in range(count):
            a = tau*j/count+i*1.34+.14
            palm_frond(group,crown+UP*.010*i,a,length*rng.uniform(.95,1.07),arch,fall,rng)
        if i<4:
            f,s = axis(i*pi/2-1.4),axis(i*pi/2-1.4+pi/2)
            p = crown+f*.195-UP*(.23+.025*(i%2))
            segments(group,[crown,crown+f*.135-UP*.067,p,p+f*.035-UP*.26],
                     [.013,.010,.007,.003],4,'rachis')
            for k in range(14):
                angle=k*2.40
                spread=.052*(1-k/20)
                pos=p+f*(.035*k/14 + spread*cos(angle))+s*spread*sin(angle)-UP*(k*.019)
                fruit(group,pos,.024,.034,4 if k<5 else 3,angle,('date','honey','russet','date')[k%4])
    return parts


def bush_leaf(g, p, angle, length, pitch, tilt, shade):
    f = axis(angle)+UP*pitch
    s = axis(angle+pi/2)+UP*tilt
    # Mirrored shoulders step back half way along the serrated rim.
    edge = [(0,0),(.25,-.20),(.53,-.24),(.47,-.16),(.75,-.16),
            (1,0),(.76,.16),(.49,.17),(.55,.24),(.26,.20)]
    coords = [p+length*(f*t+s*w+UP*(.12*sin(pi*t)-.20*t*t)) for t,w in edge]
    coords.append(p+length*(f*.44+UP*.145))
    sheet(g,coords,[(10,j,(j+1)%10) for j in range(10)],[shade]*10)


def berries():
    base = Joinery()
    parts = {'Bush_Base':base}
    rng = Random(5904)
    # Fruits occupy the outer rim. Higher central shoots carry young growth.
    for i in range(10):
        a = -1.25+i*2.40
        f,s = axis(a),axis(a+pi/2)
        reach = (.32,.26,.32,.285,.20,.30,.22,.25,.11,.095)[i]
        height = (.43,.60,.45,.56,.47,.37,.55,.46,.63,.69)[i]
        root = f*.018+s*.009
        knee = root + f*(reach*.44) + s*.027 + UP*(height*.39)
        end = root + f*reach + UP*height
        segments(base,[root,knee,end],[.022,.017,.006],5,'cane',a)
        for j in range(3):
            side = 1 if (i+j)%2 else -1
            bud = knee.lerp(end,.13+j*.385)
            tip = bud+f*.041+s*(side*.066)+UP*.046
            segments(base,[bud,tip],[.010,.004],3,'twig',a)
            for n in range(3):
                angle = a+side*.85+(n-1)*1.36
                tint = 'bud' if i>=8 and j==2 else ('bushdeep','bush','bushlit','bush')[(i+j+n)%4]
                if n==1:
                    bush_leaf(base,tip,angle,rng.uniform(.12,.165),rng.uniform(-.38,.49),
                              rng.uniform(-.44,.44),tint)
                origin=bud.lerp(tip,.6)
                direction=axis(angle)+UP*(.30-.29*n)
                ln=rng.uniform(.162,.225)
                folded_spray(base,lambda t: origin+direction*ln*t,
                             axis(angle+pi/2)+UP*rng.uniform(-.59,.59),ln*.95,.029)
        if i>=4:
            continue
        bunch = parts[f'Berry_Cluster_{i+1}'] = Joinery()
        p = end+f*.074-UP*.011
        segments(bunch,[end,p,p+f*.034-UP*.18],[.008,.006,.003],3,'twig')
        for j in range(10):
            spread = .047*(1-j*.072)
            az = j*2.40+a
            pos = p+f*(.020+spread*cos(az))+s*(spread*sin(az))-UP*(.018+j*.016)
            fruit(bunch,pos,.032 if j<7 else .028,.036,5 if j<7 else 4,az,
                  ('berry','carmine','wine','berry')[j%4])
        center = end + s*.072 + UP*.035
        segments(base,[end,center],[.006,.003],3,'twig')
        for k in range(5):
            v, cross = axis(k*tau/5),axis(k*tau/5+pi/2)
            sheet(base,[center,center+v*.027-cross*.014+UP*.011,center+v*.043+UP*.012,
                        center+v*.025+cross*.014+UP*.009],[(0,1,2,3)],['petal'])
        fruit(base,center+UP*.006,.010,.008,5,0,'pollen')
    return parts


def plant(asset_id):
    return {'oak_tree':oak,'pine_tree':pine,'palm_tree':palm,'berry_bush':berries}[asset_id](), SWATCHES


# Bounding boxes in the approved concept plates, running stem-to-tip in X.
# A reversed X range selects a left-facing spray.
SPRAYS = {
    'oak_tree': ((283,438,410,532),(201,210,365,307),
                 (279,315,430,438),(152,437,17,532)),
    'pine_tree': ((235,407,403,496),(161,445,11,551),
                  (191,250,67,323),(209,159,362,208)),
    'berry_bush': ((159,264,210,322),(115,322,36,393),
                   (364,330,422,375),(98,422,20,473)),
}


def palm_panel(rgb, u, v, variant):
    """Unfurl the paired leaflets so each can follow the arched 3D rachis."""
    side=2*v-1
    rgba=np.zeros((*u.shape,4))
    rgba[:,:,:3]=[99,120,67]
    stem=np.abs(side)<.032*(1-.82*u)
    rgba[stem]=[174,151,76,255]
    for k in range(28):
        root=.045+.805*k/27
        for sign in (-1,1):
            reach=(.19+.76*sin(pi*(.06+.92*k/28))**.77)*(1-.31*root)
            t=side*sign/reach
            along=np.clip(t,0,1)
            center=root+.14*(.57*along+.43*along**2)+(.009 if sign>0 else 0)
            width=.018*(.20+.86*np.sin(pi*along)**.64)*(1-.25*root)
            distance=(u-center)/width
            inside=(t>=0)&(t<1)&(abs(distance)<1)
            # Brush colour comes from the sun-facing top-right frond on the sheet.
            x=np.rint(225+125*root+sign*6*along).astype(int)
            y=np.rint(248-80*sin(root*pi*.53)+11*along).astype(int)
            sample=rgb[y,x].astype(float)
            paper=sample[:,:,2]>sample[:,:,0]*.66
            sample[paper]=[156,158,85]
            base=.46*sample+.54*np.array(([142,146,81],[125,143,79],
                                         [156,160,91],[169,164,86])[variant])
            light=(.91+.13*np.sin(pi*along)+.09*(distance<0)+.03*cos(k*2.4))
            rgba[inside,:3]=(base*light[:,:,None])[inside]
            rgba[inside,3]=255
    return np.uint8(np.clip(rgba,0,255))


def spray_atlas(asset_id):
    src = Path(__file__).resolve().parents[1] / 'concepts' / f'{asset_id}_concept.png'
    painting = imbuf.load(str(src))
    with painting.with_buffer() as buf:
        rgb = np.asarray(buf)[::-1,:,:3].copy()
    painting.free()
    size = 256 if asset_id=='palm_tree' else 160
    canvas = np.zeros((2*size,2*size,4),dtype=np.uint8)
    v,u = np.mgrid[:size,:size]/(size-1)
    if asset_id=='palm_tree':
        for i in range(4):
            x,y=size*(i%2),size*(i//2)
            canvas[y:y+size,x:x+size]=palm_panel(rgb,u,v,i)
        return texture_image('Date palm pinnate leaf',canvas)
    for i,(x0,y0,x1,y1) in enumerate(SPRAYS[asset_id]):
        x = np.rint((x0+u*(x1-x0))*rgb.shape[1]/1664).astype(int)
        y = np.rint((y1+v*(y0-y1))*rgb.shape[0]/936).astype(int)
        pixels = rgb[y,x].astype(float)
        r,g,b = pixels.transpose(2,0,1)
        matte = np.clip(np.maximum((183-r)/22, (r*.64-b)/21),0,1)
        curve = .51+.045*np.sin(tau*u+i)
        radius = .20+.35*np.sin(pi*u)**.64
        fray = .020*np.sin(44*u+5*v)+.020*np.sin(71*u-18*v)
        rim = np.minimum.reduce((u,1-u,v,1-v,radius-abs(v-curve)+fray))
        matte *= np.clip(rim/.050,0,1)
        # Cool the pine needles while retaining the reference's pale sunlit tips.
        gain = [.86,1.06,1.02] if asset_id=='pine_tree' else [1.01,1.07,.95]
        painted = np.clip(pixels*np.array(gain)+[8,9,5],0,255)
        patch = np.dstack([painted,matte*255]).astype(np.uint8)
        xoff,yoff = size*(i%2), size*(i//2)
        canvas[yoff:yoff+size,xoff:xoff+size] = patch
    return texture_image(asset_id+' painted foliage',canvas)


def finish_plant_details(asset_id, obj):
    """Bind masked outer sprays after the mesh's opaque PBR relief is baked."""
    if asset_id not in SPRAYS and asset_id!='palm_tree':
        return
    mesh = obj.data
    brush = make_pbr_material('Painted '+asset_id+' foliage',(1,1,1,1),roughness=.84)
    tex = brush.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = spray_atlas(asset_id)
    tex.extension = 'EXTEND'
    tree = brush.node_tree
    uv = tree.nodes.new('ShaderNodeUVMap')
    uv.uv_map = UV_NAME
    tree.links.new(uv.outputs['UV'],tex.inputs['Vector'])
    shader = tree.nodes['Principled BSDF']
    tree.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
    clip = tree.nodes.new('ShaderNodeMath')
    clip.operation = 'GREATER_THAN'
    clip.inputs[1].default_value = .50
    tree.links.new(tex.outputs['Alpha'],clip.inputs[0])
    tree.links.new(clip.outputs[0],shader.inputs['Alpha'])
    slot = len(mesh.materials)
    mesh.materials.append(brush)
    marks = mesh.attributes['botany_card']
    coords = mesh.uv_layers[UV_NAME].data
    number = 0
    for face,mark in zip(mesh.polygons,marks.data,strict=True):
        if mark.value:
            face.material_index = slot
            halves=1 if asset_id=='pine_tree' else 2
            steps=8 if asset_id=='palm_tree' else 1
            patch,cell=divmod(number,halves*steps)
            row,half=divmod(cell,halves)
            tx,ty = patch%2,patch//2%2
            number += 1
            for loop,(u,v) in zip(face.loop_indices,((0,0),(1,0),(1,1),(0,1)),strict=True):
                u,v=(row+u)/steps,(half+v)/halves
                coords[loop].uv = ((tx+.015+.97*u)/2,(ty+.015+.97*v)/2)
    mesh.attributes.remove(marks)
