"""A scale house at a crossroads. No team dye: this is a neutral destination.

An octagonal roof reads above the forest, the striped hood faces the cart
road. The weight arm and both trays share the same single dry-material atlas.
"""
from math import sin, cos, pi
from ford_dwellings import tiles
from ford_granary_goods import lathe, sack
from ford_spur_wood import pier, bow


def perimeter(w, d, clip, h):
    return [(x, y + .202, h) for x, y in (
        (-w+clip, -d), (w-clip, -d), (w, -d+clip), (w, d-clip),
        (w-clip, d), (-w+clip, d), (-w, d-clip), (-w, -d+clip))]


def canopy(k):
    # Two courses at the eaves break up a very small roof. The lantern
    # remains a landmark from the opposite bank even if the counter is hidden.
    rings = [perimeter(*profile) for profile in (
        (.948, .736, .19, 1.020), (.841, .654, .175, 1.065),
        (.596, .471, .127, 1.155), (.32, .254, .10, 1.352))]
    for n, (below, above) in enumerate(zip(rings, rings[1:])):
        for i in range(8):
            tiles(k, [below[i-1], below[i], above[i], above[i-1]],
                  'copper' if n else 'moss_tile', .032)
            k.beam(below[i], above[i], .031, .039, 'cut')
            if n == 0:
                k.beam(below[i-1], below[i], .063, .057, 'oak')
                k.beam(below[i-1], below[i], .067, .021, 'honey')
    for z, w, d, dye in ((1.357, .661, .514, 'gold'), (1.39, .613, .476, 'tar'),
                         (1.548, .596, .427, 'cut')):
        k.box((0, .202, z), (w, d, .043), dye)
    for x in (-.241, .241):
        for y in (.019, .385):
            k.box((x, y, 1.453), (.047, .052, .185), 'oak')
    lathe(k, 0, .202, 1.36, [(.018, .117, None), (.041, .12, 'gold'),
                            (.088, .075, 'honey'), (.155, .056, 'gold')], 8)
    cap = perimeter(.358, .286, .101, 1.556)
    for i, p in enumerate(cap):
        tiles(k, [cap[i-1], p, (0., .202, 1.752)], 'umber_tile', .033)
        if i % 2:
            k.beam(p, (0., .202, 1.752), .027, .027, 'cut')
    lathe(k, 0, .202, 1.711, [(0, .047, None), (.075, .057, 'gold'),
                             (.094, .037, 'honey'), (.181, .009, 'gold')], 7)


def sunshade(k):
    def point(i, t, fold=0.):
        return (-.774 + i*.172, -.396-.442*t,
                .946-.251*t-.093*sin(t*pi)+.007*cos(i*1.79)-fold)
    for i in range(9):
        cloth = 'linen' if i%2 else 'straw'
        for a, b in ((0., .31), (.31, .61), (.61, 1.)):
            tiles(k, [point(i, a), point(i+1, a), point(i+1, b), point(i, b)], cloth, .012)
        edge = [point(i, 1.), point(i, 1., .047), point(i+.47, 1., .08),
                point(i+1, 1., .043), point(i+1, 1.)]
        k.panel(edge, cloth)
        k.panel(edge[::-1], cloth)
    k.box((0, -.815, .667), (1.67, .037, .043), 'cut')
    for side in (-1, 1):
        x = .731*side
        k.beam((x,-.803,.07), (x,-.807,.689), .034, .034, 'oak')
        k.beam((x,-.806,.588), (x,-.41,.791), .035, .037, 'cut')


def balance(k):
    # The counter also closes the arch: no route through this solid lot.
    k.box((-.081, -.522, .203), (.91, .293, .26), 'oak')
    k.box((-.081, -.522, .345), (1.02, .327, .049), 'cut')
    for i in range(8):
        k.box((-.47+i*.112, -.674, .201), (.101, .023, .204), 'cut' if i%3 else 'oak')
    k.box((-.1, -.592, .521), (.034, .035, .342), 'gold')
    k.beam((-.389,-.592,.606), (.189,-.592,.66), .024, .024, 'honey')
    for x, h in ((-.37, .608), (.17, .66)):
        for side in (-1, 1):
            k.beam((x,-.59,h), (x+side*.074,-.59,h-.153), .01, .012, 'gold')
        lathe(k, x, -.59, h-.197, [(0,.018,None),(.037,.093,'gold'),(.05,.094,'honey')], 7)
    for x,y,tint in ((.644,-.546,'reed'), (-.592,-.58,'linen'),(.45,-.738,'madder')):
        sack(k,x,y,.072,.129,.335,tint)


def build(k):
    # Clipped foundation and a weathered loading sill, within two tiles.
    foot = [(-.977,-.764,0.),(-.811,-.978,0.),(.636,-.978,0.),(.969,-.739,0.),
            (.969,.671,0.),(.736,.935,0.),(-.728,.935,0.),(-.977,.693,0.)]
    k.extrude(foot, (0,0,.069), 'sill')
    for i in range(5):
        k.box((-.56+.266*i,-.897,.075), (.261,.147,.04), 'quarry' if i%2 else 'fossil')
    k.box((0,.727,.546), (1.45,.127,.95), 'lime')
    k.box((0,.729,.192), (1.547,.167,.26), 'stone')
    for y in (-.306,.703):
        k.box((0,y,.953), (1.704,.157,.13), 'oak')
        k.box((0,y,.884), (1.744,.175,.04), 'cut')
        for x in (-.736,0.,.736):
            pier(k,x,y,.068,.19,.206,.181,'sill')
            pier(k,x,y,.258,.587,.149,.133,'quarry')
            pier(k,x,y,.829,.057,.181,.207,'fossil')
        if y<0:
            for i in (-1,1):
                bow(k,(min(i,0)*.736,y,.56),(max(i,0)*.736,y,.56),
                    .288,.093,.172,trim='cut',steps=7)
    for side in (-1,1):
        x=.738*side
        k.box((x,.214,.195), (.169,1.052,.259), 'quarry')
        k.box((x,.214,.348), (.204,1.005,.059), 'fossil')
        k.box((x,.214,.953), (.123,1.001,.124), 'oak')
        bow(k,(x,-.304,.537),(x,.703,.537),.331,.086,.143,steps=7)
        for i in range(3):
            sack(k,x*.853,.003+i*.204,.368,.109,.241+.054*(i%2),('reed','linen','clay')[i])
    for x in (-.355,.355):
        k.box((x,.814,.534), (.570,.054,.404), 'oak')
        for i in range(4):
            k.box((x-.205+i*.137,.852,.527), (.115,.038,.322), 'cut')
        k.beam((x-.238,.882,.392),(x+.238,.882,.661), .057,.04,'oak')
    canopy(k)
    sunshade(k)
    balance(k)
