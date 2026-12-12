"""Shared round-limb geometry for Blackwood hardwoods and coppices."""

from math import cos, sin, tau

from mathutils import Vector

from mesh import mesh


def limb(label, centers, radii, bark, sides=8):
    points, faces = [], []
    centers = [Vector(center) for center in centers]
    for i, (point, radius) in enumerate(zip(centers, radii, strict=True)):
        direction = (centers[min(i+1,len(centers)-1)] - centers[max(i-1,0)]).normalized()
        across = direction.cross(Vector((0,1,0)))
        if across.length < .02:
            across = direction.cross(Vector((1,0,0)))
        across.normalize()
        up = direction.cross(across)
        points.extend(point + radius * (across*cos(tau*j/sides) + up*sin(tau*j/sides)) for j in range(sides))
        if i:
            start = (i-1)*sides
            for j in range(sides):
                k = (j+1) % sides
                faces.append((start+j,start+k,start+k+sides,start+j+sides))
    faces.extend((tuple(range(sides))[::-1],tuple(range(len(points)-sides,len(points)))))
    return mesh(label,points,faces,bark,smooth=True)
