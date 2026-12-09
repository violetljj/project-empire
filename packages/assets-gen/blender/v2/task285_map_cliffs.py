"""Two Golden Basin straight modules. Keep the signed base's entire end section untouched."""
from math import exp, pi, sin
from random import Random

import bpy

from terrain_prop_rocks import chip, layered_cliff


def straight_variant(kind):
    layered_cliff("straight")
    wall,=(o for o in bpy.context.scene.objects if o.type=="MESH")
    foot=wall.data.materials[2]
    shelf=wall.data.materials[1]
    for vertex in wall.data.vertices:
        x,y,z=vertex.co
        t=x+.5
        if not 1e-6<t<1-1e-6:
            continue
        envelope=sin(pi*t)**2
        if kind=="straight_v2":
            # A sheared ledge has collapsed below a small surviving overhang.
            cleft=exp(-((x+.065)/.118)**2)
            overhang=exp(-((z-.78)/.183)**2)
            face=max(0,min(1,(.23-y)*2.9))
            vertex.co.y+=envelope*face*(.21*cleft-.103*overhang)
            vertex.co.z-=envelope*min(1,z/.45)*(.185*cleft+.051*overhang)
        else:
            # Raised central buttress, with a lighter limestone bench descending
            # to the other side. The toe is battered rather than a vertical box.
            knuckle=exp(-((x-.128)/.207)**2)
            slope=max(0,min(1,(.27-y)*2.8))
            vertex.co.y-=envelope*knuckle*slope*(.045+.139*sin(min(1,z)*pi))
            vertex.co.z+=envelope*min(1,z/.51)*(.140*knuckle+.040*x)
    wall.data.update()
    rng=Random(28512 if kind=="straight_v2" else 28513)
    rubble=((-0.17,-.39,.14,.10,.10),(.03,-.411,.104,.067,.082),(.19,-.415,.063,.045,.062))
    if kind=="straight_v3":
        rubble=((-.23,-.414,.11,.07,.09),(-.102,-.444,.076,.039,.058))
    for j,(x,y,w,d,h) in enumerate(rubble):
        chip("Fallen layered talus within the cliff tile",rng,(x,y),(w,d,h),shelf if j==0 else foot)
