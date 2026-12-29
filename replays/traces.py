"""Generate seven single-episode MuJoCo replays for the figures.

Run this file for a numeric check, or call build() for full trajectories.
Times use the decision as zero. The old/refit labels identify fixed choices
for one example, not a new fit or a comparison of aggregate performance.
"""
import json
from pathlib import Path
import sys

import mujoco as mj
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import simulate as pilot

# Each follow-up row gives the sample ID, wait in ms, and reference values
# in mm: x/y at descent +50 ms and depths at descent +230, +240, +250 ms.
BLOCKED = (0.00015116828,) * 3
FOLLOWUP = {
    "t0": (51, 0, (1.46016729804, -0.02203383897), BLOCKED),
    "t20": (51, 20, (0.85304467966, 0.79866405188),
            (5.36245576427, 5.66245576427, 5.96245576427)),
    "t40": (51, 40, (0.20235476770, 1.31085608568), BLOCKED),
    "old": (9, 0, (-0.64343041345, -1.22495558288), BLOCKED),
    "refit": (9, 40, (0.35850209758, -0.05617192279), (5.3775, 5.6775, 5.9775)),
}


def _replay(model, samples, index, wait_ms):
    """Use the pilot's initial condition and feed command at full time resolution."""
    bias, delta, speed, _ = samples
    data = mj.MjData(model)
    mj.mj_resetData(model, data)
    data.qpos[:2] = (bias[index] + delta[index]) / 1000
    data.qvel[:2] = speed[index] / 1000
    data.qfrc_applied[:2] = model.jnt_stiffness[:2] * bias[index] / 1000

    if model.opt.timestep != 0.0005:
        raise ValueError("Replay indexing requires the 0.5 ms pilot timestep")
    times = np.arange(-100, wait_ms + 250.5, 0.5)
    trace = np.empty((len(times), 4))
    trace[:, 0] = times
    for j, ms in enumerate(times):
        if j:
            mj.mj_step(model, data)
        trace[j, 1:] = data.qpos * 1000
        if ms == wait_ms:
            data.ctrl[0] = -0.03
    trace[:, 3] = -trace[:, 3] - 1.5  # Peg tip relative to the rim, positive down.
    if any(w.number for w in data.warning) or not np.isfinite(trace).all():
        raise RuntimeError(f"Invalid simulation for sample {index}, wait {wait_ms} ms")
    return trace


def build():
    """Return {label: array[time_ms, x_mm, y_mm, depth_mm]} at 0.5 ms steps."""
    out = {}
    summary = json.loads((ROOT / "results" / "summary.json").read_text())
    examples = {row["id"]: row for row in summary["examples"]}
    model = pilot.model(40)
    samples = pilot.sample(3000, 5102)
    for index in (61, 9):
        trace = _replay(model, samples, index, 0)
        # The pilot stores true positions every 10 ms and noisy pre-decision readings.
        observed = trace[:201:20, 1:3] + samples[3][index]
        np.testing.assert_allclose(trace[::20, 1:], examples[index]["xyz"], rtol=0, atol=1e-9)
        np.testing.assert_allclose(observed, examples[index]["obs"], rtol=0, atol=1e-9)
        out[f"p{index}"] = trace

    model = pilot.model(90)
    samples = pilot.sample(2000, 7302)
    for label, (index, wait_ms, xy, depths) in FOLLOWUP.items():
        trace = _replay(model, samples, index, wait_ms)
        np.testing.assert_allclose(trace[2 * (150 + wait_ms), 1:3], xy, rtol=0, atol=1e-9)
        np.testing.assert_allclose(trace[-41::20, 3], depths, rtol=0, atol=1e-9)
        out[label] = trace
    return out


if __name__ == "__main__":
    print("True x/y in mm at decision -20 ms and descent +50 ms, then minimum")
    print("depth in mm at descent +230, +240, +250 ms (pass at >= 3.5 mm).")
    for name, trajectory in build().items():
        before = trajectory[160, 1:3]
        near_rim = trajectory[-401, 1:3]  # 200 ms before the last sample
        minimum = trajectory[-41::20, 3].min()
        print(f"{name:5}  {before}  {near_rim}  {minimum:.8f}")
