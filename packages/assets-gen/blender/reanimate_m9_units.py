"""Refresh M9 movement without round-tripping any production mesh through Blender.

blender -b --python-exit-code 1 --python reanimate_m9_units.py -- --only villager,knight
Pass --outdir to update a directory of existing GLBs; by default update the game's units.
"""
from bisect import bisect_right
from copy import deepcopy
import json
from math import acos
from pathlib import Path
import struct
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
from unittest.mock import patch

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy
from mathutils import Matrix, Quaternion, Vector
from common_utils import export_glb
from generator_cli import generator_args, selected_assets
import m11w3_generic as roster
import gen_m9_organic_core as organic
import gen_m9_core_military as military
import gen_m9_civ_heroes as heroes
import gen_m9b_siege_and_units as field
import gen_m10_armoured_riders as armoured
import gen_m10_mangudai as mangudai
import gen_m10_repeater as repeater
from unit_motion import Pose, animate_unit
from unit_bow_guard import fit_bow_guard, grips
from unit_motion_grounding import plant_root_tracks


UNIT_DIR = Path(__file__).resolve().parents[2] / 'client/public/assets/models/units'
GENERAL_ATTACK = {'villager', 'militia', 'spearman', 'eagle_scout', 'knight', 'templar_paladin',
                  'cataphract', 'imperial_camel', 'camel_rider', 'monk', 'shield_swordsman',
                  'halberdier', 'hussar_raider'}
# The keys are source frames of maximum anticipation, contact, and initial recoil.
# All hands, weapons, strings and projectile visibility travel on the same clock.
CONTACT_FRAMES = {
    'archer':(18,20,22), 'cavalry_archer':(18,20,22), 'nomad_horse_archer':(18,20,22),
    'steppe_mangudai':(18,20,22), 'skirmisher':(13,17,24), 'scout_cavalry':(13,19,22),
    'frost_berserker':(12,18,23), 'jaguar_warrior':(12,18,23),
    'repeater_crossbowman':(15,18,22), 'hand_cannoneer_guard':(15,18,22),
    'heavy_crossbowman':(13,18,21), 'hand_cannoneer':(13,18,21),
    'king':(9,15,19), 'petard':(9,15,19), 'royal_longbowman':(10,14,18),
}
TRS = {'translation':(0,0,0), 'rotation':(0,0,0,1), 'scale':(1,1,1)}
REFIT_STRINGS = {'cavalry_archer','nomad_horse_archer'}


class Glb:
    def __init__(self, data):
        magic, version, length, size, tag = struct.unpack_from('<4sIII4s',data)
        if (magic,version,length,tag) != (b'glTF',2,len(data),b'JSON'):
            raise ValueError('Expected a complete glTF 2 binary')
        self.doc = json.loads(data[20:20+size])
        binary_size,tag = struct.unpack_from('<I4s',data,20+size)
        self.bin = memoryview(data)[28+size:]
        if tag != b'BIN\0' or len(self.bin) != binary_size:
            raise ValueError('Invalid GLB binary chunk')

    def view_bytes(self, index):
        view = self.doc['bufferViews'][index]
        offset = view.get('byteOffset',0)
        return self.bin[offset:offset+view['byteLength']]

    def floats(self, index):
        acc = self.doc['accessors'][index]
        components = {'SCALAR':1,'VEC3':3,'VEC4':4}[acc['type']]
        view = self.doc['bufferViews'][acc['bufferView']]
        if acc['componentType'] != 5126 or 'byteStride' in view or 'sparse' in acc:
            raise ValueError('Animation samples must be packed floats')
        start = acc.get('byteOffset',0)
        buf = self.view_bytes(acc['bufferView'])[start:start+acc['count']*4*components]
        return list(struct.iter_unpack('<'+'f'*components,buf))


