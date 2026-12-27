"""Independent synthetic insertion pilot. Run from this folder with Python 3.12."""
import gzip
import json
from pathlib import Path

import mujoco as mj
import numpy as np

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
SEEDS = {"fit": 5101, "test": 5102, "bootstrap": 5103}
PLANTS = {"nominal": 40, "middle": 65, "stiff": 90}
LAGS = (0, 20, 40)
N_FIT, N_TEST = 1000, 3000
METHODS = ("latest", "dwell", "linear", "learned", "pooled", "refit")


def model(k=40, dt=0.0005):
    m = mj.MjModel.from_xml_path(str(ROOT / "fixture.xml"))
    m.jnt_stiffness[:2] = k
    m.opt.timestep = dt
    return m


def sample(n, seed):
    rng = np.random.default_rng(seed)
    bias = rng.uniform(-1.6, 1.6, (n, 2))
    delta = rng.normal(0, 1.2, (n, 2))
    speed = rng.normal(0, 40, (n, 2))
    noise = rng.normal(0, 0.08, (n, 11, 2))
    return bias, delta, speed, noise


def run(m, inputs):
    """All lengths and velocities in returned arrays use mm and seconds."""
    b, delta, speed, noise = inputs
    d = mj.MjData(m)
    steps = int(round(.01 / m.opt.timestep))
    assert np.isclose(steps * m.opt.timestep, .01)
    traces = np.empty((len(b), 36, 3))
    for i in range(len(b)):
        mj.mj_resetData(m, d)
        d.qpos[:2] = (b[i] + delta[i]) / 1000
        d.qvel[:2] = speed[i] / 1000
        d.qfrc_applied[:2] = m.jnt_stiffness[:2] * b[i] / 1000
        for j in range(36):  # samples from -100 ms to +250 ms
            if j:
                mj.mj_step(m, d, nstep=steps)
            traces[i, j] = d.qpos * 1000
            if j == 10:
                d.ctrl[0] = -.03
        if any(w.number for w in d.warning):
            raise RuntimeError(f"MuJoCo warning on trajectory {i}")
    traces[:, :, 2] = -traces[:, :, 2] - 1.5  # depth relative to rim
    assert np.isfinite(traces).all()
    assert np.abs(traces[:, :, :2]).max() < 13  # no route around outer walls
    obs = traces[:, :11, :2] + noise
    ok = (traces[:, -3:, 2] >= 3.5).all(axis=1)
    return traces, obs, ok


def history(obs, lag):
    if lag not in LAGS:
        raise ValueError("Unknown lag")
    end = 11 - lag // 10
    return obs[:, end-7:end, :]


def fit(obs, entry_xy, lag):
    # A single shared set of coefficients, learned only on the calibration split.
    x = history(obs, lag).transpose(0, 2, 1).reshape(-1, 7)
    return np.linalg.lstsq(x, entry_xy.ravel(), rcond=None)[0]


def scores(obs, lag, w):
    x = history(obs, lag)
    t = np.arange(-60., 1., 10.)
    # Least-squares line evaluated at nominal rim arrival.
    coeff = 1/7 + (t - t.mean()) * (50 + lag - t.mean()) / np.sum((t - t.mean())**2)
    def project(weights):
        return np.abs(np.einsum("ntd,t->nd", x, weights)).max(axis=1)
    return {"latest": np.abs(x[:, -1]).max(axis=1),
            "dwell": np.abs(x).max(axis=(1, 2)),
            "linear": project(coeff), "learned": project(w)}


def count(release, ok):
    n = int(release.sum())
    fail = int((release & ~ok).sum())
    return {"released": n, "miss": fail, "rejected_good": int((~release & ok).sum()),
            "miss_pct": round(100 * fail / n, 4) if n else None}


def best(scores_for_gate, n):
    a = np.zeros(len(scores_for_gate), dtype=bool)
    a[np.argsort(scores_for_gate, kind="stable")[:n]] = True
    return a


