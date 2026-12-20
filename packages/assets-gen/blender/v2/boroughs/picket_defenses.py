"""One-metre timber curtains. X is the wall run and -Y the field side.

The two cut ends of every unit meet at ±.500, including next to a gate.
Only the shared .022 dirt course in publish.py occupies the full square.
No end flags: these stakes, and sometimes the gates, repeat several abreast.
"""
from math import sin
from typing import NamedTuple

from picket_joinery import pin, timber
from picket_ties import binding, brace, footing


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
                         ('oak','oak','tar','oak'), 'oak','iron','stone'),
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
    """A split trunk driven into the soil with a roughly hewn axe point.

    Hold the two cuts true, even on a bowed stave. An offset growth ring
    leaves a broad cheek on one flank and short chopped facets on the other.
    """
    x, w = (left+right)/2, (right-left)/2
    d = .082+.011*sin(i*4.1)
    cy = .009*sin(i*7.37)
    squared = style in ('ironforge_guild','east_asia')
    cut = .174 if squared else .383+.089*sin(i*4.5+2.)
    crown = 1.04 if squared else 1.146
    ends = [(-1.,cut-1), (cut-1,-.959), (-.128,-crown), (1-cut,-.946),
            (1.,cut-1), (1.,1-cut), (1-cut,.955), (.124,crown), (cut-1,.964), (-1.,1-cut)]

    def level(z, swell, bend, lean=0.):
        ring=[]
        for j,(a,b) in enumerate(ends):
            if (a==-1. and left==-.5) or (a==1. and right==.5):
                y = .046 if b>0 else -.046
            else:
                y = cy+b*d*swell+bend
            u = x+a*w+.009*(1.-a*a)*sin(i*3.1+j+z)
            h = z+lean*(.022*sin(3*i+1.)*a+.031*b*sin(i+1.)+.014*sin(i*9.+j*1.3))
            ring.append((u,y,h))
        return ring
    low = level(.022,1.221,0.)
    root = level(.163+.035*sin(i*1.8),1.125,-.009*sin(i*3.),.52)
    shoulder = level(max(.955,height-.164-.043*sin(7*i+1.)),.976,.008*sin(i*5.),1.)
    k.panel(low[::-1], 'tar')
    k.join(low,root,'tar' if i%3 else 'oak')
    for j,p in enumerate(root):
        dark = j in (1,6) and i%3!=2
        m = stock.wood[i%len(stock.wood)]
        if dark:
            m = 'tar' if m=='oak' else 'oak'
        k.panel([root[j-1],p,shoulder[j],shoulder[j-1]],m)
    # A broken bevel with two facets catches a broader sheen than a pencil
    # point. The darker facets face inwards on alternate axe strokes.
    wedge = i%3==1
    tx = x+w*(.21 if wedge else .552)*sin(i*5.+.62)
    ty = cy+.033*sin(i*3.9)
    blunt = .625 if wedge else .403 if squared else .209+.077*sin(7*i+.31)
    pitch = .037*sin(i*3.7) if wedge else .011*sin(i*9.+.54)
    high = height-(.027 if wedge else 0.)
    top = [(tx+a*w*blunt,ty+b*.01,high-.005*b+a*pitch) for a,b in ends]
    shorn=[]
    for j,(p,q) in enumerate(zip(shoulder,top)):
        t = .435+.17*sin(1.48*j+2.*i)
        u,v,z = (a+(b-a)*t for a,b in zip(p,q))
        shorn.append((u+.21*(p[0]-u),v+.065*(p[1]-v),z))
    for j,p in enumerate(shorn):
        shadow = j in (1,2,6,7) if i%2 else j in (3,4,8,9)
        fresh = 'oak' if shadow else 'cut'
        bark = fresh if (i+j)%3==1 else 'oak'
        if style=='ironforge_guild' and i%2==0:
            fresh,bark = ('iron' if shadow else 'smoke'),'iron'
        k.panel([shoulder[j-1],shoulder[j],p,shorn[j-1]],bark)
        k.panel([shorn[j-1],p,top[j],top[j-1]],fresh)
    k.panel(top,'cut')


def wall(k, style, stock):
    left = -500
    for i,(width,h) in enumerate(zip(stock.widths,stock.heights)):
        stave(k,left*.001,(left+width)*.001,h,i,style,stock)
        left += width
    # Both ledgers run through the end posts; their ends butt against the
    # next ledger or the solid edge of the neighbouring gate jamb.
    cord = style in ('steppe_nomad','desert_oasis','meso_sun')
    for s in (-1,1):
        footing(k, len(stock.widths), s)
        for z,h in ((.274,.102), (.796,.117)):
            timber(k,(-.5,s*.099,z),(.5,s*.099,z),.081,h,stock.rails)
        u=s*(.166 if style=='nordic_viking' else .211)
        brace(k,u,s,stock)
        for x in (-.346,.323):
            metal = 'iron' if stock.clasp=='gold' else stock.clasp
            binding(k,x,s,.796,.064,.135,'team' if s*x<0 else metal,cord)
            binding(k,x,s,.274,.054,.114,metal,cord)

        if cord:
            for t in (-1,1):
                k.beam((.049*t,s*.149,.736),(-.049*t,s*.144,.856),.021,.018,stock.clasp)
            if style in ('meso_sun','desert_oasis'):
                mat = 'turquoise' if style=='meso_sun' else 'reed'
                timber(k,(-.5,s*.091,.583),(.5,s*.091,.583),.038,.049,mat)
        elif style=='east_asia':
            timber(k,(-.5,s*.094,.712),(.5,s*.094,.712),.042,.044,'tar')
            for x in (-.122,.117):
                pin(k,(x,s*.138,.793),s,.024,.012,'gold')
        elif style=='nordic_viking':
            timber(k,(-.414,.146*s,.318),(.384,.139*s,.748),.039,.061,'oak')
        elif style=='ironforge_guild':
            for x in (-.091,.082):
                timber(k,(x,s*.118,.694),(x,s*.118,.877),.082,.068,'iron')
                pin(k,(x,s*.149,.786),s,.023,.012,'gold')
        elif style=='byzantine_med':
            timber(k,(-.5,s*.091,.704),(.5,s*.091,.704),.046,.056,'oxblood')


def build(k, style, role):
    stock = STOCK[style]
    if role=='palisade_wall':
        wall(k,style,stock)
    elif role=='palisade_gate':
        from picket_gates import portal
        portal(k,style,stock)
    else:
        raise ValueError(role)
