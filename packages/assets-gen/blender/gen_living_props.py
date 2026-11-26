"""Six static map and villager props. Dimensions are in game tiles."""

from math import cos, sin, tau
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from building_craft import Joinery, palette
from common_utils import normalize_and_export_glb, reset_scene
from generator_cli import generator_args, selected_assets


PIGMENTS = {
    'bark': '6c4835', 'ridge': '956442', 'cambium': 'e7bd79', 'ring': 'ad7347',
    'heart': 'd5a165', 'fresh': 'efce92', 'rope': 'cfac77', 'hemp': '96704a',
    'willow': 'a7713e', 'wicker': 'c29051', 'weft': 'd9ad69', 'hide': '8f583c',
    'fold': 'af7650', 'ore': 'c68c31', 'gold': 'f2c757', 'glint': 'ffe3a0',
    'shale': '777b80', 'granite': 'aaa9a4', 'chalk': 'd1cab9',
    'berry': 'ae3943', 'rose': 'd7594a', 'leaf': '70854d',
}


def oval(x, y, z, rx, ry, sides, angle=0):
    return [(x + rx*cos(angle+i*tau/sides), y + ry*sin(angle+i*tau/sides), z)
            for i in range(sides)]


def band(g, lower, upper, pigment):
    """Only the exposed surface of a lashing or painted band."""
    n = len(lower)
    g.solid(lower + upper, [(i, (i+1)%n, n+(i+1)%n, n+i) for i in range(n)], pigment)


def stump(g):
    n = 12
    angles = [tau*i/n + .048*sin(3*i) for i in range(n)]
    bark = ['bark', 'wood', 'ridge', 'wood', 'oak', 'bark'] * 2

    def cut(x, y):
        # A lower, angled axe facet breaks the edge nearest the viewer.
        return .385 + .12*x + .045*y - .52*max(0, -.042-y)

    rings = []
    for radius, z in ((.275, 0), (.238, .095), (.219, .22), (.224, None)):
        loop = []
        for i, a in enumerate(angles):
            r = radius*(1 + .08*sin(2*i+1))
            if z == 0:
                r += .07*(i%3 == 0)
            x, y = r*cos(a), r*sin(a)
            loop.append((x, y, cut(x, y) if z is None else z))
        rings.append(loop)
    # Inset the end grain towards an off-centre pith, following the same axe facet.
    rim = rings[-1]
    grain = ['cambium', 'fresh', 'ring', 'heart', 'ring', 'cambium', 'ring']
    for scale in (.92, .77, .72, .53, .47, .22, .16):
        loop = []
        for x, y, _ in rim:
            x, y = x*scale+.037*(1-scale), y*scale+.018*(1-scale)
            loop.append((x, y, cut(x, y)))
        rings.append(loop)
    g.rings(rings, ['bark'] + bark*3 + [p for p in grain for _ in angles] + ['heart'])
    # Buttress roots taper into the earth, with a raised ridge on each shoulder.
    for i, a in enumerate((.16, 1.29, 2.41, 3.56, 4.68, 5.72)):
        def root(length, side, z):
            return (length*cos(a)-side*sin(a), length*sin(a)+side*cos(a), z)
        tip = .39 + .045*sin(i*1.4)
        g.solid([root(.17,-.063,.012), root(.17,.065,.012), root(.183,0,.212),
                 root(.31,.002,.067), root(tip,.026,.007), root(tip+.012,-.021,.004)],
                [(0,2,3),(2,1,3),(1,4,3),(3,4,5),(3,5,0),(0,5,4,1),(0,1,2)],
                ['ridge','wood','bark','oak','wood','bark','wood'])
    for a, reach in ((-.87,.195), (2.7,.205)):
        points = [(r*cos(a)-w*sin(a), r*sin(a)+w*cos(a)) for r,w in
                  ((.077,0),(.139,-.006),(reach,-.003),(.141,.009))]
        g.solid([(x,y,cut(x,y)+.002) for x,y in points], [(0,1,3),(1,2,3)], 'bark')
    for x,y,a in ((.26,-.25,.40),(.13,-.35,-.55),(-.29,.23,.66),(.34,-.16,1.50)):
        g.solid([(x-.058*cos(a),y-.058*sin(a),.002),(x-.022*sin(a),y+.022*cos(a),.005),
                 (x+.056*cos(a),y+.056*sin(a),.017),(x+.014*sin(a),y-.014*cos(a),.031)],
                [(0,1,3),(1,2,3),(0,3,2),(0,2,1)], ['heart','fresh','cambium','wood'])


