# MuJoCo run records and verification

The [timing archive](../results/timing/) contains the original simulation outputs saved on December 26, 2026. The simulator ran headlessly. It recorded observations and numerical checkpoints, with no camera frames or GUI video. The [example plot](../figures/timing-example.png) shows the x and y coordinates at the first checkpoint. The [pilot](../METHODS.md) used a different set of trials.

## Inspect the saved runs

| File | Contents |
|:---|:---|
| [sim.log](../results/timing/sim.log) | Original console output, including MuJoCo and NumPy versions. Each list counts passes in wait order. The log covers additional runs beyond this subset. |
| [base_7302_90.npz](../results/timing/base_7302_90.npz), [base_7303_90.npz](../results/timing/base_7303_90.npz) | Two 90 N/m test sets. Each has 2,000 starting states and 25 outcomes per state. |
| [base_6201_40.npz](../results/timing/base_6201_40.npz) | 800 source calibration starts at 40 N/m with 25 waits each. |
| [calib_8401_90.npz](../results/timing/calib_8401_90.npz) | 100 batches of 50 hover histories and clean lateral targets. The local fit uses the first 20 histories of each batch and adds target noise with seed 8402. |
| [SHA256SUMS](../results/timing/SHA256SUMS) | Checksums of the four original arrays and run log, computed when added to this repository. |
| [trial_7302_51.json](../results/timing/trial_7302_51.json) | Readable export of row 51, including all 25 waits. The archive check compares every value with the original array. |

The three base files use zero-based trial IDs within each seed. The first dimension indexes starts. The second dimension in the outcome arrays indexes the values of `wait_ms`. Lengths are in mm, velocity in mm/s and the integration step `dt` is in seconds.

- `obs_mm` contains 11 noisy x/y readings from −100 to 0 ms at 10 ms intervals.
- `xy_mm` and `v_mm_s` record lateral position and velocity 50 ms after each descent starts.
- `depth_mm` contains tip depth at 230, 240 and 250 ms after each descent starts. Positive means below the rim. Very small positive depths near zero can occur during contact with the rim.
- `ok` is true if all three depths reach 3.5 mm.

To inspect trial 51 without running MuJoCo, use NumPy from the repository root.

~~~python
import numpy as np

with np.load("results/timing/base_7302_90.npz", allow_pickle=False) as run:
    for j in (0, 4, 8):
        print(run["wait_ms"][j], run["depth_mm"][51, j], run["ok"][51, j])
~~~

## Verify the archive or rerun the simulation

The first command checks the original file hashes, recomputes the labels from measured depths, checks all 75 pass counts for the three base files against the console log and rebuilds the two-choice analysis. It needs NumPy only.

~~~sh
python replays/check_archive.py
~~~

The following commands run new simulations with the [pilot environment](../README.md#reproduce-the-pilot). The first checks seven individual rollouts against stored checkpoints. The second reruns the two-action experiment and compares its output with [calibration.json](calibration.json). Both leave the original files untouched.

~~~sh
python replays/traces.py
python replays/calibration.py
~~~

## How the calibration decision works

The controller sees seven noisy positions from −80 to −20 ms. It predicts lateral position at +50 and +90 ms, corresponding to descent now or after 40 ms. For each action it scores the larger of the two absolute predicted offsets. It chooses the smaller score and breaks ties in favor of immediate descent. It cannot abstain or take another reading.

The original predictor uses 800 simulations at 40 N/m with clean position targets. The local predictor uses 20 hover trials at 90 N/m with noisy targets. In this model, horizontal and vertical dynamics are independent before contact. A peg held above the plate can therefore supply lateral calibration targets at both horizons. Each fit uses ordinary least squares with separate weights for the two horizons and shared weights across axes. This comparison changes stiffness, sample size and target noise together.

For [trial 9 of seed 7302](calibration.json), the old fit predicts maximum offsets of 1.43 and 1.78 mm. It chooses the smaller one and descends immediately, even though both exceed the clearance. The first local refit predicts 1.22 and 0.37 mm and waits 40 ms. This case illustrates why allowing a decision to wait can change an outcome.

The [aggregate results](calibration.json) use two sets of 2,000 starts, with seeds 7302 and 7303. Both physical actions run on each start. We compare their outcomes with the same immediate-descent baseline. All 100 refits reuse those starts. The repeats measure variation across calibration samples. There are still only 4,000 distinct test starts. Only the immediate and 40 ms outcomes enter these scores. The follow-up is exploratory and uses the same simplified model as the [selection pilot](../METHODS.md).