class Slots:
    """Keep fixed indices in the static model, reusing the holes for new animation data."""
    def __init__(self, table, fixed):
        self.items = [table[i] if i in fixed else None for i in range(max(fixed,default=-1)+1)]
        self.free = [i for i in reversed(range(len(self.items))) if self.items[i] is None]

    def put(self, value):
        if self.free:
            i = self.free.pop()
            self.items[i] = value
            return i
        self.items.append(value)
        return len(self.items)-1

    def finish(self):
        # A high inverse-bind accessor can sit beyond a short replacement clip.
        # A valid, unreferenced copy fills any remaining array slots at no binary cost.
        fallback = next(x for x in self.items if x is not None)
        return [v if v is not None else fallback for v in self.items]


class AnimationBuffer:
    def __init__(self, model):
        doc = model.doc
        fixed_accessors = {s['inverseBindMatrices'] for s in doc['skins'] if 'inverseBindMatrices' in s}
        for mesh in doc['meshes']:
            for part in mesh['primitives']:
                fixed_accessors.update(part['attributes'].values())
                if 'indices' in part:
                    fixed_accessors.add(part['indices'])
                for target in part.get('targets',[]):
                    fixed_accessors.update(target.values())
        views = {doc['accessors'][i]['bufferView'] for i in fixed_accessors}
        views.update(image['bufferView'] for image in doc.get('images',[]) if 'bufferView' in image)
        self.accessors = Slots(doc['accessors'],fixed_accessors)
        self.views = Slots(doc['bufferViews'],views)
        end = max(doc['bufferViews'][i].get('byteOffset',0)+doc['bufferViews'][i]['byteLength'] for i in views)
        self.binary = bytearray(end)
        for i in views:
            data = model.view_bytes(i)
            start = doc['bufferViews'][i].get('byteOffset',0)
            self.binary[start:start+len(data)] = data
        self.cache = {}

    def add(self, desc, packed):
        # Blender shares time grids and static samples between many bones.
        token = (json.dumps(desc,sort_keys=True),bytes(packed))
        if token not in self.cache:
            self.binary.extend(b'\0'*(-len(self.binary)%4))
            slot = self.views.put({'buffer':0,'byteOffset':len(self.binary),'byteLength':len(packed)})
            self.binary.extend(packed)
            self.cache[token] = self.accessors.put(dict(desc,bufferView=slot))
        return self.cache[token]

    def copy(self, source, index):
        desc = dict(source.doc['accessors'][index])
        view = desc.pop('bufferView')
        return self.add(desc,source.view_bytes(view))

    def values(self, values, kind):
        desc = {'componentType':5126,'type':kind,'count':len(values)}
        if kind == 'SCALAR':
            desc.update(min=list(values[0]),max=list(values[-1]))
        pack = struct.Struct('<'+'f'*len(values[0])).pack
        return self.add(desc,b''.join(pack(*v) for v in values))

    def finish(self, model, animations):
        doc = dict(model.doc,animations=animations,accessors=self.accessors.finish(),
                   bufferViews=self.views.finish(),buffers=[{'byteLength':len(self.binary)}])
        js = json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode()
        js += b' ' * (-len(js)%4)
        self.binary.extend(b'\0'*(-len(self.binary)%4))
        return (struct.pack('<4sIII4s',b'glTF',2,28+len(js)+len(self.binary),len(js),b'JSON') +
                js + struct.pack('<I4s',len(self.binary),b'BIN\0') + self.binary)


