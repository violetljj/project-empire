"""Tileable mineral and oak surface paint for the large, close-up faces of scenery."""

from pathlib import Path
import tempfile

import bpy
import numpy as np

from gen_terrain import noise, write_png


def grain_map(wood):
    size=256
    y,x=np.indices((size,size))/size
    rng=np.random.default_rng(548 if wood else 733)
    broad=noise(rng,5,7,x,y)
    if wood:
        # Long ring lines are broken by lenticular knots and small sawn checks.
        bend = .040*noise(rng,3,5,x,y)+.015*noise(rng,9,7,x,y)
        for dx,dy in ((.25,.34),(.73,.82)):
            tx=(x-dx+.5)%1-.5
            ty=(y-dy+.5)%1-.5
            bend += .065 * np.exp(-(tx/.105)**2-(ty/.061)**2)
        phase = y*27 + 27*bend
        line = np.maximum(0,np.cos(phase*2*np.pi))**7
        grains = noise(rng,13,81,x,y)
        val = .91+.06*broad+.027*grains-.14*line*np.clip(.7+grains,0,1)
        rgb=np.stack([val*1.03,val,val*.96],axis=-1)
    else:
        # Fracture planes, spar flecks and distinct lichen mottling read even on
        # a single broad facet; the underlying pigment still determines moss vs rock.
        grain = noise(rng,49,49,x,y)
        silicate=noise(rng,93,93,x,y)
        fissure=np.exp(-np.abs(2*np.sin(2*np.pi*(y-x+.060*broad))+.30*noise(rng,11,10,x,y))*25)
        val=.88+.11*broad+.09*grain+.055*silicate-.115*fissure
        val+=np.clip((silicate-.38)*4,0,1)*.10
        rgb=np.stack([val*1.02,val,val*(1-.04*broad)],axis=-1)
    return np.clip(rgb*255,0,255).astype(np.uint8)


def surface_paint(obj, pigments, wood):
    name='Sawn oak and weather checks' if wood else 'Gneiss grain and lichens'
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
        path=Path(folder)/(name+'.png')
        write_png(path,grain_map(wood))
        image=bpy.data.images.load(str(path))
        image.pack()
    mesh=obj.data
    old_mat=mesh.materials[0]
    material=old_mat.copy()
    material.name='MAT_WEATHERED_OAK' if wood else 'MAT_LICHEN_GNEISS'
    nodes=material.node_tree.nodes
    links=material.node_tree.links
    shader=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    color=shader.inputs['Base Color'].links[0].from_socket
    tex=nodes.new('ShaderNodeTexImage')
    tex.image=image
    multiply=nodes.new('ShaderNodeMixRGB')
    multiply.blend_type='MULTIPLY'
    multiply.inputs[0].default_value=1
    links.new(color,multiply.inputs[1])
    links.new(tex.outputs['Color'],multiply.inputs[2])
    links.new(multiply.outputs['Color'],shader.inputs['Base Color'])
    slot=len(mesh.materials)
    mesh.materials.append(material)
    uv=mesh.uv_layers.new(name='Growth rings' if wood else 'Mineral grain')
    for face, pigment in zip(mesh.polygons,pigments):
        if (wood and pigment not in ('heartwood','weathered','oakshade','bark')) or (
                not wood and pigment not in ('gneiss','shale','silver','moss','lichen')):
            continue
        face.material_index=slot
        normal=face.normal
        for j in face.loop_indices:
            x,y,z=mesh.vertices[mesh.loops[j].vertex_index].co
            if wood:
                if abs(normal.z)>.72:
                    u,v=x*.82,y*1.3
                elif abs(normal.x)>.72:
                    u,v=y*.83,z*2.6
                else:
                    u,v=x*.82,z*2.6
            else:
                # A fixed oblique projection keeps stripes continuous across broken strata.
                u,v=(x-y*.30+z*.53)*1.57,(y*.76+z*.92+x*.31)*1.57
            uv.uv[j].vector=(u,v)
