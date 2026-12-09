"""Height-aware soot baked into the same brick images as the wall's mortar bond."""

from functools import lru_cache

import numpy as np

from mesh import UV_SURFACE
from task280_iron_materials import SIZE, image_surface, scan_detail, tile_images


WALL_NAMES=("Firebrick panels between timber bents","Fired-brick wall","Square fired-brick tower",
            "Brick hearth stack","Red-brick curtain on a rubble plinth","Brick flank with projecting",
            "Brick guardroom bridging","Battered furnace brickwork")


@lru_cache(maxsize=None)
def elevation_images(kind,courses):
    base,normal,orm=tile_images(kind)
    v,u=np.mgrid[0:SIZE,0:SIZE]/SIZE
    # Only the bond repeats. Weathering runs once along the vertical extent
    # of the physical wall (or the stack as a whole), so no black stripe repeats.
    row=(np.arange(SIZE)*courses/8).astype(int)%SIZE
    pigment=base[row].astype(float)
    noise=scan_detail("stone_rough")
    elevation=1-v
    drift=.031*np.sin(2*np.pi*u)+.018*np.sin(6*np.pi*u+1.2)+.021*noise
    def fade(distance,reach):
        level=np.clip(1-distance/reach,0,1)
        return level*level*(3-2*level)
    rise=courses*.11
    root=fade(elevation+drift,min(.31,.162/rise))
    eave=fade(1-elevation-drift*.78,min(.34,.196/rise))
    dirt=(root*(.40+.06*noise)+eave*(.48+.07*noise))[...,None]
    pigment=pigment*(1-dirt)+np.array((46,39,35))*dirt
    return np.uint8(np.clip(pigment,0,255)), normal[row], orm[row]


def wall_bricks(obj,low,high,work):
    """Keep the original material and physical UVs on upward-facing cap stones."""
    courses=max(2,round((high-low)/.11))
    mesh=obj.data
    slots={}
    for i,surface in enumerate(list(mesh.materials)):
        if surface.name not in ("Guild PBR/brick","Guild PBR/kiln"):
            continue
        kind=surface.name.split("/")[-1]
        weathered=image_surface(f"{kind}_wall_{courses:02d}",(1.20,1),
                                elevation_images(kind,courses),work)
        slots[i]=len(mesh.materials)
        mesh.materials.append(weathered)
    uv=mesh.uv_layers[UV_SURFACE]
    for face in mesh.polygons:
        if abs(face.normal.z)>.93 or face.material_index not in slots:
            continue
        face.material_index=slots[face.material_index]
        for index in face.loop_indices:
            z=mesh.vertices[mesh.loops[index].vertex_index].co.z
            uv.data[index].uv.y=.010+.980*(z-low)/(high-low)


def dress_masonry(pieces,work):
    walls=[p for p in pieces if p.type=="MESH" and p.name.startswith(WALL_NAMES)]
    furnace=[p for p in walls if p.name.startswith("Battered furnace brickwork")]
    if furnace:
        elevations=[v.co.z for part in furnace for v in part.data.vertices]
        base,cap=min(elevations),max(elevations)
    for obj in walls:
        if obj in furnace:
            low,high=base,cap
        else:
            pts=[v.co.z for v in obj.data.vertices]
            low,high=min(pts),max(pts)
        wall_bricks(obj,low,high,work)