def scaffold(g):
    for i, (x,y) in enumerate(((-.79,-.79),(.79,-.79),(.79,.79),(-.79,.79))):
        height = (1.53, 1.60, 1.55, 1.57)[i]
        g.rings([oval(x,y,z,r,r,7,.16*i) for z,r in ((0,.059),(.15,.068),(height,.053))],
                ['wood'] + ['wood','ridge','oak','ridge','sap','oak','wood']*2 + ['cambium'])
        for z in (.91, 1.385):
            band(g, oval(x,y,z,.066,.066,7), oval(x,y,z+.032,.067,.067,7), 'rope')

    for side in range(4):
        def point(along, out, z):
            x, y = ((along,-out), (out,along), (-along,out), (-out,-along))[side]
            return (x, y, z)

        g.stick(point(-.84,.765,.858),point(.84,.765,.858),.082,'wood')
        for direction, out, pigment in ((1,.794,'oak'),(-1,.756,'ridge')):
            g.stick(point(-direction*.785,out,.14),point(direction*.785,out,.87),
                    .058,pigment,end_width=.048)
        # Mitred planks form a continuous gallery around an empty building footprint.
        for lane, (inner,outer) in enumerate(((.64,.757),(.768,.898))):
            corners = [point(-inner+.009,inner,.90),point(inner-.009,inner,.90),
                       point(outer-.009,outer,.90),point(-outer+.009,outer,.90)]
            g.horizontal([(x,y) for x,y,_ in corners], .90, .044,
                         ['oak','sap','oak','ridge'][(side+lane)%4])
        if side != 0:  # Leave the ladder landing open.
            g.stick(point(-.79,.797,1.397),point(.79,.797,1.397),.052,'oak',n=5)
    for x in (-.48,-.24):
        g.stick((x,-.896,.01),(x,-.704,1.09),.042,'ridge')
    for i in range(5):
        z = .15 + .174*i
        y = -.896 + .192*z/1.09
        g.stick((-.493,y,z),(-.224,y,z+.006),.034,'sap')


def bundle_strap(g, x, outline, width):
    band(g, [(x-width/2,y,z) for y,z in outline],
         [(x+width/2,y,z) for y,z in outline], 'rope')


def carry_wood(g):
    for i, (y,z,left,right,r) in enumerate(((-.05,.055,-.21,.19,.054),(.05,.052,-.20,.21,.052),
                                             (.001,.137,-.183,.188,.054))):
        loops = []
        for x, radius in ((left-.001,r*.70),(left,r),(right,r*.96),(right+.001,r*.68)):
            loops.append([(x,y+radius*cos(j*tau/7+i*.27),z+radius*sin(j*tau/7+i*.27)) for j in range(7)])
        g.rings(loops, ['heart']+['cambium']*7+['ridge','wood','oak','bark','wood','oak','ridge']+
                ['cambium']*7+['heart'])
    outline = [(-.052,.003),(.054,.003),(.104,.037),(.101,.073),(.044,.168),
               (.013,.190),(-.019,.191),(-.055,.161),(-.105,.072),(-.104,.035)]
    for x in (-.107,.102):
        bundle_strap(g,x,outline,.019)
    g.stick((.102,-.078,.126),(.126,-.085,.112),.022,'hemp',end_width=.013,n=4)


def nugget(g, x, y, z, r, angle):
    base = oval(x,y,z,r,r*.81,5,angle)
    crown = oval(x+r*.13,y,z+r*.70,r*.66,r*.56,5,angle+.22)
    g.rings([base,crown], ['ore','ore','brass','gold','ore','brass','glint'])


def carry_gold(g):
    n = 9
    rows = [oval(0,0,z,r,r*.84,n,angle) for z,r,angle in
            ((0,.097,0),(.061,.162,.06),(.137,.17,0),(.198,.086,.16),(.22,.103,.08))]
    pleats = ['hide','fold','wood','hide','ridge','fold','hide','wood','fold']
    g.rings(rows, ['wood'] + pleats*4 + ['dark'])
    band(g, oval(0,0,.189,.098,.084,n,.16), oval(0,0,.202,.097,.082,n,.16), 'rope')
    for a,b in (((.06,-.069,.197),(.096,-.115,.145)),((.067,-.069,.194),(.125,-.080,.156))):
        g.stick(a,b,.015,'rope',end_width=.009,n=4)
    for x,y,z,r,a in ((-.046,-.025,.202,.05,.12),(.039,-.025,.207,.051,1.6),
                      (.011,.029,.214,.049,.82),(-.023,.004,.238,.037,.35)):
        nugget(g,x,y,z,r,a)


