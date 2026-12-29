"""Read the saved timing experiment without running a simulator or renderer."""
import ast
import hashlib
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "results" / "timing"


def check_hashes():
    for line in (DATA / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split()
        actual = hashlib.sha256((DATA / name).read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"Checksum mismatch for {name}")


def read_sweep(seed, stiffness, n):
    name = f"base_{seed}_{stiffness}.npz"
    with np.load(DATA / name, allow_pickle=False) as data:
        np.testing.assert_equal(data["seed"], seed)
        np.testing.assert_equal(data["k"], stiffness)
        np.testing.assert_equal(data["dt"], 0.0005)
        np.testing.assert_array_equal(data["wait_ms"], np.arange(0, 121, 5))
        depth = data["depth_mm"]
        np.testing.assert_equal(depth.shape, (n, 25, 3))
        passed = (depth >= 3.5).all(axis=2)
        np.testing.assert_array_equal(passed, data["ok"])
        log = (DATA / "sim.log").read_text().splitlines()
        row, = [line for line in log if line.startswith(name + " ")]
        np.testing.assert_array_equal(passed.sum(axis=0), ast.literal_eval(row.split(" ", 1)[1]))
        return {key: data[key] for key in data.files}


def trial_record(data, i):
    return {
        "source": f"base_{int(data['seed'])}_{int(data['k'])}.npz",
        "zero_based_trial": i,
        "depth_check_ms_after_descent": [230, 240, 250],
        "observations_mm_at_minus_100_to_0_ms_step_10": data["obs_mm"][i].tolist(),
        "outcomes": [
            {"wait_ms": int(wait), "xy_mm_at_50_ms": data["xy_mm"][i, j].tolist(),
             "velocity_mm_s_at_50_ms": data["v_mm_s"][i, j].tolist(),
             "depth_mm": data["depth_mm"][i, j].tolist(), "pass": bool(data["ok"][i, j])}
            for j, wait in enumerate(data["wait_ms"])
        ],
    }


def check():
    check_hashes()
    train = read_sweep(6201, 40, 800)
    tests = [read_sweep(seed, 90, 2000) for seed in (7302, 7303)]
    sample = json.loads((DATA / "trial_7302_51.json").read_text())
    np.testing.assert_equal(trial_record(tests[0], 51), sample)
    checks = json.loads((HERE / "calibration.json").read_text())["per_4000_starts"]
    ok = np.concatenate([t["ok"] for t in tests])
    now, middle, later = ok[:, [0, 4, 8]].T
    print("Checksums, trial 51, all saved pass labels and all 75 log totals agree.")
    print("Passes out of 4,000 for waits of 0, 20, 40 ms:", now.sum(), middle.sum(), later.sum())
    print("Only 20 ms passed among these three waits:", int((~now & middle & ~later).sum()))
    np.testing.assert_equal(int((~now & ~later).sum()), checks["neither_wait_passes"])

    # Refit from the archived inputs. No test outcomes enter the decisions.
    obs = np.concatenate([t["obs_mm"][:, 2:9] for t in tests])

    def choose(h, target):
        x = h.transpose(0, 2, 1).reshape(-1, 7)
        y = target.transpose(0, 2, 1).reshape(-1, 2)
        weights = np.linalg.lstsq(x, y, rcond=None)[0]
        pred = np.einsum("ntc,ta->nac", obs, weights)
        return np.abs(pred).max(axis=2).argmin(axis=1)

    transfer = choose(train["obs_mm"][:, 2:9], train["xy_mm"][:, [0, 8]])
    with np.load(DATA / "calib_8401_90.npz", allow_pickle=False) as data:
        history, targets = data["history_mm"], data["target_mm"]
        noisy = targets + np.random.default_rng(8402).normal(0, 0.08, targets.shape)
        refits = np.array([choose(h[:20], y[:20]) for h, y in zip(history, noisy)])
    for rule, action in (("immediate", 0), ("fixed_40_ms", 1), ("transfer", transfer),
                         ("refit_batch_0", refits[0]), ("refit_mean_over_batches", refits)):
        success = np.where(action, later, now)
        result = checks[rule]
        for key, mask in (("passes", success), ("rescued_vs_now", success & ~now),
                          ("spoiled_vs_now", ~success & now)):
            np.testing.assert_equal(float(mask.sum(axis=-1).mean()), result[key])
        np.testing.assert_allclose(success.mean() * 100, result["pass_pct"], atol=1e-9, rtol=0)
        np.testing.assert_allclose(40 * np.mean(action), result["mean_wait_ms"], atol=1e-9, rtol=0)
        print(rule, result["pass_pct"], "%")


if __name__ == "__main__":
    check()
