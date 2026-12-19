"""Frostwolf: an inverted hull on the stocks and a boar-headed gate ram."""
from math import cos, sin, tau

from bastion_standards import standard
from nordic_viking_keel import keel, shield
from siege_fittings import axle, carriage, stack, turn


def _boar(k,x,h):
    # A split oak trunk and forged socket with a bevel on the striking face.
    def face(y,r,v=0.):
        return [(x+r*cos(i*tau/8),y,h+v+r*sin(i*tau/8)) for i in range(8)]
    a = face(.542,.126)
    k.panel(a[::-1],'tar')
    for y,r,v,m in ((.423,.133,0.,'iron'),(.291,.119,0.,'oak'),(-.87,.137,0.,'cut'),
                    (-.89,.173,0.,'iron'),(-.954,.177,0.,'sill'),(-.984,.214,0.,'iron'),
                    (-1.117,.207,0.,'smoke'),(-1.291,.13,-.04,'iron'),
                    (-1.357,.14,-.045,'sill'),(-1.398,.109,-.045,'iron')):
        b = face(y,r,v)
        k.join(a,b,m)
        a=b
    k.panel(a,'tar')
    for s in (-1,1):
        # Folded ears, bright rivet eyes, tusks bent back above the nose.
        k.beam((x+s*.09,-1.069,h+.116),(x+s*.17,-.954,h+.229),.087,.061,'iron')
        axle(k,x+s*.172,-1.122,h+.04,.074,.045,'gold',6)
        k.beam((x+s*.081,-1.179,h-.148),(x+s*.19,-1.276,h-.135),.067,.061,'cut')
        k.beam((x+s*.177,-1.271,h-.141),(x+s*.197,-1.266,h-.022),.048,.043,'fossil')
        k.box((x+s*.059,-1.407,h-.032),(.051,.028,.069),'shade')


def _ram(k,x):
    bed=carriage(k,x,-.251,.993,1.018,.255,wood='tar',deck=False)
    _boar(k,x,bed+.279)
    for i,v in enumerate((-.707,-.204,.307)):
        for s in (-1,1):
            foot,knuckle = (x+s*.354,v,bed-.056),(x+s*.326,v,bed+.542)
            k.beam(foot,knuckle,.098,.074,'oak')
            k.beam(knuckle,(x,v,bed+.823),.093,.071,'cut')
            k.box((x+s*.331,v,bed+.533),(.122,.117,.097),'iron')
            if i!=1:
                k.beam((x+s*.039,v,bed+.78),(x+s*.141,v,bed+.223),.032,.031,'reed')
                k.beam((x+s*.14,v,bed+.235),(x,v,bed+.138),.039,.033,'tar')
        k.box((x,v,bed+.546),(.691,.076,.056),'oak')
    for s in (-1,1):
        k.box((x+s*.338,-.207,bed+.539),(.083,1.344,.067),'tar')
        k.beam((x+s*.346,-.703,bed-.02),(x+s*.348,-.178,bed+.503),
               .056,.066,'cut')
        # Half the hide-covered bonnet is still open for the sling fitter.
        k.extrude([(x,-.256,bed+.865),(x,-.256,bed+.798),
                   (x+s*.408,-.256,bed+.482),(x+s*.408,-.256,bed+.546)][::-s],
                  (0.,.687,0.),'loam')
        k.box((x+s*.39,.08,bed+.359),(.063,.655,.371),'oak')
        if s < 0:
            shield(k,x+s*.419,.084,bed+.372,.174,'team',west=True)
    k.box((x,-.208,bed+.815),(.091,1.298,.122),'tar')


def _loft(k):
    for s in (-1,1):
        x = -.04+s*1.081
        for v in (.353,1.179):
            k.box((x,v,.176),(.229,.241,.303),'stone')
            k.box((x,v,.929),(.151,.169,1.392),'tar')
            k.box((x,v,1.438),(.184,.203,.089),'iron')
            k.beam((x,v,1.014),(x-s*.453,v,1.604),.117,.104,'oak')
        k.box((x,.761,1.57),(.178,1.131,.142),'cut')
        k.box((x,.766,.726),(.092,.724,1.361),'oak')
        for h in (.353,1.183):
            k.box((x,.768,h),(.154,.897,.097),'tar')
    k.box((-.04,1.182,.273),(2.323,.171,.48),'stone')
    k.box((-.04,1.196,.996),(2.266,.108,1.147),'cut')
    for s in (-1,1):
        k.beam((-.04,1.266,.427),(-.04+s*1.096,1.266,1.471),.089,.112,'oak')
    for v in (.317,1.224):
        k.box((-.04,v,1.572),(2.439,.131,.133),'tar')
    keel(k,(-.04,.754,1.615),2.603,1.272,.449,.162,beast=.57,
         tail=True,courses=3,boards=7,grass=3,plain=True)
    for s in (-1,1):
        # The sculpted reed bands are pegged through to the king post.
        axle(k,-1.238,.754+s*.09,1.933,.133,.021,'oak',5)
    standard(k,'nordic_viking',(-1.321,.822,1.561),.516,.891,(0.,-1.))


def _turf(k):
    # Short side bay for shaving the timbers. Weight the sod down with a ridge log.
    for x in (.653,1.206):
        k.box((x,-.819,.556),(.122,.129,1.063),'tar')
        k.box((x,-.819,.125),(.178,.187,.192),'sill')
        k.beam((x,-.819,.711),(x,-.49,1.092),.078,.081,'oak')
        k.box((x,-.234,1.089),(.116,1.431,.137),'tar')
    k.box((.933,-.842,1.09),(.841,.141,.156),'cut')
    k.box((1.206,-.247,.493),(.082,1.077,.907),'oak')
    for s in (-1,1):
        k.extrude([(.935,-1.024,1.35),(.935,-1.024,1.461),
                   (.935+s*.465,-1.024,1.173),(.935+s*.465,-1.024,1.066)][::s],
                  (0.,1.335,0.),'turf')
        k.box((.935+s*.466,-.362,1.102),(.067,1.378,.127),'oak')
        k.beam((.935,-1.02,1.437),(.935+s*.46,-1.02,1.143),.064,.111,'cut')
    k.box((.935,-.368,1.448),(.116,1.434,.107),'oak')
    standard(k,'nordic_viking',(.96,-1.024,1.089),.426,.621)
    start=len(k.verts)
    shield(k,0.,0.,.689,.226,'madder',west=True)
    turn(k,start,1.241,-.504,tau*.5)
    for s in (-1,1):
        k.beam((.935,-.101,1.478),(.935+s*.469,-.101,1.159),.044,.058,'cut')
    stack(k,.85,-.249,1.023)


def build(k):
    _loft(k)
    _ram(k,-.248)
    _turf(k)
    stack(k,-1.125,-.418,1.469)
    shield(k,-1.12,.269,.908,.221,'team')
