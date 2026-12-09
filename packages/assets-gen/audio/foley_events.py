"""One-shot material gestures (seconds, Hz, relative impact amplitude)."""
from task285_sfx import Take

# Duration A/B and decoded first-400-ms BS.1770 targets. unit.hit is also
# the gain reference used by the separate TASK-285 feedback generator.
SHOTS = {
    "unit.hit": ((.281, .309), (-20.95, -20.66)),
    "unit.death": ((.813, .878), (-19.9, -19.9)),
    "formation.charge": ((1.016, .942), (-18.0, -18.0)),
    "formation.charge_blocked": ((.736, .784), (-19.2, -19.2)),
    "building.destroyed": ((1.680, 1.805), (-18.4, -18.4)),
    "treaty.proposed": ((.776, .823), (-19.0, -19.0)),
    "treaty.completed": ((.792, .851), (-20.8, -20.8)),
    "match.victory": ((1.280, 1.357), (-17.3, -17.3)),
    "match.defeat": ((1.432, 1.508), (-18.8, -18.8)),
}


def unit_hit(t, b):
    # A cheek of leather rebounds; in the other take the contact catches a ring.
    shell, body, recoil = ((476, 164, .075), (339, 196, .115))[b]
    t.rub(.001, .065, 1.25, 290, 3910, .49, attack=.045)
    t.impact(.003, "board", body, .78, .51)
    t.impact(.006, "blade", shell, .37, .38)
    t.impact(recoil, "chain" if b else "peg", 1040 if b else 501, .22, .42)
    t.rub(recoil - .016, .112, .39, 195, 1950, .39, 43, .54, .14)


def unit_death(t, b):
    # Belt catching, two differently weighted landings, then a clothed slide.
    catch, body, buckle = ((.009, .209, .407), (.012, .156, .462))[b]
    t.rub(catch, .154, .68, 360, 2360, .59, 57, .59)
    t.impact(catch + .014, "chain", 1039, .27, .64)
    for at, pitch, gain in ((body, 119, 1.), (body + .103 + b*.062, 84, .65)):
        t.impact(at, "heel", pitch, gain, 1.34)
        t.rub(at, .125, gain*.94, 96, 1680, .46, attack=.07)
    t.rub(body + .072, .325 + .073*b, .64, 250, 2380, .37, 38, .67, .20)
    for i in range(3):
        t.impact(buckle + i*.049, "chain", 631 + i*188, .24/(1+i), .7)


def charge(t, b):
    # Two ranks of boot soles. The second take starts with an off-beat pickup.
    times = ((.010,.215,.405,.557,.696,.812), (.009,.154,.354,.482,.641,.748))[b]
    for i, at in enumerate(times):
        weight = .57 + .066*i
        t.impact(at, "heel", 107 + (i % 3)*17, weight)
        t.rub(at, .073, weight*.94, 165, 2020, .45, attack=.09)
        t.impact(at + (.034 if i % 2 else .049), "hoof", 180 + i*4, .35, .71)
        if i % 2 == b:
            t.impact(at+.063, "chain", 790+i*105, .19, .67)
    t.rub(.13+.086*b, .426, .59, 420, 2350, 1.54, 20, .59, .41)


def charge_blocked(t, b):
    stop = (.155, .219)[b]
    t.impact(.009,"heel",142,.64)
    t.rub(.006,stop,.69,185,1940,1.72,26,.56,.25)
    for dt, material, freq, weight in (
        (0,"board",157,.97),(.016,"blade",588,.63),(.038,"heel",100,.58),
        (.068,"chain",976,.27),(.110,"peg",372,.32),
    ):
        t.impact(stop + dt, material, freq, weight, .81)
    t.rub(stop,.099,1.07,240,3670,.52,attack=.065)
    t.rub(stop + .115,.291,.72,215,2680,.40,48,.74,.15)
    t.impact(stop + (.359 if b else .288),"heel",118,.33,.62)


