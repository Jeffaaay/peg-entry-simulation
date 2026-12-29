"""Rebuild the two-choice simulation and compare it with calibration.json.

Run with Python 3.12 and the repository requirements. No downloads or display.
Use --write to replace the reference output after an intentional change.
"""
import argparse
import json
from pathlib import Path
import sys

import mujoco as mj
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from simulate import model, sample

WAITS_MS = (0, 40)
TEST_SEEDS = (7302, 7303)
TEST_SIZE = 2000  # per seed
BATCHES, STRIDE, BUDGET = 100, 50, 20
SOURCE_SEED, HOVER_SEED, NOISE_SEED = 6201, 8401, 8402


def simulate(k, draws, *, hover=False):
    """Measure seven pre-decision positions and both forecast targets in mm."""
    m = model(k)
    d = mj.MjData(m)
    bias, delta, velocity, noise = draws
    hist = np.empty((len(bias), 7, 2))
    xy = np.empty((len(bias), 2, 2))
    depth = None if hover else np.empty((len(bias), 2, 3))
    if m.opt.timestep != 0.0005:
        raise ValueError("This replay requires a 0.5 ms integration step")

    def advance(ms):
        mj.mj_step(m, d, nstep=2 * ms)
        if any(w.number for w in d.warning):
            raise RuntimeError("MuJoCo warning during replay")

    def reset(i):
        mj.mj_resetData(m, d)
        d.qpos[:2] = (bias[i] + delta[i]) / 1000
        d.qvel[:2] = velocity[i] / 1000
        d.qfrc_applied[:2] = k * bias[i] / 1000

    for i in range(len(bias)):
        reset(i)  # -100 ms relative to the timing decision
        for j in range(7):
            advance(20 if j == 0 else 10)
            hist[i, j] = 1000 * d.qpos[:2] + noise[i, j + 2]
        # At -20 ms the policy has its final measurement. No updates while waiting.
        for a, wait in enumerate(WAITS_MS):
            if hover:
                # Stay at constant height. Read the same trace at +50 and +90 ms.
                advance(70 if a == 0 else 40)
            else:
                if a == 0:
                    advance(20)
                else:
                    reset(i)
                    advance(100 + wait)
                d.ctrl[0] = -0.03
                advance(50)
            if d.ncon or d.qpos[2] <= -0.0015:
                raise RuntimeError("Forecast target must precede contact")
            xy[i, a] = 1000 * d.qpos[:2]
            if not hover:
                for j in range(3):  # +230, +240, +250 ms relative to descent
                    advance(180 if j == 0 else 10)
                    depth[i, a, j] = -1000 * d.qpos[2] - 1.5
    return hist, xy, depth


def predict(history, target, test_history):
    """Fit a linear map shared by x and y, with one output for each wait."""
    x = history.transpose(0, 2, 1).reshape(-1, 7)
    y = target.transpose(0, 2, 1).reshape(-1, 2)
    weights = np.linalg.lstsq(x, y, rcond=None)[0]
    return np.einsum("ntc,ta->nac", test_history, weights, optimize=True)


def choose(predicted_xy):
    # Minimize the larger absolute coordinate. An exact tie favors now.
    return np.abs(predicted_xy).max(axis=-1).argmin(axis=-1)


def summarize(actions, passed):
    """Pair outcomes to immediate descent, averaging counts over fitted models."""
    chosen = passed[np.arange(len(passed)), actions]
    immediate = passed[:, 0]

    def count(mask):
        return float(mask.sum(axis=-1).mean())

    return {
        "passes": count(chosen),
        "pass_pct": round(100 * count(chosen) / len(passed), 6),
        "rescued_vs_now": count(chosen & ~immediate),
        "spoiled_vs_now": count(~chosen & immediate),
        "mean_wait_ms": round(float(np.mean(np.asarray(WAITS_MS)[actions])), 6),
    }


def benchmark():
    # The source model uses clean targets from 800 simulated starts at 40 N/m.
    source_h, source_xy, _ = simulate(40, sample(800, SOURCE_SEED))
    # Preserve the random draws of the original nested 5/20/50-track comparison.
    # Only the first 20 of each 50 enter this study, even for the noise draws.
    ids = np.arange(BATCHES * STRIDE).reshape(BATCHES, STRIDE)[:, :BUDGET].ravel()
    draws = tuple(x[ids] for x in sample(BATCHES * STRIDE, HOVER_SEED))
    h, xy, _ = simulate(90, draws, hover=True)
    noise = np.random.default_rng(NOISE_SEED).normal(0, 0.08, (BATCHES * STRIDE, 2, 2))
    hover_h = h.reshape(BATCHES, BUDGET, 7, 2)
    hover_xy = (xy + noise[ids]).reshape(BATCHES, BUDGET, 2, 2)

    tests = [simulate(90, sample(TEST_SIZE, seed)) for seed in TEST_SEEDS]
    obs, actual, depth = (np.concatenate(parts) for parts in zip(*tests))
    old = predict(source_h, source_xy, obs)
    refit = np.stack([predict(x, y, obs) for x, y in zip(hover_h, hover_xy)])
    transfer, local = choose(old), choose(refit)
    passed = (depth >= 3.5).all(axis=-1)
    now, later = np.zeros_like(transfer), np.ones_like(transfer)

    # The first example with the specified reversal, selected after evaluation.
    match = (transfer == 0) & (local[0] == 1) & ~passed[:, 0] & passed[:, 1]
    i = int(np.flatnonzero(match)[0])
    return {
        "test": {"seeds": list(TEST_SEEDS), "starts_per_seed": TEST_SIZE,
                 "stiffness_N_m": 90, "waits_ms": list(WAITS_MS),
                 "depth_checks_ms_after_descent": [230, 240, 250], "threshold_mm": 3.5},
        "source": {"stiffness_N_m": 40, "seed": SOURCE_SEED, "starts": 800},
        "hover": {"stiffness_N_m": 90, "seed": HOVER_SEED, "target_noise_seed": NOISE_SEED,
                  "tracks_per_fit": BUDGET, "fits": BATCHES, "sampling_stride": STRIDE},
        "per_4000_starts": {
            "immediate": summarize(now, passed),
            "fixed_40_ms": summarize(later, passed),
            "transfer": summarize(transfer, passed),
            "refit_batch_0": summarize(local[0], passed),
            "refit_mean_over_batches": summarize(local, passed),
            "neither_wait_passes": int((~passed.any(axis=1)).sum()),
        },
        "illustration": {
            "seed": TEST_SEEDS[i // TEST_SIZE], "id": i % TEST_SIZE, "batch": 0,
            "matching_starts": int(match.sum()),
            "transfer_wait_ms": WAITS_MS[transfer[i]],
            "refit_wait_ms": WAITS_MS[local[0, i]],
            "history_xy_mm": obs[i].round(8).tolist(),
            "transfer_prediction_xy_mm": old[i].round(8).tolist(),
            "refit_prediction_xy_mm": refit[0, i].round(8).tolist(),
            "actual_xy_mm_50_ms_after_descent": actual[i].round(8).tolist(),
            "depth_mm": depth[i].round(8).tolist(), "passed": passed[i].tolist(),
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="replace calibration.json")
    args = parser.parse_args()
    result = benchmark()
    path = HERE / "calibration.json"
    if args.write:
        path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    elif result != json.loads(path.read_text()):
        raise SystemExit("Replay differs from calibration.json. Inspect before updating.")
    print("Wrote" if args.write else "Verified", path.name)
    print(json.dumps(result["per_4000_starts"], indent=2))
