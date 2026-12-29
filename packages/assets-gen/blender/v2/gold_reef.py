"""Slate cut by quartz and native gold. The small upland traces are not mines."""

import bmesh
from mathutils import Vector
import numpy as np

from nature_ore import Strata, clamp, mix, outcrop
from stone_quarry import PLATE, SPALL, TOOTH, WEDGE, Quarry


STRIKE = (.33, .874, .425)


def fault(x, y, z, rock, rich):
    crackle = .083*rock.grain + .025*rock.dust
    origin = STRIKE[0]*x + STRIKE[1]*y + STRIKE[2]*z - (.105 if rich else .119)
    offset = .069*rock.field(5, 5) + .032*rock.field(12, 16) + .126*crackle
    return origin + offset, offset, crackle


def incise(data, rich):
    """Carve the quartz lip into the rock instead of adding gold pyramids."""
    edit = bmesh.new()
    edit.from_mesh(data)
    normal = Vector(STRIKE)
    try:
        for reach in (-.113, -.046, .018, .081):
            point = normal * (((.105 if rich else .119) + reach)/normal.length_squared)
            bmesh.ops.bisect_plane(edit, geom=[*edit.verts, *edit.edges, *edit.faces],
                                   plane_co=point, plane_no=normal, dist=.001)
        edit.normal_update()
        verts = [v for v in edit.verts if v.co.z > .085]
        x, y, z = np.array([v.co[:] for v in verts]).T
        rock = Strata(x, y, z, 1133 if rich else 701)
        d, _, _ = fault(x, y, z, rock, rich)
        rim = np.exp(-np.square((np.abs(d)-.082)/.036))
        trough = np.exp(-np.square(d/.063))
        # The harder quartz has resisted erosion in the ledge's crest.
        inclusion = (.027*clamp(.34+1.52*rock.field(18,11)))*trough
        slip = (.014*rim - .048*trough + inclusion) * clamp(.92 + .52*rock.cloud)
        lengths = [min(e.calc_length() for e in v.link_edges) for v in verts]
        for v, delta, length in zip(verts, slip, lengths, strict=True):
            v.co += v.normal*float(np.clip(delta, -.37*length, .37*length))
        edit.to_mesh(data)
    finally:
        edit.free()
    data.update()


