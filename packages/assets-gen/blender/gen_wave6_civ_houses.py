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
    clearing(g,.21,'path','stone')
    x,y,r=-.10,.19,.64
    spun(g,x,y,[(.083,r*1.007),(.109,r*1.004),(.127,r*.997)],24,['soil','seam'])
    wool_tent(g,x,y,r)
    # Geometric madder petals on the conical cover follow the slope of the felt.
    for k in range(16):
        a=(k+.5)*tau/16
        points=[radial(x,y,a+off,r*rr,.094+r*.88*hh+.010)
                for off,rr,hh in ((0,.82,1.264),(.096,.70,1.379),(0,.55,1.51),(-.096,.70,1.379))]
        face(g,points,'madder' if k%2 else 'indigo',(sin(a),-cos(a),1))
    fence(g,(-.84,-.71),(-.85,.34),5,.235)
    fence(g,(-.84,-.71),(-.38,-.73),3,.235)
    fence(g,(.34,-.70),(.83,-.61),3,.224)
    ground_rug(g,-.095,-.622,.48,.30)
    for xx in (.53,.80):
        g.stick((xx,-.14,.09),(xx,-.15,.53),.060,'wood',.045,n=6)
    g.stick((.49,-.15,.519),(.85,-.15,.519),.043,'oak',n=6)
    waterskin(g,.60,-.159,.219,-.10)
    waterskin(g,.738,-.157,.206,.08)
    baggage(g,.676,.486,.67)
    g.stick((.142,-.39,.55),(.154,-.56,.58),.037,'mahogany',n=6)
    brass_lamp(g,.154,-.552,.382,.058,.17)
    for i in range(4):
        a=(i*4+2)*tau/16
        p=radial(x,y,a,r*.89,.747)
        q=radial(x,y,a,r*1.23,.125)
        g.stick(p,q,.016,'cord',n=5)
        g.stick((q[0],q[1],.079),(q[0]+.018*sin(a),q[1]-.018*cos(a),.154),.034,'wood',n=5)


def eastern(g):
    eastern_house(g)
    clearing(g,1.62,'earth','slate')
    # Paper lattice backed by light. Panes stay behind the existing mullions.
    for x in (-.445,.315):
        for j in range(4):
            for k in range(3):
                g.box(x+(j-1.5)*.055,-.264,.359+k*.087,.038,.009,.062,'amber')
    for x in (-.57,.43):
        g.stick((x,-.24,.745),(x,-.34,.741),.030,'lacquer')
        start=len(g.materials)
        lantern(g,x,-.339,.751,.68)
        g.materials[start:]=['lamp_silk' if m=='cinnabar' else m for m in g.materials[start:]]
    # Individual grey bricks peek through whitewash on the courtyard return walls.
    for side in (-1,1):
        for j in range(6):
            yy=-.66+j*.144
            g.box(side*.829,yy,.145+.033*(j%2),.015,.112,.033,'slate')


def oasis(g):
    oasis_house(g)
    clearing(g,2.21,'adobe','sand_light')
    # Hooded wall niches with hanging pierced lanterns flank the taller stair tower.
    for yy,zz in ((.18,.66),(.436,.91)):
        shrine=Joinery()
        shrine.front([(-.073,0),(.073,0),(.073,.084),(.042,.134),(0,.149),
                      (-.042,.134),(-.073,.084)],0,.02,'coffee')
        brass_lamp(shrine,0,-.021,.005,.042,.099)
        clipped(shrine,0,-.012,-.011,.167,.082,.024,'sand_light',.009)
        place(g,shrine,.706,yy,zz,pi/2)
    # On the flat roof a low vent shields the covered courtyard from the afternoon sun.
    for x in (-.58,-.30):
        for yy in (.31,.55):
            g.box(x,yy,.771,.049,.05,.234,'adobe')
    clipped(g,-.44,.43,.983,.393,.322,.047,'sand_light',.027)
    for j in range(4):
        g.box(-.55+j*.072,.297,.81,.028,.019,.157,'coffee')
    for x in (-.45,-.24,-.03):
        g.box(x,-.166,.812,.132,.029,.027,'enamel')


def nordic(g):
    clearing(g,3.82,'soil','slate')
    clipped(g,0,.06,.083,1.37,1.39,.159,'stone',.091)
    for i in range(5):
        zz=.289+i*.121
        for s in (-1,1):
            g.stick((-.665,.06+s*.579,zz),(.665,.06+s*.579,zz),.162,
                    'oak' if i%3 else 'pinewood',n=7)
            g.stick((s*.576,-.612,zz+.048),(s*.576,.729,zz+.048),.141,'wood',n=7)
    northern_roof(g,.06,.914,1.50,1.51,.66,4,9)
    for s in (-1,1):
        yy=.06+s*.705
        g.front([(-.659,.861),(.659,.861),(0,1.54)],yy-.018,.036,'wood')
        for side in (-1,1):
            g.stick((side*.579,yy+s*.022,.955),(side*.037,yy+s*.022,1.46),.057,'carving')
        dragon(g,0,yy+s*.038,1.62,.44,s)
    doorway(g,-.04,-.582,.232,.358,.576)
    casement(g,-.031,-.687,1.028,.211,.203)
    for s in (-1,1):
        roundshield(g,s*.405,-.608,.631,.131)
    stair(g,-.04,-.884,.090,.435,3,.096,.052)
    # Store split fuel lengthwise against the right flank, protected by the eaves.
    log_stack(g,.739,.245)
    window=Joinery()
    casement(window,0,0,0,.236,.237,True)
    place(g,window,.644,-.174,.532,pi/2)
    banner(g,.322,-.572,.916,.148,.22)


