import unittest
from field_counters import _busiest_3d, _descendants
from frame_budget import compare, sustained, timings


def sample(t, mean=10, p95=20):
    return dict(start=t, end=t+1, case="army", binary="same", fullFormation=False,
                png=False, meanMs=mean, p95Ms=p95)


class ArtReview(unittest.TestCase):
    def test_restoring_window_does_not_extend_startup(self):
        from field_trial import startup
        log = """2026-01-02T00:00:00.000Z INFO EMPIRE_STARTUP phase=platform_probe_install
2026-01-02T00:00:01.331Z INFO EMPIRE_STARTUP phase=first_present width=1280 height=720
2026-01-02T00:00:01.412Z INFO EMPIRE_STARTUP phase=ready
2026-01-02T00:00:51.066Z INFO EMPIRE_STARTUP phase=first_present width=1920 height=1080
"""
        self.assertEqual(startup(log), dict(platform_probe_install=0, first_present=1331, ready=1412))
        self.assertEqual(startup(""), {})

    def test_reference_does_not_reject_an_overrun(self):
        a = [sample(1), sample(4)]
        at = compare(a, [sample(2, 10.2, 20.6), sample(3, 10.2, 20.6)])
        self.assertEqual(at["aboveReference"], [])
        over = compare(a, [sample(3, 11, 21), sample(2, 11, 21)])
        self.assertEqual(over["aboveReference"], ["meanMs", "p95Ms"])

    def test_incomparable_samples(self):
        for b in ([sample(1), sample(3)], [sample(5), sample(6)],
                  [sample(2), dict(sample(3), case="fog")]):
            with self.assertRaises(ValueError):
                compare([sample(1), sample(4)], b)

    def test_window_and_long_frame(self):
        frames = [(i*10000, 10000) for i in range(21)] + [(260000, 60000), (270000, 10000)]
        raw = dict(boundsUs=[0, 260000], allPresentUs=frames)
        stats = timings(raw)
        self.assertEqual((stats["n"], stats["p95Ms"], stats["over50ms"]), (21, 10, 1))
        self.assertAlmostEqual(stats["fps"], 21/.26)
        self.assertAlmostEqual(stats["low1Fps"], 1/.06)
        with self.assertRaises(ValueError):
            timings(dict(raw, allPresentUs=frames[:10]))

    def test_cpu_and_residency_use_measured_window_not_loading_peaks(self):
        raw = dict(boundsUs=[0, 1000000], allPresentUs=[(i*10000, 10000) for i in range(110)],
                   counters=[dict(unixUs=t, cpuMs=t/500+2200, privateMiB=mb) for t, mb in
                             [(-50, 500), (50000, 100), (550000, 120), (950000, 100), (1000010, 400)]])
        self.assertEqual(sustained(raw), dict(privateMiB=100, meanProcessCores=2, cpuMsPerFrame=20))
        self.assertEqual(sustained(dict(raw, counters=raw["counters"][:3])), {})
        a = [dict(sample(i), sustained=sustained(raw)) for i in (1, 4)]
        b = [dict(sample(i), sustained=dict(privateMiB=50, gpuSharedMiB=22)) for i in (2, 3)]
        delta = compare(a, b)["medianChangePct"]
        self.assertEqual(delta["privateMiB"], -50)
        self.assertNotIn("meanProcessCores", delta)
        self.assertNotIn("gpuSharedMiB", delta)

    def test_invalid_3d_engines_are_not_read_as_load_or_idle(self):
        bad = [("_engtype_3D", 1e12), ("_engtype_3D", -1), ("_engtype_Copy", 20)]
        self.assertIsNone(_busiest_3d(bad))
        self.assertEqual(_busiest_3d(bad+[("_engtype_3D", 0)]), 0)
        self.assertEqual(_busiest_3d(bad+[("_engtype_3D", 27), ("_engtype_3D", 46)]), 46)

    def test_only_the_probes_webviews_and_not_another_game(self):
        tree = {9: 4, 5: 81, 6: 4, 4: 1, 89: 5, 1: 6}
        self.assertEqual(list(_descendants(1, tree)), [(4, 1), (9, 4), (6, 4)])
        self.assertEqual(list(_descendants(81, tree)), [(5, 81), (89, 5)])

    def test_renderers_and_machine_load_stay_separate(self):
        rows = [dict(unixUs=t, cpuMs=t/1000, familyCpuMs=t/500, familyPrivateWorkingMiB=73,
                     busyMs=6*t/1000, availableMiB=1600-abs(t-250000)/1000)
                for t in (0, 500000, 1000000)]
        raw = dict(boundsUs=[0, 1000000], allPresentUs=[(i*10000, 10000) for i in range(101)],
                   counters=rows)
        stats = sustained(raw)
        self.assertEqual((stats["meanFamilyCores"], stats["familyCpuMsPerFrame"]), (2, 20))
        self.assertEqual((stats["meanProcessCores"], stats["cpuMsPerFrame"]), (1, 10))
        self.assertEqual((stats["otherCoresEstimate"], stats["minAvailableMiB"]), (4, 850))
        self.assertEqual(stats["familyPrivateWorkingMiB"], 73)
        for i in (0, 2):
            del rows[i]["familyCpuMs"], rows[i]["familyPrivateWorkingMiB"]
        stats = sustained(raw)
        for key in ("meanFamilyCores", "familyCpuMsPerFrame", "otherCoresEstimate", "familyPrivateWorkingMiB"):
            self.assertNotIn(key, stats)
        self.assertEqual(stats["meanProcessCores"], 1)
