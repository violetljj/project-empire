"""Regression cases for Guard index surgery. Run beside infill.py with its authoring dependencies."""

import unittest

import numpy as np

from infill import components, fit, sheet_area


class DistanceCuts(unittest.TestCase):
    def setUp(self):
        # The second square has an unwelded UV seam. It may be omitted at
        # distance, but bringing it back must not move a VAT lookup.
        self.p = np.array(
            [
                [0, 0, 0],
                [1, 0, 0],
                [0, 1, 0],
                [2, 0, 0],
                [3, 0, 0],
                [2, 1, 0],
                [2, 1, 0],
                [3, 0, 0],
                [3, 1, 0],
            ],
            dtype="f",
        )
        self.top = np.array([[0, 1, 2], [3, 4, 5], [6, 7, 8]], "<u2")
        self.cluster = components(self.p, self.top)
        self.areas = sheet_area(self.p, self.cluster, self.top)

    def repair(self, lo, misses, white=False):
        record = {"rank": 3, "misses": misses}
        light = np.array([False, white])
        return fit(self.p, self.cluster, self.top, lo, record, 65, self.areas, light)

    def test_missing_part_restores_both_sides_of_uv_seam(self):
        part = self.repair(self.top[:1], [[3, 200]])
        np.testing.assert_array_equal(part, self.top)
        self.assertEqual(part.dtype, self.top.dtype)
        self.assertIs(self.repair(part, []), part)

    def test_nearby_white_charge_is_not_invisible_to_the_fitter(self):
        lo = self.top[:1]
        self.assertIs(self.repair(lo, []), lo)
        np.testing.assert_array_equal(self.repair(lo, [], True), self.top)

    def test_a_collapsed_sheet_is_replaced_not_duplicated(self):
        np.testing.assert_array_equal(self.repair(self.top[:2], []), self.top)

    def test_flush_panel_and_small_dense_grip_survive_but_buttons_do_not(self):
        for n, radius, visible in [(72, 0.2, True), (260, 0.053, True), (54, 0.01, False)]:
            # A disconnected disc representing a relief, just 2mm off its
            # backing. No vertices will exceed the 50mm measurement floor.
            phase = np.arange(n) * 2 * np.pi / n
            rim = np.column_stack([np.cos(phase) * radius, np.sin(phase) * radius, np.zeros(n)])
            points = np.vstack([self.p[:3], np.array([[0, 0, 0]]), rim]).astype("f")
            points[3:] += [0.3, 0.3, 0.002]
            idx = np.arange(n)
            shell = np.column_stack([np.full(n, 3), 4 + idx, 4 + (idx + 1) % n])
            top = np.vstack([self.top[:1], shell]).astype("<u2")
            group = components(points, top)
            area = sheet_area(points, group, top)
            level = {"rank": 3, "misses": []}
            cut = fit(points, group, top, top[:1], level, 58, area, np.zeros(2, bool))
            self.assertEqual(len(cut) > 1, visible)
            np.testing.assert_array_equal(cut[0], top[0])
            self.assertTrue((cut[1:] >= 3).all())

    def test_distinct_islands_bridged_by_a_lower_rank_are_never_torn_apart(self):
        low = np.array([[0, 4, 5]], "<u2")
        self.assertIs(self.repair(low, [[3, 200]]), low)


if __name__ == "__main__":
    unittest.main()
