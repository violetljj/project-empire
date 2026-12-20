"""Fit the issued skeleton and sewn panels together, before VAT sampling.

Geometry is in the workshirt's millimetres. The reference crown (not hat)
is 705. Joint rotations stay in their original rest frames.
"""
import numpy as np
from mathutils import Vector
from regiment_rig import node_matrices
from artisan_people import ramp


class Frame:
    def __init__(self, meshes, key, height):
        def joint(label):
            return meshes[key][meshes['joint-'+label]].mean(0)*705/height
        self.hip = joint('l-upper-leg')[1]
        self.knee = joint('l-knee')[1]
        shoulder = joint('l-shoulder')
        elbow = joint('l-elbow')
        wrist = joint('l-hand')
        self.upper = np.linalg.norm(elbow-shoulder)
        self.fore = np.linalg.norm(wrist-elbow)
        self.span = shoulder[0]
        self.levels = [0, 44, 112, 190, 339, 403, 470, 537, 566, 608, 705, 780]
        self.rise = [0, 44, 108, self.knee, self.hip, 422+(self.hip-374)*.4,
                     489, shoulder[1], 588, 621, 705, 773]
        self.skull = {'reed':.852, 'oak':.87, 'ash':.895}[key]
        self.width = {'reed':.89, 'oak':.88, 'ash':.865}[key]
        self.shifts = {}

    def leg(self, points):
        x,y,z = points.T
        # Keep the two boots centred under the ankles, not the pelvis.
        axis = np.sign(x)*np.interp(y,[44,190,339],[59,53,37])
        thin = np.interp(y,[0,95,128,190,237,320],[.88,.84,.86,.81,.87,.94])
        depth = np.interp(y,[0,65,135,205,300],[.93,.92,.82,.84,.94])
        return np.column_stack((axis+(x-axis)*thin, np.interp(y,self.levels,self.rise),
                                -21+(z+21)*depth))

    def arm_shift(self, y):
        # Extend along the suspended arm; do not scale the tool or hand.
        dx = self.span-82.3
        upper = self.upper-99.8
        lower = self.fore-89.7
        a = np.clip((537-y)/91,0,1)*upper
        b = np.clip((446-y)/77,0,1)*lower
        return dx+.414*a+.499*b, self.rise[7]-537-.91*a-.86*b

    def fit_joints(self, centers):
        moved = {}
        for name,pos in centers.items():
            x,y,z = np.array(pos)*1000
            q = np.array([x,np.interp(y,self.levels,self.rise),z])
            if name=='Root':
                q = np.array([x,y,z])
            if name.startswith('Toes.'):
                q = self.leg(np.array([[x,y,z]]))[0]
            if name.startswith(('Arm.', 'Fore.', 'Hand.', 'Thumb.', 'Fingers.', 'WorkTool')):
                level = {'Arm':537, 'Fore':446}.get(name.split('.')[0],369)
                dx,dy = self.arm_shift(level)
                q = [x+np.sign(x)*dx,y+dy,z]
            moved[name] = Vector(q)*.001
            self.shifts[name] = moved[name]-pos
        return moved

    def fit_panels(self, p, shaped, bones, uv):
        x,y,z = p.T
        u,v = (uv*[800,1728]).T
        q = shaped.copy()
        width = np.interp(y,[220,330,408,475,535,583,610],
                          [.97,self.width,self.width,.90,.94,.86,self.skull])
        q[:,0] *= width
        q[:,1] += np.interp(y,self.levels,self.rise)-y
        q[:,2] = -9+(q[:,2]+9)*np.interp(y,[245,330,430,524,590,628],
                                        [.97,.85,.84,.87,.89,self.skull])
        # The hem lies on top of the breeches, not on the shins.
        blend = (1-ramp(y,248,304))[:,None]
        q += blend*(self.leg(shaped)-q)
        # Sleeves include a chest-weighted cap. Use the pattern to carry it
        # with the arm instead of tearing a seam along the dominant joint.
        sleeve = (u<151)&(v>1266)&(v<1408)&(y>409)&(y<562)&(abs(x)>36)
        hand = np.array([n.startswith(('Hand.','Fingers.','Thumb.','WorkTool')) for n in bones])
        arm = sleeve | np.array([n.startswith(('Arm.','Fore.')) for n in bones])
        dx,dy = self.arm_shift(y)
        axis = np.sign(x)*np.interp(y,[369,446,537],[168,124,82])
        q[arm,0] = (axis+(shaped[:,0]-axis)*.87+np.sign(x)*dx)[arm]
        q[arm,1] = (shaped[:,1]+dy)[arm]
        q[arm,2] = (-12+(shaped[:,2]+12)*.88)[arm]
        dx,dy = self.arm_shift(369)
        q[hand] = p[hand]
        # WorkTool is attached to the right wrist, including vertices
        # that extend over the body midline.
        q[hand,0] += np.where(np.char.endswith(bones[hand],'.L'),dx,-dx)
        q[hand,1] += dy
        return q

    def retarget(self, g, write, scale):
        doc = g.document
        rest,parents = node_matrices(doc)
        offsets = {}
        for i,node in enumerate(doc['nodes']):
            name = node.get('name')
            if name not in self.shifts:
                continue
            parent = parents[i]
            delta = self.shifts[name]-self.shifts.get(doc['nodes'][parent]['name'],Vector())
            offsets[i] = np.array(rest[parent].to_3x3().inverted()@delta)
            node['translation'] = ((np.array(node['translation'])+offsets[i])*scale).tolist()
        for clip in doc['animations']:
            for ch in clip['channels']:
                target = ch['target']
                if target['path']=='translation':
                    idx = clip['samplers'][ch['sampler']]['output']
                    write(idx,(g.array(idx)+offsets[target['node']])*scale)
        skin = doc['skins'][0]
        inv = skin['inverseBindMatrices']
        data = g.view(g.source_accessors[inv]['bufferView'])
        binds = np.frombuffer(data,'<f4').reshape(-1,4,4).copy()
        for mat,i in zip(binds,skin['joints'],strict=True):
            mat[3,:3] = (mat[3,:3]-np.array(self.shifts[doc['nodes'][i]['name']])@mat[:3,:3])*scale
        world,_ = node_matrices(doc)
        for mat,i in zip(binds,skin['joints'],strict=True):
            assert np.allclose(np.array(world[i])@mat.T,np.eye(4),atol=2e-5)
        write(inv,binds.reshape(-1,16))
