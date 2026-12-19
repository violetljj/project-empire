"""One-metre timber curtains. X is the wall run and -Y the field side.

The two cut ends of every unit meet at ±.500, including next to a gate.
Only the shared .022 dirt course in publish.py occupies the full square.
No end flags: these stakes, and sometimes the gates, repeat several abreast.
"""
from math import sin
from typing import NamedTuple


class Stock(NamedTuple):
    # Unequal stave widths in millimetres, apex heights and wood treatments.
    widths: tuple
    heights: tuple
    wood: tuple
    rails: str
    clasp: str
    shoe: str


STOCK = {
    'west_europe': Stock((163,141,179,158,184,175), (1.137,1.09,1.21,1.138,1.176,1.115),
                         ('oak','oak','tar','oak'), 'cut','iron','stone'),
    'steppe_nomad': Stock((126,151,123,143,113,162,182), (1.065,1.12,1.083,1.157,1.06,1.137,1.098),
                          ('oak','cut','oak','oak'), 'tar','reed','tar'),
    'east_asia': Stock((144,123,161,146,151,119,156), (1.109,1.095,1.156,1.138,1.162,1.081,1.123),
                       ('oak','oak','tar','oak'), 'oxblood','tar','sill'),
    'desert_oasis': Stock((149,156,139,144,137,146,129), (1.079,1.136,1.102,1.073,1.124,1.097,1.117),
                          ('cut','oak','cut','cut'), 'oak','linen','sand'),
    'nordic_viking': Stock((184,163,172,142,184,155), (1.188,1.14,1.207,1.123,1.224,1.173),
                           ('tar','oak','oak','tar'), 'tar','iron','stone'),
    'meso_sun': Stock((129,119,133,127,124,129,118,121), (1.083,1.109,1.122,1.081,1.136,1.106,1.08,1.109),
                      ('oak','cut','oak','cut'), 'oxblood','reed','lime'),
    'byzantine_med': Stock((138,150,155,137,132,163,125), (1.114,1.14,1.099,1.159,1.096,1.141,1.103),
                           ('oak','tar','oak','oak'), 'oak','gold','brick'),
    'ironforge_guild': Stock((189,214,193,187,217), (1.178,1.129,1.189,1.143,1.202),
                             ('tar','oak','tar','oak'), 'oak','iron','sill'),
}


def stave(k, left, right, height, i, style, stock):
    """Split logs cut flat at the joints. The arrises keep a deep shadow
    between stakes even without gaps through the wall at eye height.
    """
    x, w = (left+right)/2, (right-left)/2
    d = .083+.009*sin(i*4.1)
    cy = .009*sin(i*7.37)
    squared = style in ('ironforge_guild','east_asia')
    cut = .174 if squared else .348+.065*sin(i*4.5+2.)
    ends = [(-1.,cut-1), (cut-1,-1.), (1-cut,-1.), (1.,cut-1),
            (1.,1-cut), (1-cut,1.), (cut-1,1.), (-1.,1-cut)]
    # At a free end trim the exposed cheeks back from the ledger tenons.
    # Their end grains can otherwise fight for the same strip of pixels.
    def cheek(a,b):
        if (a==-1. and left==-.5) or (a==1. and right==.5):
            return .046 if b>0 else -.046
        return cy+b*d
    low = [(x+a*w,cheek(a,b),.022) for a,b in ends]
    neck = max(.909, height-.184-.034*sin(7*i+1.))
    high = [(u,v,neck+.018*sin(3*i)*a+.013*b) for (a,b),(u,v,_) in zip(ends,low)]
    k.panel(low[::-1], 'tar')
    k.join(low,high,stock.wood[i % len(stock.wood)])
    # A flattened axe edge rather than a tidy cone or an infinitely sharp
    # point. Light sapwood is exposed at alternating pitches of the chop.
    tx = x+w*.279*sin(i*5.+.31)
    ty = cy+.022*sin(i*3.9)
    blunt = .416 if squared else .166+.096*sin(7*i+.31)
    top = [(tx+a*w*blunt,ty+b*.008,height-.006*b+.007*a*sin(i*9.)) for a,b in ends]
    for j,p in enumerate(high):
        shadow = j in (2,3,5,6) if i%2 else j in (1,3,4,7)
        m = 'oak' if shadow else 'cut'
        if style == 'ironforge_guild' and i%2==0:
            m = 'iron' if shadow else 'smoke'
        k.panel([high[j-1],p,top[j],top[j-1]],m)
    k.panel(top,'cut')


def wall(k, style, stock):
    left = -500
    for i,(width,h) in enumerate(zip(stock.widths,stock.heights)):
        stave(k,left*.001,(left+width)*.001,h,i,style,stock)
        left += width
    # Both ledgers run through the end posts; their ends butt against the
    # next ledger or the solid edge of the neighbouring gate jamb.
    for side in (-1,1):
        for z,thick in ((.274,.102), (.796,.117)):
            k.box((0.,side*.099,z),(1.,.081,thick),stock.rails)
        # Heel and angled strut on alternate sides, not a square stone slab.
        u=side*(.175 if style=='nordic_viking' else .221)
        k.beam((u,side*.315,.029),(u,side*.099,.779),.077,.076,'tar' if stock.rails=='oak' else 'oak')
        k.box((u,side*.314,.068),(.105,.127,.112),stock.shoe)
    for x in (-.327,.252):
        k.box((x,0.,.796),(.074,.299,.132),'team')
        k.box((x,0.,.274),(.051,.295,.116),stock.clasp)

    if style in ('steppe_nomad','desert_oasis','meso_sun'):
        for side in (-1,1):
            for u in (-.111,.101):
                for s in (-1,1):
                    k.beam((u+.045*s,side*.148,.732),(u-.045*s,side*.144,.862),
                           .019,.018,stock.clasp)
        if style=='meso_sun':
            k.box((0.,0.,.583),(.979,.213,.051),'turquoise')
        elif style=='desert_oasis':
            k.box((0.,0.,.637),(.982,.206,.039),'reed')
    elif style=='east_asia':
        k.box((0.,0.,.713),(.986,.221,.042),'tar')
        for x in (-.122,.117):
            k.box((x,0.,.789),(.042,.292,.059),'gold')
    elif style=='nordic_viking':
        for s in (-1,1):
            k.beam((-.401,.149*s,.318),(.359,.141*s,.748),.034,.066,'oak')
    elif style=='ironforge_guild':
        for x in (-.132,.159):
            k.box((x,0.,.787),(.106,.307,.194),'iron')
            k.box((x,0.,.796),(.052,.325,.048),'gold')
    else:
        for x in (-.107,.138):
            k.box((x,0.,.796),(.045,.301,.047),stock.clasp)
        if style=='byzantine_med':
            k.box((0.,0.,.707),(.987,.206,.056),'oxblood')


def build(k, style, role):
    stock = STOCK[style]
    if role=='palisade_wall':
        wall(k,style,stock)
    elif role=='palisade_gate':
        from picket_gates import portal
        portal(k,style,stock)
    else:
        raise ValueError(role)