def lode(x, y, z, rich, trace):
    rock = Strata(x, y, z, 1133 if rich else 701)
    cloud, grit, mica = rock.cloud, rock.dust, rock.freckle
    # A tilted shear cuts through the stock, not through its UV charts.
    # Rock on both banks records the same narrow vein. A second, shallower
    # shear rejoins it on the lip where the lower block has slipped.
    d, offset, crackle = fault(x, y, z, rock, rich)
    fork = .612*x - .31*y + .695*z - .274 + .76*offset + .036*cloud
    stringer = .475*z + .178*x - .373*y - .12 - .51*offset + .036*rock.grain
    aperture = clamp(.41 + .894*rock.field(9, 6) + .12*grit + .25*rock.grain)
    broken = clamp(.59 + .915*rock.field(6, 7) + .69*crackle)
    width = (.019 if rich else .016) + (.073 if rich else .065)*aperture
    if trace:
        # Minor veins on a scenic outcrop should not offer a second target.
        width *= .328
    opposing = -.526*x + .579*y + .40*z + .067 + .72*offset
    distance = np.minimum(np.abs(d)-width, np.abs(fork)-width*(.289+.59*broken))
    if rich:
        distance = np.minimum(distance, np.abs(opposing)-width*(.5+aperture*.47))
    hair = np.exp(-np.square(stringer/(.008+.014*aperture)))
    crystal = clamp(.61 - distance*109. + .657*grit + .793*rock.grain + .64*mica)
    halo = clamp(.927 - distance*20. + .51*rock.grain + .282*mica)
    # The metal pinches out in one shear, then breaks through the quartz
    # skin in heavier pods alongside it. Keep both cuts in the same frame.
    oxide = rock.field(18, 11)
    spots = clamp((.745*rock.grain + .337*grit + .248*mica-.15)*4.) * halo
    exposed = clamp(.649 + .668*broken + .31*grit + .17*mica + .961*oxide)
    metal = crystal*exposed + .912*spots + .951*hair*broken
    metal = clamp(metal) * clamp((z-.021)*10.+.16*cloud)
    if trace:
        metal *= .706
    # The smoky foot oxidises to a reddish rim before the quartz turns pale.
    milky = clamp(halo*(.684 + .344*grit + .195*aperture) + .437*hair)
    stain = np.exp(-np.square((distance-.031)/.068)) * clamp(.41+.445*cloud+.515*rock.grain)
    parallel = rock.seam(rock.warp, .143, .0087) * clamp(.824-.452*rock.grain)
    split = rock.seam(.712*rock.v+.534*rock.s+.202*rock.warp + .22*offset, .26, .0073)
    bevel = rock.seam(rock.warp-.015, .143, .0064) * clamp(.49-.645*cloud)
    slate = rock.field(11, 22)
    fissure = clamp(.812*parallel+.937*split*(.69+.244*slate))
    tone = 1. + .126*cloud + .149*slate + .176*rock.grain + .128*grit + .092*mica - .701*fissure + .31*bevel
    core = mix((.196,.236,.296), (.405,.438,.473), clamp(.53 + .685*cloud + .259*slate))
    if trace:
        core = mix(core, (.662,.513,.392), .654+.372*cloud)
    core = mix(core, (.547,.316,.146), .872*stain)
    core = mix(core, (.838,.812,.715), milky*.837) * tone[:, None]
    # Pinches and scabbed edges weather to ochre rather than vivid yellow.
    polish = clamp(.613 + .548*aperture + .354*slate + .431*grit + .341*mica - .589*fissure)
    nugget = mix((.531,.256,.051), (1.,.788,.289), polish)
    nugget *= (1. + .105*grit + .149*mica)[:, None]
    footing = clamp((.166 - z)*4.7 + .201*cloud)
    pigment = mix(mix(core, nugget, metal), (.303,.242,.194), footing*.68)
    rough = .797 - .391*metal - .111*milky + .096*slate + .133*grit + .077*mica
    shine = metal * (.346 + .317*polish)
    relief = .084*mica + .117*grit + .157*rock.grain + .126*slate - .54*fissure
    relief += (.25+.186*oxide)*metal + .129*milky - .241*stain + .132*bevel
    return pigment, np.clip(rough, .265, .977), shine, relief


def scarp(reef):
    # Three displaced ledges exposing both a high leaf of gold and its
    # continuation across a steep shoulder facing the mining approach.
    reef.slab(PLATE, (-.055,.018,0.), (.751,.573,.283), -.08, (-.11,.214), split=.482)
    reef.slab(TOOTH, (-.238,.142,.045), (.472,.363,.661), -.402, (-.305,.416),
              lean=(-.253,.227), split=.487)
    reef.slab(PLATE, (-.247,.105,.608), (.459,.325,.189), -.38, (-.365,.463),
              lean=(-.093,.092), inclined=True)
    reef.slab(SPALL, (.174,.219,.091), (.323,.298,.497), -.62, (-.229,.15),
              lean=(.058,.214), split=.371)
    reef.slab(WEDGE, (.383,-.087,.034), (.284,.279,.535), .292, (-.409,.394),
              lean=(.174,-.06))
    reef.slab(PLATE, (.019,-.246,.004), (.436,.297,.417), -.335, (-.338,.447),
              lean=(-.324,.204), split=.577)
    reef.slab(TOOTH, (-.265,-.295,.218), (.33,.159,.12), -.306, (-.28,.396),
              lean=(.15,-.04), inclined=True)
    reef.slab(SPALL, (-.612,-.066,.014), (.19,.309,.347), -.445, (.277,.234),
              lean=(-.14,-.12))
    reef.slab(PLATE, (-.146,.40,.03), (.39,.235,.516), -.431, (-.361,-.183),
              lean=(-.326,.142))
    reef.slab(WEDGE, (.427,.284,.007), (.262,.252,.322), .167, (-.064,.317))
    reef.slab(TOOTH, (.321,-.401,.009), (.357,.163,.241), -.144, (-.248,.457))
    reef.slab(SPALL, (-.281,-.428,.003), (.246,.179,.157), -.46, (-.032,.423))


