"""A cam and a cantilevered helve distinguish the guild's smithy from the foundry."""
from math import cos, sin, tau

from bastion_standards import standard
from ironforge_guild_works import bank, flue, hood
from smith_tools import anvil, bath, billets, fuel, wheel


def trip_hammer(k):
    """A shaft runs out through the wall. Successive dogs press up the
    helve on one side of the pivot and bring down the hammer on the other.
    """
    # Through bearings and flywheel. The two angular dogs are opposite each other.
    x, z = .963, .567
    k.box((x, -.041, .313), (.318, .273, .577), 'stone')
    k.box((x, -.041, .567), (.364, .313, .176), 'iron')
    k.box((x, .318, z), (.421, .102, .392), 'tar')
    k.beam((x, .421, z), (x, -.908, z), .132, .137, 'tar', True)
    wheel(k, x, -.846, z, .439, bronze=True)
    for i in range(12):
        a = i*tau/12
        u, v = x+.403*cos(a), z+.403*sin(a)
        k.beam((u, -.878, v), (u, -.913, v), .038, .037, 'sill')
    for s in (-1, 1):
        k.beam((x, -.52, z), (x+.069*s, -.52, z+.312*s), .106, .116, 'iron', True)
        k.box((x+.066*s, -.52, z+.293*s), (.136, .139, .083), 'gold')

    # A split pair of shears holds the pivot clear of the swinging timber.
    for y in (-.692, -.348):
        k.box((.397, y, .096), (.419, .21, .143), 'sill')
        k.box((.397, y, .593), (.162, .145, .942), 'oak')
        k.beam((.14, y, .114), (.397, y, .698), .09, .082, 'tar')
        k.box((.397, y, .963), (.217, .173, .178), 'iron')
    k.beam((.397, -.811, .963), (.397, -.212, .963), .083, .077, 'gold', True)
    k.beam((-.157, -.52, .904), (1.128, -.52, 1.012), .179, .158, 'cut', True)
    for t in (.199, .617, 1.033):
        k.box((t, -.52, .917+.084*t), (.065, .194, .171), 'iron')
    k.box((-.048, -.52, .859), (.248, .229, .403), 'iron')
    k.box((-.048, -.52, .907), (.257, .244, .061), 'gold')
    k.box((-.048, -.52, .635), (.201, .198, .07), 'smoke')
    anvil(k, -.047, -.52, work=False)
    k.box((-.027, -.563, .548), (.086, .511, .043), 'spice')


def hammers(k):
    bank(k, .478, .819, 1.63, .948, 1.375)
    hood(k, .485, .823, 1.422, 1.84, 1.171, .73, tile='coal', patched=True)
    # Cover the scarf joints at both ends of the long wall plates.
    for s in (-1, 1):
        u = .485+s*.944
        k.box((u, .823, 1.378), (.069, 1.225, .133), 'tar')
        k.box((u, .862, 1.677), (.076, .639, .063), 'cut')
        for v in (.232, 1.414):
            k.box((u, v, 1.379), (.082, .064, .146), 'iron')
        k.box((.477+s*.411, 1.284, .796), (.073, .092, 1.018), 'oak')
        k.beam((.477+s*.418, 1.317, .33), (.477+s*.786, 1.317, 1.314), .065, .071, 'oak')
    k.box((.475, 1.297, .727), (1.579, .056, .076), 'tar')
    k.box((1.294, .822, .736), (.087, .932, .094), 'oak')
    for v in (.579, .823, 1.067):
        k.box((1.298, v, 1.036), (.047, .174, .374), 'shade')
        k.box((1.323, v, 1.037), (.033, .029, .382), 'cut')
    bank(k, -.71, .896, .708, .831, 1.194, 'brick')
    hood(k, -.708, .899, 1.24, .842, 1.05, .326, cross=True)
    for s in (-1, 1):
        v = .899+s*.545
        k.box((-.708, v, 1.203), (.883, .061, .107), 'tar')
        k.box((-.769, v, 1.339), (.457, .062, .065), 'cut')
    flue(k, -.758, .919, 1.337, 2.256, .409)
    for s in (-1, 1):
        k.beam((-.758+s*.251, .675, 2.152), (-.758+s*.099, .826, 2.254), .038, .043, 'iron')
    k.door(-.089, .333, .197, .369, .891)
    k.box((-.092, .174, .109), (.502, .326, .151), 'sill')
    k.box((.513, .304, 1.255), (1.622, .12, .134), 'oak')
    k.window(1.027, .327, .751, .294, .371, 'tar')
    standard(k, 'ironforge_guild', (.427, .195, 1.257), .568, .679)
    trip_hammer(k)
    bath(k, -.706, -.987, .247)
    fuel(k, -1.19, -.884)
    billets(k, .216, -1.083, .641)