def timed_contact(source, sampler, frames, pool):
    """Keep every authored pose, duplicate contact, and rescale Hermite tangent rates."""
    times = [v[0] for v in source.floats(sampler['input'])]
    if len(times) <= 2:  # Exporter's constant joint, spanning the whole take.
        return {p:pool.copy(source,i) if p in ('input','output') else i for p,i in sampler.items()}
    start,end = times[0],times[-1]
    duration = end-start
    wind,impact,recoil = [(f-1)/24 for f in frames]
    old = (0,wind,impact,recoil,duration)
    new = (0,.40,.52,.62,1.)
    hold = .055
    def warped(t):
        k = min(3,max(0,bisect_right(old,t+1e-6)-1))
        a = new[k]+(hold if k==2 else 0)
        return start+duration*(a+(new[k+1]-a)*(t-old[k])/(old[k+1]-old[k]))
    dst = [warped(t-start) for t in times]
    hit = next((i for i,t in enumerate(times) if abs(t-start-impact)<.0001),None)
    if hit is not None:
        dst[hit] = start+duration*new[2]
    values = source.floats(sampler['output'])
    cubic = sampler.get('interpolation')=='CUBICSPLINE'
    if cubic:
        for i in range(len(times)):
            for tangent,j in ((0,i-1),(2,i+1)):
                if not 0<=j<len(times):
                    continue
                dt = dst[j]-dst[i]
                if hit is not None and min(i,j)==hit:
                    dt -= duration*hold*(1 if j>i else -1)
                scale = (times[j]-times[i])/dt
                values[3*i+tangent] = tuple(v*scale for v in values[3*i+tangent])
    if hit is not None:
        dst.insert(hit+1,start+duration*(new[2]+hold))
        if cubic:
            at=3*hit
            value=values[at+1]
            zero=(0.,)*len(value)
            values[at:at+3]=[values[at],value,zero,zero,value,values[at+2]]
        else:
            values.insert(hit+1,values[hit])
    return dict(sampler,input=pool.values([(v,) for v in dst],'SCALAR'),
                output=pool.values(values,source.doc['accessors'][sampler['output']]['type']))


def clip_channels(pool, original, donor, kind, original_clip, donor_clip):
    name = original_clip['name']
    source = donor if donor_clip else original
    clip = donor_clip or original_clip
    timing = CONTACT_FRAMES.get(kind) if name=='attack' and donor_clip else None
    output = dict(clip,channels=[],samplers=[])
    if timing:
        output['extras'] = dict(clip.get('extras',{}),m9ContactTiming=1)
    original_names = {n['name']:i for i,n in enumerate(original.doc['nodes'])}
    def transfer(asset, take, include):
        samplers={}
        for channel in take['channels']:
            node = asset.doc['nodes'][channel['target']['node']]
            if not include(node['name']):
                continue
            dest = original_names[node['name']]
            if asset is donor:
                for prop,default in TRS.items():
                    a,b = node.get(prop,default),original.doc['nodes'][dest].get(prop,default)
                    if max(abs(x-y) for x,y in zip(a,b))>1e-5:
                        raise ValueError(f'{kind}: source bind pose differs at {node["name"]} {prop}')
            idx = channel['sampler']
            if idx not in samplers:
                sampler = take['samplers'][idx]
                copy = (timed_contact(asset,sampler,timing,pool) if timing and not take.get('extras',{}).get('m9ContactTiming') else
                        dict(sampler,input=pool.copy(asset,sampler['input']),output=pool.copy(asset,sampler['output'])))
                samplers[idx]=len(output['samplers'])
                output['samplers'].append(copy)
            output['channels'].append(dict(channel,sampler=samplers[idx],target=dict(channel['target'],node=dest)))
    if kind=='trade_cart' and name=='walk':
        def original_part(n):
            return n=='Wagon' or n.startswith('Wheel_')
    elif timing:
        # Preserve the production elbow IK, loaded bowstring and projectile visibility.
        # Only their shared ancestors and the supporting body are re-authored. Existing
        # M9 contact timing is applied to the new body and never repeated on the hands.
        def original_part(n):
            if kind in REFIT_STRINGS and n in ('UpperString','LowerString'):
                return False
            return n not in ('Root','Chest','Head','Withers','HorseHead','Tail') and not n.startswith(('Thigh.','Shin.','Front.','Hind.'))
    elif donor_clip and kind in (*armoured.RIDERS,mangudai.ID,repeater.ID):
        def original_part(n):
            return n in ('Crest','HorsehairCrest','Mantle.L','Mantle.R','Tassel.L','Tassel.R')
    else:
        transfer(source,clip,lambda n: True)
        return output
    transfer(source,clip,lambda n: not original_part(n))
    transfer(original,original_clip,original_part)
    return output