def compare(sc, ok, rng, n_boot=1000):
    """Paired bootstrap of a difference, re-ranking inside each resample."""
    pairs = [("learned", "latest"), ("learned", "dwell"), ("refit", "learned"),
             ("pooled", "learned"), ("pooled", "dwell")]
    n = len(ok)
    def rates(idx):
        return {m: 100*np.mean(~ok[idx][best(sc[m][idx], n//2)])
                for m in ("latest", "dwell", "learned", "pooled", "refit")}
    base = rates(np.arange(n))
    reps = [rates(rng.integers(n, size=n)) for _ in range(n_boot)]
    result = {}
    for a, b in pairs:
        low, high = np.percentile([r[a] - r[b] for r in reps], [2.5, 97.5])
        result[a+"-"+b] = [round(float(v), 3) for v in (base[a]-base[b], low, high)]
    return result


def analyze():
    OUT.mkdir(exist_ok=True)
    out = {"seeds": SEEDS, "versions": [mj.__version__, np.__version__],
           "n_fit": N_FIT, "n_test_per_split": N_TEST, "fit": {}, "test": {}}
    calibration = sample(N_FIT, SEEDS["fit"])
    inputs = sample(N_TEST, SEEDS["test"])
    fits = {name: run(model(k), calibration)[:2] for name, k in PLANTS.items()}
    # Same total calibration count. Alternating rows ensure distinct initial states.
    fits["pooled"] = tuple(np.concatenate((a[::2], b[1::2]))
                           for a, b in zip(fits["nominal"], fits["stiff"]))
    for name, (tr, obs) in fits.items():
        assert (tr[:, 15, 2] < 0).all()
        out["fit"][name] = {}
        for lag in LAGS:
            w = fit(obs, tr[:, 15, :2], lag)
            sc = scores(obs, lag, w)
            out["fit"][name][lag] = {"w": w.tolist(),
                "cutoffs": {key: float(np.median(v)) for key, v in sc.items()}}
    for name, k in PLANTS.items():
        tr, obs, ok = run(model(k), inputs)
        assert (tr[:, 15, 2] < 0).all()
        finer, _, alt = run(model(k, .00025), inputs)
        section = {"k": k, "all": count(np.ones_like(ok), ok),
                   "dt_check": {"n": len(alt), "changed": int((ok[:len(alt)] != alt).sum()),
                                "max_end_delta_mm": float(np.abs(tr[:len(alt),-1,2] - finer[:,-1,2]).max())},
                   "lag_ms": {}}
        for lag in LAGS:
            params = out["fit"]["nominal"][lag]
            local = out["fit"][name][lag]
            pooled = out["fit"]["pooled"][lag]
            sc = scores(obs, lag, np.array(params["w"]))
            sc["pooled"] = scores(obs, lag, np.array(pooled["w"]))["learned"]
            sc["refit"] = scores(obs, lag, np.array(local["w"]))["learned"]
            limits = dict(params["cutoffs"], refit=local["cutoffs"]["learned"],
                          pooled=pooled["cutoffs"]["learned"])
            row = {}
            for method, vals in sc.items():
                mask = vals <= limits[method]
                row[method] = {"fixed": count(mask, ok),
                               "finer_label_at_50": count(best(vals, N_TEST//2), alt),
                               "budget": {p: count(best(vals, N_TEST*p//100), ok)
                                          for p in range(10, 101, 10)}}
            section["lag_ms"][lag] = row
            if lag == 20:
                section["paired_delta_pp"] = compare(sc, ok, np.random.default_rng(SEEDS["bootstrap"]))
        out["test"][name] = section
        # Save each test observation, ground truth and pre-contact state with no dates.
        with gzip.GzipFile(str(OUT / (name + ".jsonl.gz")), "wb", mtime=0) as f:
            for i in range(N_TEST):
                rec = [i, obs[i].round(8).tolist(), tr[i, 15, :2].round(8).tolist(),
                       tr[i, -3:, 2].round(8).tolist(), bool(ok[i]), bool(alt[i])]
                f.write((json.dumps(rec, separators=(",", ":")) + "\n").encode())
        if name == "nominal":
            # Descriptive examples only. Select first opposite outcomes with close readings.
            xy = obs[:, 8]
            near = np.abs(xy).max(axis=1) < .45
            examples = []
            for success in (True, False):
                i = int(np.flatnonzero(near & (ok == success))[0])
                examples.append({"id": i, "xyz": tr[i].tolist(), "obs": obs[i].tolist()})
            out["examples"] = examples
    (OUT / "summary.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    for name, section in out["test"].items():
        print(name, section["all"], section["dt_check"])
        for lag, row in section["lag_ms"].items():
            print(lag, {m: (r["budget"][50]["miss"], r["fixed"]["released"], r["fixed"]["miss"])
                        for m, r in row.items()})
    return out


if __name__ == "__main__":
    analyze()
