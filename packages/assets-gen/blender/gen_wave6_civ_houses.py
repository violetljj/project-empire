"""Six domestic courts. Front doors face -Y and all dimensions are in tiles."""

from math import cos, pi, sin, tau
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from building_craft import Joinery, doorway, fence, palette
from civ6_details import archrow, banner, face, roof, stair
from common_utils import export_glb, make_pbr_material, reset_scene
from gen_courts import CourtMesh, eastern_house, lantern, oasis_house, paintbox, tube, vase
from gen_new_civs import PIGMENTS, dragon, roundshield, square_rings
from gen_steppe import baggage, ground_rug, radial, wool_tent
from gen_wave3_houses import casement, log_stack, reed_roof
from gen_wave5_eastern import PALACE_DYES, PROFILES as EAST_PROFILES, STEPPE_DYES
from gen_wave5_highlands import PAINT, fire, northern_roof
from gen_wave5_southern import MosaicPanels, PROFILES as SOUTH_PROFILES, arched_light
from gen_wave5_southern import lantern as brass_lamp
from generator_cli import generator_args, selected_assets
from pbr_craft import finish_pbr
from royal_masonry import clipped, place, spun


def clearing(g, phase, dirt, chip):
    """A worn court fades into a low sloping gravel shoulder with chipped corners."""
    outline = [(-.70,-.96),(-.18,-.98),(.44,-.96),(.85,-.92),(.96,-.78),
               (.98,-.29),(.96,.49),(.91,.84),(.79,.96),(.29,.97),(-.40,.98),
               (-.83,.92),(-.96,.79),(-.97,.30),(-.96,-.46),(-.92,-.82)]
    rings = []
    for scale, height in ((1.045,0),(1.02,.025),(.98,.064),(.94,.090)):
        rings.append([(x*scale+.014*sin(i*7+phase),y*scale+.018*cos(i*5+phase),
                       height if height in (0,.090) else height+.004*cos(i*9+phase))
                      for i,(x,y) in enumerate(outline)])
    g.rings(rings,dirt)
    for i,(x,y) in enumerate(outline):
        if i in (1,2):  # Leave the doorstep clear.
            continue
        for j in range(2 if i%3==0 else 1):
            r=.046+.018*(1+cos(3*i+phase+j))
            xx=x*(.98+.045*j)+.027*sin(i+phase)
            yy=y*(.98+.045*j)+.02*cos(i+phase)
            spun(g,xx,yy,[(.013,r*.84),(.041,r),(.064+.011*sin(i),r*.64)],
                 5,[dirt,chip],i*.71)


def waterskin(g,x,y,z,lean):
    # Pinched shoulder, flared stitched bottom and a separate loop over the rack.
    loops=[]
    for dz,width,depth in ((0,.035,.028),(.022,.074,.042),(.099,.089,.050),
                            (.177,.064,.045),(.218,.024,.021),(.249,.021,.018)):
        loops.append([(x+lean*dz+width*cos(i*tau/10),y+depth*sin(i*tau/10),z+dz)
                      for i in range(10)])
    g.rings(loops,'hide')
    g.stick((x+lean*.24,y,z+.237),(x+lean*.25,y,z+.252),.05,'seam',n=7)
    tube(g,[(x-.06,y,z+.155),(x-.071,y,z+.248),(x-.032,y,z+.303),
            (x+.049,y,z+.298),(x+.071,y,z+.239),(x+.060,y,z+.156)],.009,'cord',5)


def steppe(g):
    from m18_w2_exotic_dark_steppe_nomad import house
    house(g)


def eastern(g):
    from m18_w2_exotic_dark_east_asia import house
    house(g)


def oasis(g):
    from m18_w2_exotic_dark_desert_oasis import house
    house(g)


def nordic(g):
    from m18_w2_exotic_dark_nordic_viking import house
    house(g)


def byzantine(g):
    from m18_w2_exotic_dark_byzantine_med import house
    house(g)


def meso(g):
    from m18_w2_exotic_dark_meso_sun import house
    house(g)


MODELS = {
    'house_steppe_nomad_dark':steppe, 'house_east_asia_dark':eastern,
    'house_desert_oasis_dark':oasis, 'house_nordic_viking_dark':nordic,
    'house_byzantine_med_dark':byzantine, 'house_meso_sun_dark':meso,
}
DYES = PIGMENTS | STEPPE_DYES | PALACE_DYES | {k:v[0] for k,v in PAINT.items()} | {
    'lamp_silk':'e55739', 'porphyry':'76425a', 'bronze':'ad7848', 'amber':'e6ab56',
    'strawshade':'a97643', 'cord':'c6a57a', 'glass':'f2bd77',
}
PROFILES = EAST_PROFILES | SOUTH_PROFILES | {k:v[1] for k,v in PAINT.items()} | {
    'ivory':'plaster','red':'masonry','tile':'masonry','blossom':'leaf','flower':'leaf',
    'glass':'amber', 'lamp_silk':'lamp_silk','cinnabar':'wood','flame':'flame',
    'felt':'fleece','fleck':'fleece','strawshade':'thatch','porphyry':'marble',
}


def build(directory,only=None):
    from m18_w2_exotic_dark_craft import sculpt
    for name, recipe in selected_assets(MODELS.items(), only):
        sculpt(name, recipe)
        export_glb(str(directory / (name + '.glb')), export_vertex_color='ACTIVE', export_tangents=True)


if __name__=='__main__':
    build(*generator_args())