def draw_with_elbow_hinge(rig):
    """Keep the original nock path; let the right elbow fold in a single transported plane."""
    organic.archery(rig)
    bones=rig.pose.bones
    arm,fore=bones['Arm.R'],bones['Fore.R']
    grip=bones['Root'].bone.head_local+organic.BODY_SCALE*Vector(organic.GRIPS['archer']['R'])
    shoulder,elbow=arm.bone.head_local,fore.bone.head_local
    upper,lower=elbow-shoulder,grip-elbow
    rest=(grip-shoulder).normalized()
    hinge=rest.cross(upper).normalized()
    hand_local=fore.bone.matrix_local.inverted() @ grip
    lengths=upper.length,lower.length
    upper_rest,lower_rest=upper.angle(rest),lower.angle(rest)
    # Transport between neighbouring aim rays. Rotating from the bind ray
    # directly flips the shoulder when the drawing hand passes the cheek.
    orientation=Quaternion()
    previous=rest
    targets=[]
    for frame in range(1,21):
        bpy.context.scene.frame_set(frame)
        targets.append(fore.matrix @ hand_local - shoulder)
    rotations=[]
    for target in targets:
        distance=target.length
        u,v=lengths
        def bend(a,b):
            return acos(max(-1.,min(1.,(a*a+distance*distance-b*b)/(2*a*distance))))
        direction=target.normalized()
        orientation=previous.rotation_difference(direction) @ orientation
        previous=direction
        upper_q=orientation @ Quaternion(hinge,bend(u,v)-upper_rest)
        lower_q=orientation @ Quaternion(hinge,lower_rest-bend(v,u))
        rotations.append((upper_q,upper_q.inverted() @ lower_q))
    # Once the fingers leave the nock the wrist is free. Return the actual
    # joints to guard instead of dragging the wrist target through the shoulder.
    release=rotations[-1]
    for i in range(1,11):
        t=i/10
        rotations.append(tuple(q.slerp(Quaternion(),t*t*(3-2*t)) for q in release))
    for frame,(upper_q,fore_q) in enumerate(rotations,1):
        for bone,q in ((arm,upper_q),(fore,fore_q)):
            bone.rotation_euler=q.to_euler('XYZ',bone.rotation_euler)
            bone.keyframe_insert(data_path='rotation_euler',frame=frame,group=bone.name)
    rig.animation_data.action=None
    for bone in bones:
        bone.matrix_basis=Matrix.Identity(4)
    bpy.context.scene.frame_set(1)


def make_donor(kind, source_module, run_recipe, directory):
    authored = {'idle','walk'}
    if kind in GENERAL_ATTACK:
        authored.add('attack')
    if kind=='villager':
        authored.update(('gather','build'))
    def export_animation(_path, **options):
        rig = next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
        for name in authored:
            bpy.data.actions.remove(bpy.data.actions[name])
        animate_unit(rig,kind,'Withers' in rig.pose.bones,clips=authored)
        if kind=='archer':
            draw_with_elbow_hinge(rig)
        if kind in REFIT_STRINGS:
            from m9_hero_helpers import draw_string
            palm,_ = grips(kind,rig.pose.bones)
            draw_string(rig,{'R':palm-rig.data.bones['Root'].head_local},0.)
        if kind in CONTACT_FRAMES:
            # The source recipe authored the specialist clip on this exact bind rig.
            # Add the body on its native frame clock before applying shared hit timing.
            pose = Pose(rig)
            action = bpy.data.actions['attack']
            rig.animation_data.action = action
            wind,impact,recoil = CONTACT_FRAMES[kind]
            if 'Withers' in pose.bones:
                from unit_mounted_motion import mounted_attack
                end = int(action.frame_range[1])
                beats = ((1,0,0),(wind,1,0),(impact,0,1),(recoil,0,.62),(end,0,0))
                mounted_attack(pose,kind,beats)
            else:
                from unit_ground_actions import specialist_body
                specialist_body(pose,kind,(wind,impact,recoil))
            pose.clear()
            authored.add('attack')
            if kind in REFIT_STRINGS:
                for name in ('UpperString','LowerString'):
                    rig.pose.bones[name].rotation_mode='QUATERNION'
            # The specialist recipes animate these sockets with quaternions.
            # Restore their evaluation mode after clearing the body pose.
            for socket in ('Sword','Weapon'):
                if socket in rig.pose.bones:
                    rig.pose.bones[socket].rotation_mode='QUATERNION'
        fit_bow_guard(rig,kind)
        # Fallen equipment and wagon mechanics keep the original production tracks.
        for action in list(bpy.data.actions):
            if action.name not in authored:
                bpy.data.actions.remove(action)
        options.update(export_force_sampling=True,export_materials='NONE',export_tangents=False)
        export_glb(str(directory/(kind+'.glb')),**options)
    # Use each recipe's own fitted skeleton (including bowstring roll, hoof
    # shape and ankle pivots). Intercept only the last step, before rigid meshes
    # are detached from the armature by the ordinary exporter.
    with patch.object(source_module,'export_glb',export_animation):
        run_recipe(directory,kind)
    return Glb((directory/(kind+'.glb')).read_bytes())


