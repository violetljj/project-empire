import unittest
from frame_budget import compare, timings


def sample(t, mean=10, p95=20):
    return dict(start=t, end=t+1, case="army", binary="same", fullFormation=False,
                png=False, meanMs=mean, p95Ms=p95)


class ArtReview(unittest.TestCase):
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
        with self.assertRaises(ValueError):
            timings(dict(raw, allPresentUs=frames[:10]))