def collapse(t, b):
    fall = (.273, .337)[b]
    # Knotted fibers let go in clusters before the main mass comes down.
    t.rub(.006,fall,.94,230,2360,.63,91,.87,.19)
    for i in range(8):
        at = .018 + i*.023 + t.rng.uniform(0,.009)
        t.impact(at,"peg",t.rng.uniform(256,750),.23+i*.038,.46)
    t.impact(fall,"board",78,.99,2.)
    t.impact(fall+.043,"heel",61,.90,2.55)
    t.rub(fall,.56,.97,110,3210,.35,19,.56,.10)
    # A loose block tumbles, then only small chips remain.
    block_times = ((.52,.744,.884,1.126,1.312),(.555,.694,.963,1.188,1.405))[b]
    for i, at in enumerate(block_times):
        weight = .78 / (1 + .48*i)
        t.impact(at,"board",147+i*41,weight,.76)
        t.rub(at,.135-i*.013,weight*.86,390,4120,.48,attack=.07)
        t.impact(at+.046,"peg",510+i*87,weight*.29,.52)
    t.room(.18)


def parchment(t, at, dur, level, unfold):
    t.rub(at,dur,level,730,5600,1.43 if unfold else .35,54,.72,.24)
    for i in range(5):
        dt = dur*(i+.55)/6
        t.rub(at+dt,.021,level*.53,1530,6710,.71,attack=.1)


def treaty_proposed(t, b):
    # Bristle of a paper roll opening; a light nib returns to its holder.
    parchment(t,.006,.269+.062*b,1.,True)
    t.impact(.052+.034*b,"peg",788,.17,.35)
    t.rub(.327+.029*b,.142,.4,1190,4080,.83,71,.87)
    t.impact(.523-.035*b,"peg",622,.48,.48)
    t.impact(.548+.028*b,"brass",1310,.16,.52)


def treaty_completed(t, b):
    first, final = ((.048,.264),(.080,.320))[b]
    t.rub(.001,first+.035,.53,760,3920,.73,attack=.23)
    for at, weight in ((first,.56),(final,1.)):
        t.impact(at,"board",192,weight,.88)
        t.impact(at+.002,"peg",412,weight*.7,.62)
        t.rub(at,.043,weight*.69,380,2480,.53,attack=.08)
    parchment(t,final+.064,.249,.47,False)
    t.impact(final+.362,"brass",841,.16,.70)


def victory(t, b):
    # Three short bright strokes resolve upward; no sustained score underneath.
    notes = ((.012,350),(.158,440),(.333,587)) if not b else ((.010,392),(.207,494),(.390,659))
    for i, (at, hz) in enumerate(notes):
        level = (.56,.68,.89)[i]
        t.impact(at,"brass",hz,level,1.40)
        t.impact(at+.011,"bell",hz*2,level*.31,1.18)
        t.rub(at,.056,.26,590,2510,.53,attack=.09)
    t.room(.24)


def defeat(t, b):
    # A low struck bell settles down a minor third, followed by a muffled fall.
    first, last = ((233,.337),(207,.392))[b]
    for at,pitch,level in ((.010,first,.63),(last,first*.841,.94)):
        t.impact(at,"bell",pitch,level,1.32)
        t.impact(at+.012,"board",pitch*.51,level*.68,1.87)
    t.rub(last+.079,.372,.29,127,1510,.32,15,.42,.24)
    t.impact(last+.267,"heel",70,.30,1.55)
    t.room(.14)


ACTIONS = {
    "unit.hit": unit_hit, "unit.death": unit_death, "formation.charge": charge,
    "formation.charge_blocked": charge_blocked, "building.destroyed": collapse,
    "treaty.proposed": treaty_proposed, "treaty.completed": treaty_completed,
    "match.victory": victory, "match.defeat": defeat,
}


def render(event, variant, seed):
    durations, _targets = SHOTS[event]
    take = Take(durations[variant], seed)
    ACTIONS[event](take, variant)
    return take.pcm()