def carry_stone(g):
    outline = [(-.88,-.76),(-.46,-1),(.70,-.90),(1,-.34),(.88,.75),(.21,1),(-.91,.71)]
    for x,y,z,w,d,h,a in ((-.061,-.013,0,.111,.116,.101,.13),(.091,.004,.005,.093,.117,.103,-.23),
                           (.001,.005,.099,.132,.085,.093,-.08)):
        loops = []
        for scale, height in ((.81,0),(1,.22),(.91,.88),(.74,1)):
            loops.append([(x+scale*(u*w*cos(a)-v*d*sin(a)), y+scale*(u*w*sin(a)+v*d*cos(a)),
                           z+h*height) for u,v in outline])
        g.rings(loops, ['shale']+['shale']*7+['granite','shale','granite','stone','granite','shale','stone']+
                ['chalk','granite','chalk','chalk','stone','granite','chalk']+['chalk'])
    strap = [(-.084,.002),(.086,.002),(.114,.035),(.115,.083),(.079,.172),(.062,.193),
             (-.056,.193),(-.087,.166),(-.126,.078),(-.125,.035)]
    for x in (-.076,.082):
        bundle_strap(g,x,strap,.019)


def carry_food(g):
    n = 9
    rows = [oval(0,0,z,r,r*.78,n,.08) for z,r in
            ((0,.114),(.039,.155),(.071,.169),(.103,.179),(.135,.188),(.151,.19),(.151,.167))]
    colors = ['willow']
    for i in range(4):
        colors.extend(['wicker' if (i+j)%3 else 'willow' for j in range(n)])
    g.rings(rows, colors + ['weft']*n + ['wicker']*n + ['hide'])
    band(g,oval(0,0,.079,.174,.136,n,.08),oval(0,0,.090,.178,.139,n,.08),'weft')
    # Golden heads lean out on one side, red fruit shows above the opposite rim.
    for x,y,h in ((-.10,.028,.230),(-.035,.062,.263),(.037,.077,.239)):
        g.stick((x+.021,y-.024,.148),(x,y,h-.045),.013,'rush',n=3)
        # Three paired spikelets share a stem, with a pale ridge down each kernel.
        for row in range(3):
            for side in (-1,1):
                base = (x-.004*row,y,h-.053+.019*row)
                tip = (base[0]+side*(.022-.003*row),y+.009,base[2]+.036)
                g.solid([base,(base[0]+side*.014,y-.009,base[2]+.012),tip,
                         (base[0]+side*.004,y+.004,base[2]+.019)],
                        [(0,1,2),(0,2,3)],['wheat','linen' if side==1 else 'straw'])
    for i,(x,y) in enumerate(((-.085,-.034),(-.026,-.069),(.046,-.067),(.102,-.031),(.026,-.018))):
        z = .179 + .012*(i%2)
        equator = oval(x,y,z,.039,.034,4,.3+i)
        g.solid([(x,y,z-.031),*equator,(x+.006,y,z+.037)],
                [(0,1,2),(0,2,3),(0,3,4),(0,4,1),(1,2,5),(2,3,5),(3,4,5),(4,1,5)],
                ['berry']*4+['rose','berry','rose','berry'])


if __name__ == '__main__':
    directory, only = generator_args()
    recipes = [('prop_tree_stump',stump,350), ('prop_scaffold_frame',scaffold,650),
               ('prop_carry_wood',carry_wood,220), ('prop_carry_gold',carry_gold,220),
               ('prop_carry_stone',carry_stone,220), ('prop_carry_food',carry_food,260)]
    for name, sculpt, limit in selected_assets(recipes, only):
        reset_scene()
        geometry = Joinery()
        sculpt(geometry)
        triangles = sum(len(face)-2 for face in geometry.faces)
        if triangles > limit:
            raise ValueError(f'{name}: {triangles} triangles exceeds {limit}')
        geometry.object(name, palette(PIGMENTS), ao=True)
        normalize_and_export_glb(str(directory / (name + '.glb')))
