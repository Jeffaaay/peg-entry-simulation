import gzip
import json
import unittest

import numpy as np
import simulate as s


class PilotTests(unittest.TestCase):
    def test_center_and_rim(self):
        b = np.array([[0., 0.], [2., 0.], [0., -2.]])
        tr, obs, ok = s.run(s.model(), (b, b*0, b*0, np.zeros((3,11,2))))
        np.testing.assert_array_equal(ok, [True, False, False])
        self.assertTrue((tr[:,15,2] < 0).all())
        self.assertGreater(tr[0,-1,2], 5.9)
        self.assertLess(np.abs(tr[1:,-1,2]).max(), .05)
        np.testing.assert_allclose(obs, tr[:,:11,:2])

    def test_no_future_readings(self):
        obs = np.ones((8, 11, 2))
        w = np.arange(7.)
        for lag in (20, 40):
            changed = obs.copy()
            changed[:, 11-lag//10:, :] = 100
            for m, v in s.scores(obs, lag, w).items():
                np.testing.assert_array_equal(v, s.scores(changed, lag, w)[m])

    def test_linear_feed_forward(self):
        t = np.arange(-100.,1.,10.)
        obs = np.column_stack([2 + t/100, t*.01])[None,:,:]
        for lag in s.LAGS:
            self.assertAlmostEqual(s.scores(obs, lag, np.zeros(7))["linear"][0], 2.5)

    def test_stable_ties_and_zero_coverage(self):
        ok = np.array([False, True, True])
        self.assertEqual(s.count(s.best(np.ones(3), 1), ok)["miss"], 1)
        self.assertIsNone(s.count(s.best(np.ones(3), 0), ok)["miss_pct"])

    def test_replay_scores_from_archived_rows(self):
        data = json.loads((s.OUT/"summary.json").read_text())
        self.assertNotEqual(data["seeds"]["fit"], data["seeds"]["test"])
        for name, section in data["test"].items():
            with gzip.open(s.OUT/(name+".jsonl.gz"), "rt") as f:
                rows = [json.loads(line) for line in f]
            self.assertEqual([r[0] for r in rows], list(range(s.N_TEST)))
            obs = np.array([r[1] for r in rows])
            ok = (np.array([r[3] for r in rows]) >= 3.5).all(axis=1)
            np.testing.assert_array_equal(ok, [r[4] for r in rows])
            for lag, result in section["lag_ms"].items():
                params = data["fit"]["nominal"][lag]
                local = data["fit"][name][lag]
                pool = data["fit"]["pooled"][lag]
                sc = s.scores(obs, int(lag), params["w"])
                sc["refit"] = s.scores(obs, int(lag), local["w"])["learned"]
                sc["pooled"] = s.scores(obs, int(lag), pool["w"])["learned"]
                finer = np.array([r[5] for r in rows])
                self.assertEqual(set(sc), set(s.METHODS))
                for method, stats in result.items():
                    cut = (local["cutoffs"]["learned"] if method == "refit"
                           else pool["cutoffs"]["learned"] if method == "pooled"
                           else params["cutoffs"][method])
                    self.assertEqual(s.count(s.best(sc[method], len(ok)//2), finer),
                                     stats["finer_label_at_50"])
                    self.assertEqual(s.count(sc[method] <= cut, ok), stats["fixed"])
                    for p, v in stats["budget"].items():
                        self.assertEqual(s.count(s.best(sc[method], len(ok)*int(p)//100), ok), v)


if __name__ == "__main__":
    unittest.main()