def shear(reef):
    # A broken arch; the high fork leans away from the exposed central pocket.
    reef.slab(PLATE, (-.063,.034,.0), (.731,.602,.319), -.17, (-.132,.147), split=.611)
    reef.slab(PLATE, (-.314,.086,.096), (.323,.367,.748), -.242, (.332,.189),
              lean=(-.384,.21), split=.371)
    reef.slab(SPALL, (-.409,.133,.749), (.331,.249,.191), -.34, (.487,.226), inclined=True)
    reef.slab(WEDGE, (.254,.237,.126), (.386,.263,.646), .413, (.32,.24),
              lean=(.313,-.186), split=.532)
    reef.slab(TOOTH, (.117,-.29,.045), (.389,.224,.524), .057, (.35,.31),
              lean=(-.041,-.016), split=.461)
    reef.slab(PLATE, (.168,-.252,.538), (.336,.236,.123), .079, (.412,.324), inclined=True)
    reef.slab(WEDGE, (-.316,-.219,.043), (.247,.279,.336), -.038, (.326,.368), lean=(.34,-.272))
    reef.slab(SPALL, (.544,-.022,.057), (.212,.248,.423), .21, (-.116,.267), split=.425)
    reef.slab(PLATE, (-.102,.438,.0), (.478,.207,.418), .38, (.141,.043))
    reef.slab(WEDGE, (-.62,-.185,.014), (.206,.29,.485), -.49, (.226,.401))
    reef.slab(TOOTH, (-.481,.401,.0), (.264,.184,.41), .286, (.144,-.39))
    reef.slab(SPALL, (.096,-.465,.017), (.26,.152,.259), -.086, (.348,.142))


def gold_deposit(rich=False):
    reef = Quarry(1889 if rich else 1723)
    (shear if rich else scarp)(reef)
    # Descending fans of scree, dislodged beneath the two main breaks.
    reef.slab(SPALL, (.609,-.278,0.), (.233,.153,.174), -.37, (-.38,.331), fine=True)
    reef.slab(WEDGE, (-.57,-.345,0.), (.17,.113,.216), -.608, (.339,.253), fine=True)
    reef.slab(TOOTH, (.653,.218,0.), (.206,.199,.161), .182, (-.14,.169), fine=True)
    reef.debris([(-.661,-.393,.217,5), (.197,-.564,.129,3), (.642,-.411,-.63,5),
                 (.545,.397,.61,3), (-.381,.59,-.37,3),(-.796,.236,1.18,3)])
    return outcrop("Native gold in forked quartz" if rich else "Native gold in greywacke",
                   reef, lambda x,y,z: lode(x,y,z,rich,False), 768, lambda data: incise(data, rich))


def upland_vein(variant):
    ledge = Quarry(2447+139*variant, compact=True)
    height = (.64,.911,.762)[variant]
    direction = (-.191,.526,-.577)[variant]
    width = (.64,.471,.561)[variant]
    ledge.slab((PLATE,WEDGE,TOOTH)[variant], (-.111,.035,.0), (width,.448,height*.88),
               direction, (.127,.248), split=.45, lean=(.16,-.133))
    ledge.slab(WEDGE, ((.08,-.14,.017)[variant],.1,height*.622), (width*.81,.35,height*.27),
               direction+.16, (-.271 if variant == 1 else .131,.233),
               inclined=True, lean=(-.161,.034))
    ledge.slab(SPALL, (.414,-.187,.0), (.309,.272,height*(.491,.539,.693)[variant]),
               direction-.23, (.217,.35), split=.522, lean=(-.161,.026))
    ledge.slab(WEDGE, (-.488,-.148,.002), (.24,.184,.311), direction+.29, (.412,.291), fine=True)
    ledge.slab(SPALL, (-.101,.38,.007), (.315,.177,.231), direction-.181, (.197,-.132), fine=True)
    ledge.debris([(-.668,-.312,-.358,2),(.295,-.467,.228,2),(.681,.214,.15,2)])
    return outcrop("Minor quartz stringers in ferruginous rock", ledge,
                   lambda x,y,z: lode(x,y,z,False,True), 384)