def byzantine(g):
    clearing(g,4.79,'path','lightstone')
    x,y=-.058,.22
    clipped(g,x,y,.087,1.43,1.13,.117,'stone',.063)
    g.box(x,y,.198,1.20,.91,1.033,'tile')
    for z,h in ((.25,.079),(.59,.065),(.92,.054),(1.166,.054)):
        g.box(x,y,z,1.218,.929,h,'limestone')
    for j in range(4):
        for i in range(7):
            xx=x+(i-3)*.163+(.036 if j%2 else 0)
            g.box(xx,y+.462,.369+j*.186,.128,.019,.060,'red' if (i+j)%3 else 'ember')
    roof(g,MosaicPanels(g),x,y,1.227,1.51,1.28,.421,'tile',4,10)
    for i in range(9):
        yy=y-.54+i*.137
        g.stick((x,yy-.063,1.685),(x,yy+.065,1.685),.092,'red',.081,n=8)
    archrow(g,x,-.589,.109,3,.408,.315,.115)
    clipped(g,x,-.435,.636,1.415,.485,.080,'limestone',.033)
    # Double scrolls in the balcony rail tie into iron posts and a broad handrail.
    for dx in (-.645,.645):
        g.stick((x+dx,-.656,.713),(x+dx,-.656,.984),.042,'iron')
        g.stick((x+dx,-.656,.953),(x+dx,-.243,.953),.027,'iron')
    g.stick((x-.655,-.656,.969),(x+.655,-.656,.969),.029,'iron')
    g.stick((x-.655,-.656,.755),(x+.655,-.656,.755),.021,'iron')
    for i in range(7):
        cx=x+(i-3)*.180
        for side in (-1,1):
            tube(g,[(cx+side*u,-.657,z) for u,z in ((0,.759),(.060,.806),(.076,.858),
                 (.061,.906),(.028,.924),(.015,.897),(.031,.878))],.008,'iron',4)
    for xx in (-.37,.26):
        window=Joinery()
        arched_light(window,.196,.361)
        place(g,window,xx,-.239,.769)
    window=Joinery()
    arched_light(window,.21,.333)
    place(g,window,.554,.19,.754,pi/2)
    doorway(g,-.087,-.241,.20,.304,.459)
    banner(g,.42,-.664,.731,.174,.217)
    vase(g,.773,-.539,.091,.099,.185,'tile')
    vase(g,.797,-.302,.091,.068,.147,'enamel')


def meso(g):
    clearing(g,5.91,'soil','basalt')
    x,y=-.033,.208
    for z,w,d,h in ((.087,1.53,1.27,.16),(.245,1.39,1.13,.152)):
        square_rings(g,x,y,z,w,d,h,.052,'basalt')
        for side in (-1,1):
            for j in range(7):
                dx=(j-3)*w/7.8
                g.box(x+dx,y+side*(d/2-.018),z+.047,w/8.3,.054,.069,
                      'sand' if (j+side)%3 else 'stone')
        clipped(g,x,y,z+h-.014,w-.026,d-.023,.035,'limestone',.041)
    g.box(x,y,.407,1.13,.94,.523,'adobe')
    g.box(x,y,.803,1.202,.979,.123,'jade')
    for s in (-1,1):
        yy=y+s*.496
        for j in range(9):
            cx=x+(j-4)*.121
            g.front([(cx-.052,.866),(cx,.912),(cx+.052,.866),(cx,.820)],
                    yy-.008,.016,'cinnabar' if j%2 else 'sand_light')
    g.box(x,y-.479,.41,.295,.039,.365,'coffee')
    for s in (-1,1):
        g.bevel_box(x+s*.205,y-.481,.401,.101,.099,.389,'jade',.012)
        for j in range(3):
            g.box(x+s*.205,y-.537,.431+j*.105,.067,.019,.028,'gold')
    stair(g,x,-.866,.09,.533,5,.115,.064)
    for s in (-1,1):
        yy=y+s*.470
        g.front([(x-.565,.922),(x+.565,.922),(x,1.414)],yy-.018,.036,'rush')
        for j in range(-3,4):
            xx=x+j*.134
            g.stick((xx,yy+s*.022,.925),(xx,yy+s*.022,1.411-abs(j)*.116),
                    .027,'wheat',n=5)
    reed_roof(g,x,y,.924)
    banner(g,.41,y-.504,.805,.172,.213)
    fire(g,.644,-.596,.091,.093)
    for xx,yy,r in ((-.69,-.57,.098),(-.76,-.38,.071)):
        vase(g,xx,yy,.090,r,r*1.77,'tile')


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
    for name,recipe in selected_assets(MODELS.items(),only):
        reset_scene()
        g=CourtMesh()
        recipe(g)
        g.remove_buried_faces()
        pigments=paintbox() | palette(DYES)
        obj=g.object(name,pigments,ao=True)
        warm={}
        for pigment,rgb in (('lamp_silk',(.98,.21,.068,1)),('flame',(1,.40,.055,1))):
            if pigment in g.materials:
                warm[pigment]=make_pbr_material('MAT_'+pigment.upper(),rgb,roughness=.57,
                    emission_color=rgb,emission_strength=1.5)
        finish_pbr(obj,(PROFILES[m] for m in g.materials),emissive_materials=warm)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)


if __name__=='__main__':
    build(*generator_args())
