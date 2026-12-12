"""Short gestures for the native lobby and HUD. Rebuild with generate.py --court-only."""

from task285_sfx import Take

# Gain offsets against the familiar ui.click, in the same decoded 400 ms window.
# A frequent adjustment is lighter than a turn of parchment or a commitment.
BALANCE_DB = {"ui.notch": -2.4, "ui.page": -1.6, "ui.banner": -1.1, "ui.seal": .7}


def notch(b, seed):
    """A bone counter glides out of a groove and seats in the next one."""
    t = Take(.122 + .009*b, seed)
    t.impact(.002, "peg", 525 - 63*b, .41, .41)
    t.rub(.003, .048, .31, 410, 2690, .65, 67, .46, .16)
    stop = .031 + .009*b
    t.rub(stop, .017, .43, 630, 3750, .44, attack=.09)
    t.impact(stop, "peg", 376 + 24*b, .89, .62)
    t.impact(stop + .003, "board", 231 + 14*b, .42, .43)
    return t


def page(b, seed):
    """Lift the stiff edge, flex the leaf and let it catch on the binding."""
    t = Take(.243 + .021*b, seed)
    t.rub(.001, .023, .43, 990, 4770, .54, attack=.12)
    t.impact(.004, "peg", 634 - 72*b, .17, .24)
    t.rub(.008, .078, .42, 260, 1590, 1.82, 27, .81, .22)
    # Irregular short folds interrupt the finer noise of the sliding edge.
    for at in ((.029, .046, .072, .085, .141) if b else (.024, .054, .067, .097, .126)):
        t.rub(at, .006, t.rng.uniform(.16, .38), 1530, 4750, .58, attack=.10)
    lay = .137 + .017*b
    t.rub(lay - .061, .120, .42, 1070, 3500, .48, attack=.40)
    t.rub(lay, .054, .80, 280, 1350, .65, 42, .24, .075)
    edge = 0.
    for i, sample in enumerate(t.data):
        edge += .44*(sample - edge)
        t.data[i] = edge
    t.impact(lay, "board", 308 - 39*b, .35, .29)
    t.impact(lay + .016, "peg", 436 + 27*b, .27, .26)
    t.rub(lay + .034, .031, .24, 580, 2190, .66, attack=.07)
    return t


def banner(b, seed):
    """Linen unfurls in two waves, with a quiet wooden toggle at the hem."""
    t = Take(.323 + .026*b, seed)
    t.rub(.001, .103, .72, 180, 1130, 1.34, 21, .49, .17)
    t.rub(.029, .214, .33, 340, 1950, .58, 31, .73, .35)
    fold = .095 + .024*b
    t.rub(fold, .193, 1.10, 116, 987, .56, 14, .46, .28)
    t.rub(fold + .042, .071, .47, 280, 1300, .54, attack=.10)
    # Thick cloth cuts the hiss and leaves just the broad motion of air.
    fast = slow = 0.
    for i, sample in enumerate(t.data):
        fast += .19*(sample - fast)
        slow += .16*(fast - slow)
        t.data[i] = slow
    t.impact(.004, "peg", 337 + 26*b, .45, .50)
    t.impact(.011, "brass", 786 - 42*b, .10, .62)
    t.impact(fold + .047, "board", 192 - 23*b, .24, .51)
    t.impact(fold + .119, "peg", 273 + 16*b, .17, .41)
    return t


def seal(b, seed):
    """A weighted stamp on a felted desk, then the brass handle settling."""
    t = Take(.306 - .019*b, seed)
    t.rub(.001, .050, .50, 320, 1830, .46, attack=.53)
    hit = .019 - .005*b
    t.impact(hit, "heel", 121 + 11*b, .88, 1.08)
    t.impact(hit + .005, "board", 216 + 13*b, .81, .86)
    t.impact(hit + .009, "peg", 392 - 36*b, .40, .59)
    t.rub(hit, .050, .97, 191, 2570, .39, attack=.05)
    t.impact(hit + .012, "brass", 842 + 65*b, .12, .68)
    t.rub(hit + .072, .086, .33, 520, 2100, .65, 48, .53)
    t.impact(hit + .095, "peg", 460 - 55*b, .22, .40)
    t.room(.14)
    return t


def score(event, variant, seed):
    make = {"ui.notch": notch, "ui.page": page, "ui.banner": banner, "ui.seal": seal}
    return make[event](variant - 1, seed).pcm()
