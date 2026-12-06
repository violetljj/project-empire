"""Joinery, player standards and window frames shared by Xuanyao buildings."""
from math import pi, sin

from building_fittings import banner
from mesh import beam, box, mesh, plain, profile_z


TILE = "tile_blue_gray"
EARTH = "earth_rammed"
STONE = "stone_ashlar"
LIME = "plaster_lime"
WOOD = "wood_old_planks"


def lacquer():
    # Linear tones: an earthier red on pillars than bright imperial vermilion.
    return plain("Weathered oxblood lacquer", (.33, .094, .052), .70)


def block(name, xyz, size, surface):
    return box(name, xyz, size, surface, bevel=0)


def post(x, y, bottom, top, radius, finish):
    profile_z("Splayed stone post shoe",
              [(radius*1.34, bottom), (radius*1.34, bottom+.056),
               (radius*1.15, bottom+.092), (radius*1.07, bottom+.14)],
              STONE, center=(x, y), sides=10, cap=True)
    profile_z("Lacquer on tapered timber",
              [(radius, bottom+.132), (radius, bottom+.26), (radius*.85, top)],
              finish, center=(x, y), sides=12, cap=True)


def bracket(x, y, z, outward, paint):
    """Two shoulders, then alternating cantilevers to the eave purlin."""
    block("Tou bearing block", (x, y, z), (.24, .23, .12), WOOD)
    for level, reach in enumerate((.19, .34)):
        foot = z+.042+.105*level
        for sign in (-1, 1):
            beam("Paired rising bracket arm", (x+sign*.04, y, foot),
                 (x+sign*reach, y, foot+.105), .072, .075, paint, bevel=0)
        block("Projecting eaves cantilever", (x, y+outward*(.07+.056*level), foot+.09),
              (.118, .31+.105*level, .091), paint)


def flag(work, x, y, z, w, h, support, foot=None):
    """The small woven selvedges are gold, even when the field changes team."""
    banner("east_asia", work, (x,y,z), w, h, support=support, floor=foot)
    width, height = 1.18*w, 1.22*h
    gold = plain("Old gold cotton selvedge", (.51,.322,.119), .89)
    for edge in (.04,.94):
        verts = []
        for v in (.01, .99):
            for u in (edge, edge+.018):
                wave = width*(.079*sin(pi*u)+.027*sin(3*pi*u))*(1.1-v)
                notch = (1-abs(2*u-1))*(1-v)*height*.16
                verts.append((x+(u-.5)*width,y+wave-.005,z-height*(1-v)+notch))
        mesh("Woven ochre edge", verts, [(0,1,3,2)], gold)


def lattice(x, y, sill, width, height, side=False):
    """A deep dark window with a returned reveal and a few stout mullions."""
    def piece(name, u, z, w, depth, h, mat, offset=0):
        if side:
            block(name,(x+offset,y+u,z),(depth,w,h),mat)
        else:
            block(name,(x+u,y-offset,z),(w,depth,h),mat)
    piece("Shadow in window reveal",0,sill+height/2,width,.038,height,WOOD)
    paper = plain("Amber oiled window paper",(.46,.35,.215),.87)
    piece("Oiled paper behind lattice",0,sill+height/2,width-.059,.026,height-.064,paper,.020)
    for u in (-.5,-.17,.17,.5):
        piece("Oiled lattice uprights",u*(width-.023),sill+height/2,.024,.042,height,WOOD,.040)
    for v in (0,.55,1):
        piece("Lattice transom",0,sill+v*height,width+.026,.043,.026,WOOD,.041)
