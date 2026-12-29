# Peg entry in MuJoCo

How much does a short wait change an insertion attempt? In a MuJoCo sweep of **4,000 starting states**, waiting 40 ms turned 843 failures into passes and 841 passes into failures. That is a net change of just two passes.

[Original run log](results/timing/sim.log) · [Recorded arrays](results/timing/) · [One trial in JSON](results/timing/trial_7302_51.json) · [Check the results](replays/) · [MuJoCo model](fixture.xml) · [Pilot paper](output/pdf/entry-study.pdf)

The experiment ran headlessly in MuJoCo 3.5.0. It saved numerical measurements without recording the viewer. The figures below plot those measurements. The model consists of a 4 mm square peg, a 6 mm square opening and a lateral spring and damper.

## What did the simulator measure?

The two 90 N/m test files contain **100,000 descents**. Each starting state was tested at 25 waits from 0 to 120 ms in 5 ms steps. A pass requires at least 3.5 mm of tip depth below the rim at **all three checks**, timed from the start of descent.

[Seed 7302, trial 51](results/timing/trial_7302_51.json) illustrates why timing can matter. These are three rows from the same initial state, rounded to five decimal places. The full record includes all 25 waits, the original sensor readings and lateral velocities.

| Wait | Depth at 230 ms | At 240 ms | At 250 ms | Result |
|---:|---:|---:|---:|:---|
| 0 ms | 0.00015 mm | 0.00015 mm | 0.00015 mm | Miss |
| 20 ms | 5.36246 mm | 5.66246 mm | 5.96246 mm | Pass |
| 40 ms | 0.00015 mm | 0.00015 mm | 0.00015 mm | Miss |

![Top-down plot of the measured lateral positions in trial 51, 50 ms after each descent started.](figures/timing-example.png)

Only 99 of the 4,000 starts passed at 20 ms and missed at both 0 and 40 ms. The table below shows **all** starts at those three waits. Each row uses the same initial states across columns.

| Original MuJoCo output | Starts | Passes at 0 ms | At 20 ms | At 40 ms |
|:---|---:|---:|---:|---:|
| [Seed 7302](results/timing/base_7302_90.npz) | 2,000 | 785 | 785 | 774 |
| [Seed 7303](results/timing/base_7303_90.npz) | 2,000 | 797 | 842 | 810 |
| **Total** | **4,000** | **1,582** | **1,627** | **1,584** |

## Can a controller pick when to descend?

The two-choice experiment uses the 0 and 40 ms columns of the sweep. Each rule attempts every start on the 90 N/m support. The sensor has a 20 ms delay and the controller receives no new readings during the wait.

| Timing rule | Pass rate | Misses rescued | Passes lost |
|:---|---:|---:|---:|
| Descend immediately | 39.55% | — | — |
| Always wait 40 ms | 39.60% | 843 | 841 |
| Use the predictor fitted at 40 N/m | 34.35% | 478 | 686 |
| Refit on 20 local hover trials | **60.39%** | 840.45 | 7.05 |

The last two columns compare outcomes **on the same starts** against immediate descent. The refit row averages 100 calibration batches on the same 4,000 test starts, so its counts are fractional.

On 1,575 starts both choices fail. Even a controller that knew both outcomes in advance could pass at most 2,425 of the 4,000 starts with these two choices.

The model lets the peg move laterally in the same way during hover and free descent until contact. That assumption makes hover calibration useful here and needs testing on hardware.

[Follow-up protocol and reproduction](replays/) · [Paired counts](replays/calibration.json) · [Calibration code](replays/calibration.py)

## Which descents should we attempt?

The [original pilot](output/pdf/entry-study.pdf) asks a different question. Each rule ranks 3,000 fixed trajectories at each stiffness and selects 1,500. No rule can change the descent time. The table reports **misses among the selected half** at 20 ms sensing delay. Lower is better.

![Pilot runs 61 and 9 at 40 N/m. Their last measurements look similar but only run 61 reaches the required depth.](figures/entry.png)

| Selection rule | 40 N/m | 65 N/m | 90 N/m |
|---|---:|---:|---:|
| Last reading | 66.3% | 68.5% | 66.7% |
| Worst of seven readings | 69.4% | 56.8% | 51.5% |
| Linear extrapolation | 64.2% | 65.9% | 66.3% |
| Predictor calibrated at 40 N/m | 31.4% | 50.5% | 59.9% |
| Pooled calibration at 40 and 90 N/m | 56.3% | 34.4% | 44.8% |
| Recalibration at the test stiffness | 31.4% | 26.8% | 25.0% |

![Miss rates for different fractions of attempted descents at two stiffnesses.](figures/transfer.png)

**Why does the best rule still miss one in four at 90 N/m?** Only 1,127 of the 3,000 simulated descents reach the required depth. Any method forced to select 1,500 must include at least 373 misses, even with advance knowledge of the outcomes. Recalibration yields 375 misses. This bound applies to the same fixed trajectories and selection budget. A controller that waits or moves the plug could change the outcomes.

[Two examples from the pilot](figures/entry.png) · [Methods and data format](METHODS.md) · [Model](fixture.xml) · [Simulation](simulate.py) · [Results](results/summary.json)

## Scope

This independent study isolates one part of connector insertion using a square peg on a compliant support. The peg translates along three axes. The model omits rotation, cables and latches. Simulated depth alone cannot establish physical seating, force safety or hardware performance. The paper is a working draft pending author review. It covers the selection pilot only.

## Reproduce the pilot

Tested with Python 3.12 on Linux x86-64. Simulation is headless and CPU-only. The included test records let you audit the reported rates before rerunning the simulator.

~~~sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest test_pilot
python simulate.py
python -m unittest test_pilot
~~~

The fit and test sets use separate seeds. Three stiffness settings reuse the same draws, giving 9,000 test trajectories in 3,000 matched groups. A second pass halves the integration step. To regenerate the vector figures, previews, table and paper, install Fontconfig, Liberation fonts, Poppler and Tectonic, then run the following commands.

~~~sh
python figures.py
tectonic --outdir output/pdf entry-study.tex
~~~

The paper text describes the included run. Recheck the prose after changing simulation parameters. The class file retains its original distribution notice. The [archive checks](replays/) recompute the timing results from the stored arrays. OpenAI Codex assisted with the simulation, analysis, figures, verification and draft.
