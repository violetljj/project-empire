"""Xuanyao: bedding the two bows of a great crossbow in a draw-test lane."""
from math import pi

from bastion_armory import rack
from bastion_standards import standard
from east_asia_roofs import lamp, post, screen, tiles
from siege_fittings import axle, carriage, coil, turn, wheel


def _engine(k):
    h = carriage(k,0.,-.296,.902,.963,.253,wood='oxblood')
    # A broad wedge under the forward end of the bed; two cheeks leave a bolt groove.
    for s in (-1,1):
        u = s*.286
        k.box((u,-.724,h+.178),(.116,.205,.388),'oak')
        k.beam((u,-.105,h-.012),(u,-.722,h+.263),.099,.102,'tar')
        k.box((s*.094,-.297,h+.318),(.146,1.877,.127),'cut')
        k.box((s*.124,-1.097,h+.32),(.117,.086,.162),'iron')
    k.box((0.,-.328,h+.295),(.291,1.934,.075),'tar')
    k.box((0.,.272,h+.139),(.59,.182,.302),'oak')
    for j in (0,1):
        v = -1.015+j*.349
        a = h+.384+j*.115
        k.box((0.,v,a-.145),(.806,.156,.157),'oxblood')
        for s in (-1,1):
            u = s*.278
            k.drum((u,v,a-.227),.079,.095,.328,8,'tar')
            k.drum((u,v,a-.029),.112,.099,.118,8,'gold')
            k.drum((u,v,a+.083),.069,.047,.047,8,'iron')
            # The composite staves are tapered at the nocks and bound at each bend.
            aa = (s*.251,v,a+.022)
            ab = (s*(.652-.078*j),v+.041,a+.037)
            ac = (s*(.881-.071*j),v+.204,a+.013)
            ad = (s*(.99-.061*j),v+.225,a+.057)
            k.beam(aa,ab,.124,.092,'oak')
            k.beam(ab,ac,.099,.079,'cut')
            k.beam(ac,ad,.079,.057,'tar')
            k.beam(ad,(0.,.221+.12*j,a+.023),.018,.018,'linen')
            k.drum((ab[0],ab[1],ab[2]-.067),.069,.072,.132,6,'reed')
    k.box((0.,.281,h+.414),(.157,.264,.27),'iron')
    axle(k,0.,.444,h+.281,.758,.042)
    coil(k,0.,.444,h+.281,.427)
    k.beam((-.35,.517,h+.167),(-.35,.363,h+.421),.059,.053,'oak')
    axle(k,-.404,.363,h+.413,.147,.038,'cut',6)
    # No ammunition in the groove: the pull cords run to the test winch.
    for s in (-1,1):
        k.beam((s*.292,.481,h+.285),(s*.148,.77,1.135),.025,.023,'reed')


def _hall(k):
    for s in (-1,1):
        x=s*1.115
        for y in (.115,1.147):
            post(k,x,y,.026,1.663,.137,ornate=y<.5)
        k.box((x,.632,1.602),(.119,1.341,.146),'oak')
        k.box((x,.65,.264),(.173,1.129,.465),'stone')
        k.box((x,.65,.498),(.188,1.115,.059),'chalk')
        screen(k,x+s*.061,.638,.534,.903,.754,side=s,wood='oxblood')
        k.box((x,.645,1.376),(.159,1.145,.269),'plaster')
    for y in (.119,1.138):
        k.box((0.,y,1.597),(2.601,.158,.132),'oxblood')
    k.box((0.,1.183,.227),(2.296,.178,.409),'sill')
    k.box((0.,1.18,.953),(2.246,.144,1.131),'plaster')
    for s in (-1,1):
        start = len(k.verts)
        screen(k,0.,0.,.625,.676,.577)
        turn(k,start,s*.654,1.266,pi)
        k.box((s*.244,1.254,.953),(.099,.117,1.215),'oxblood')
    tiles(k,(0.,.64,1.667),2.844,1.598,.546,.17,'slate',hip=.24,gilt=True)
    # The winch is anchored between the rear posts, independent of the vehicle.
    for s in (-1,1):
        k.box((s*.363,.811,.651),(.148,.191,1.236),'tar')
        k.beam((s*.544,1.176,.271),(s*.373,.791,1.133),.097,.106,'oak')
    axle(k,0.,.792,1.096,1.122,.048)
    coil(k,0.,.794,1.095,.457,.129)
    wheel(k,-.513,.793,1.098,.337,tyre='gold')


def build(k):
    _hall(k)
    _engine(k)
    # Bare forebays allow a tall carriage out of the covered shop.
    for s in (-1,1):
        x = s*1.196
        post(k,x,-.413,.024,1.561,.128)
        k.beam((s*1.115,.175,1.585),(x,-.579,1.536),.133,.108,'oxblood')
        k.beam((s*1.118,.119,1.039),(x,-.348,1.509),.079,.096,'cut')
        k.beam((x,-.415,1.176),(x-s*.313,-.415,1.523),.088,.092,'oak')
        lamp(k,x,-.561,1.544,.337)
    k.box((0.,-.412,1.561),(2.809,.126,.166),'oxblood')
    k.box((0.,-.417,1.654),(2.899,.177,.047),'cut')
    for s in (-1,1):
        k.box((s*.613,-.413,1.58),(.071,.191,.232),'gold')
    standard(k,'east_asia',(-1.309,.649,1.383),.562,.754,(0.,-1.))
    standard(k,'east_asia',(.899,-.585,1.536),.387,.587)
    rack(k,-1.076,-1.074,.028,6)
    k.crate(1.146,-1.055,.027,.304,.389,.36)
