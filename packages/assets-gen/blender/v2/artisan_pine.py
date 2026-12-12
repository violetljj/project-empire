"""Pines for the clearing edge and forest interior, from one skeleton per tree."""

from math import cos, sin, tau
from random import Random

from mathutils import Vector

from artisan_pine_needles import Sprays
from mesh import UV_SURFACE, material, mesh


UP = Vector((0,0,1))

# Height, lateral reach and number of primary limbs. Wind exposure leaves
# breaks between the skirts; no tier is a copy spun about the central axis.
CROWNS = (
    ((.296,1.34,5),(.369,1.30,5),(.483,1.06,4),(.588,.81,4),
     (.713,.57,3),(.811,.35,2),(.902,.21,2)),
    ((.295,1.01,4),(.394,1.23,5),(.522,1.04,5),(.681,.88,4),
     (.749,.64,3),(.831,.38,2),(.929,.22,2)),
    ((.262,1.02,3),(.324,1.32,5),(.432,1.28,4),(.544,.94,4),
     (.666,.81,3),(.752,.66,2),(.842,.37,2),(.909,.23,2)),
)


class Bark:
    """Tapered closed limbs; unwrap along the grain instead of by face."""
    def __init__(self):
        self.points, self.faces, self.uv = [], [], []

    def limb(self, path, radii, sides):
        start = len(self.points)
        axis = (path[1]-path[0]).normalized()
        seam = Vector((0,1,0)) if abs(axis.y)<.85 else Vector((1,0,0))
        across = axis.cross(seam).normalized()
        length = 0
        width = radii[0]*tau
        for j, radius in enumerate(radii):
            point = path[j]
            axis = (path[j+1]-path[max(0,j-1)]).normalized()
            across = (across-axis*across.dot(axis)).normalized()
            normal = axis.cross(across)
            if j:
                length += (point-path[j-1]).length
            first = len(self.points)
            for i in range(sides):
                angle = i*tau/sides
                self.points.append(point+radius*(cos(angle)*across+sin(angle)*normal))
                self.uv.append((width*i/sides,length,width))
                if j:
                    a,b = first+i,first+(i+1)%sides
                    self.faces.append((a-sides,b-sides,b,a))
        end = len(self.points)
        self.points.append(path[-1])
        self.uv.append((width*.5,length+(path[-1]-path[-2]).length,width))
        self.faces.append(tuple(reversed(range(start,start+sides))))
        for i in range(sides):
            self.faces.append((end-sides+i,end-sides+(i+1)%sides,end))

    def finish(self):
        bark = material("wood_bark")
        # Bake the 1.7 m repeat into UV0 for every map, including AO.
        repeat_x,repeat_y = bark["repeat_tiles"]
        for node in bark.node_tree.nodes:
            if node.type == "TEX_IMAGE":
                for link in list(node.inputs["Vector"].links):
                    bark.node_tree.links.remove(link)
        wood = mesh("Pine: load-bearing leader and tapered branches",
                    self.points, self.faces, bark, smooth=True, auto_uv=False).data
        uv = wood.uv_layers.new(name=UV_SURFACE)
        for face in wood.polygons:
            coords = [self.uv[i] for i in face.vertices]
            end_grain = all(v==0 for _,v,_ in coords)
            seam = any(u>w*.5 for u,_,w in coords)
            for loop, (u,v,w) in zip(face.loop_indices,coords,strict=True):
                if end_grain:
                    a = tau*u/w
                    u,v = cos(a)*w/tau,sin(a)*w/tau
                elif seam and u == 0:
                    u = w
                uv.data[loop].uv = (u/repeat_x,v/repeat_y)


def pine(variant, *, interior=False):
    rng = Random(2787+variant*337)
    height = (3.43,3.95,3.72)[variant]
    lean = (-.12,.06,.23)[variant]
    crown = Sprays(interior)
    wood = Bark()
    def trunk(t):
        return Vector((lean*t**1.69+.032*sin(7*t),.052*sin(5*t),height*t))

    wood.limb([trunk(t) for t in (0,.061,.171,.342,.523,.735,.904,1)],
              [.183,.136,.118,.098,.071,.046,.023], 6 if interior else 13)
    if not interior:
        for k in range(5):
            a = k*tau/5+.30
            out = Vector((cos(a),sin(a),0))
            wood.limb([UP*.21,out*.179+UP*.071,out*(.29+.058*cos(a*2))+UP*.009],
                      [.072,.05],5)
    # Draw the same growth sequence for both models. Reduction only affects
    # radial tessellation, branch bends, and selected secondary needle sprays.
    phase = (.46,.12,1.14)[variant]
    for h,reach,count in CROWNS[variant]:
        phase += rng.uniform(.76,1.83)
        for i in range(count):
            angle = phase+tau*i/count+rng.uniform(-.302,.302)
            out = Vector((cos(angle),sin(angle),0))
            side = UP.cross(out)
            t = h+rng.uniform(-.050,.048)
            root = trunk(t)
            span = reach*rng.uniform(.79,1.15)*(1+(.05,.06,.15)[variant]*out.x)
            sweep = rng.uniform(-.19,.21)*span
            fall = span*(.215-.26*t)*rng.uniform(.44,1.46)
            bend = root + out*span*.52 + side*sweep*.28 - UP*fall*.84
            end = root + out*span + side*sweep + UP*(.235*t-fall + rng.uniform(-.064,.082))
            size = .016+.026*span
            if interior:
                wood.limb([root,bend,end],[size,.53*size],3)
            else:
                wood.limb([root, root.lerp(bend,.47)+UP*.039, bend,
                           bend.lerp(end,.72)-UP*.038,end],
                          [size,size*.82,size*.55,size*.27],5)

            for j in range(8):
                advance = .136+j*.104
                foot = (root.lerp(bend,advance/.52) if advance<.52
                        else bend.lerp(end,(advance-.52)/.48))
                for sign in (-1,1):
                    a = angle+sign*(1.35-advance*.68+rng.uniform(-.13,.14))
                    distance = (.194+span*.325)*rng.uniform(.86,1.13)*(1-.15*advance)
                    z = .36*t-.32+advance*.27+rng.uniform(-.21,.23)
                    stem = Vector((cos(a),sin(a),z))*distance
                    width = distance*rng.uniform(.64,.85)
                    roll = sign*rng.uniform(-.28,1.11)
                    shade = max(0,min(3,int(t*2.2+advance+rng.uniform(-.77,.84))))
                    keep = (j+(sign>0))%2==0 or (i==0 and j==1)
                    crown.shoot(foot,stem,width,roll,shade,keep=keep)

            # Sun-seeking end buds rise above the dipped branch tips.
            for j in range(5):
                a = angle+(.0,-.67,.54,-.32,.28)[j]
                size = (.149+span*.19)*rng.uniform(.81,1.18)
                stem = Vector((cos(a),sin(a),rng.uniform(.17,.79)))*size
                crown.shoot(end.lerp(bend,.18 if j else .05),stem,.88*size,
                            rng.uniform(-1,1),2+(j%2),keep=j in (0,1))

    # Broken spiral of new candles instead of a terminal green sphere.
    for i in range(38):
        t = .776+.209*i/37
        angle = i*2.399963+phase
        size = .13+1.15*(1-t)
        path = Vector((cos(angle),sin(angle),rng.uniform(.28,1.17)))*size
        crown.shoot(trunk(t),path,.85*size,rng.uniform(-1.13,.96),2+i%2,
                    keep=i%2==0 or i==37)
    wood.finish()
    crown.finish()