def routes():
    # Four M10 remasters kept their entity IDs but fitted new rigs to the final sculpture.
    updated = (*armoured.RIDERS,mangudai.ID,repeater.ID)
    return ([(k,organic,organic.export_asset) for k in organic.PEOPLE] +
            [(k,military,military.export_unit) for k in (*military.FOOT,*military.MOUNTED)] +
            [(k,heroes,lambda directory,kind: heroes.build(kind,directory)) for k in (*heroes.INFANTRY,*heroes.RIDERS) if k not in updated] +
            [(k,armoured,lambda directory,kind: armoured.build(kind,directory)) for k in armoured.RIDERS] +
            [(mangudai.ID,mangudai,lambda directory,_: mangudai.build(directory)),
             (repeater.ID,repeater,lambda directory,_: repeater.build(directory))] +
            [(k,field,field.export_asset) for k in (*field.FOOT,*field.CARAVAN)] +
            [(k,roster,lambda directory,kind: roster.build_figure(kind,directory))
             for k in ('shield_swordsman','halberdier','hussar_raider','royal_longbowman')] +
            [(k,None,None) for k in field.SIEGE])


def main():
    if bpy.app.version != (5,3,0):
        raise RuntimeError('Run this generator in Blender 5.3.0')
    directory,only = generator_args(default_directory=UNIT_DIR)
    with TemporaryDirectory(prefix='m9-motion-') as tmp:
        for kind,module,run_recipe in selected_assets(routes(),only):
            if module is None and only is None:
                continue
            path = directory/(kind+'.glb')
            before = path.read_bytes()
            original = Glb(before)
            clips = original.doc['animations']
            names = {a['name'] for a in clips}
            required = {'walk','idle','attack','death'}
            if kind=='villager':
                required.update(('gather','build'))
            if kind in ('mangonel','trebuchet'):
                required.update(('pack','unpack','fire'))
            if missing := required-names:
                raise ValueError(f'{kind}: missing source clips {sorted(missing)}')
            if module is None:
                print(f'{kind}: retained siege mechanism clips {sorted(names)}',flush=True)
                continue
            donor = make_donor(kind,module,run_recipe,Path(tmp))
            fresh = {a['name']:a for a in donor.doc['animations']}
            if not {'idle','walk'}<=fresh.keys() or not fresh.keys()<=names:
                raise ValueError(f'{kind}: mismatched motion library {sorted(fresh)} vs {sorted(names)}')
            pool = AnimationBuffer(original)
            merged = Glb(pool.finish(original,[clip_channels(pool,original,donor,kind,a,fresh.get(a['name'])) for a in clips]))
            result = plant_root_tracks(merged,kind,AnimationBuffer(merged))
            if result != before:
                with NamedTemporaryFile(dir=directory,suffix='.glb',delete=False) as staged:
                    temporary = Path(staged.name)
                try:
                    temporary.write_bytes(result)
                    if path.read_bytes()!=before:
                        raise RuntimeError(f'{path} changed while animation was being prepared')
                    temporary.replace(path)
                finally:
                    temporary.unlink(missing_ok=True)
            retimed = {'attack'} if kind in CONTACT_FRAMES else set()
            print(f'{kind}: authored {sorted(fresh)}, contact-timed {sorted(retimed)}, '
                  f'preserved {sorted(names-fresh.keys()-retimed)}',flush=True)


if __name__=='__main__':
    main()
