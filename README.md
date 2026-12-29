# Why does a peg that looks centered hit the rim?

A centered 4 mm square peg has **1 mm of clearance per side** in a 6 mm opening. Even an immediate descent leaves about 70 ms for drift after the last reading, with 20 ms of sensor delay and 50 ms of travel to the rim. What happens if we change only when it starts to descend?

[![Three synchronized MuJoCo replays. The peg hits the rim with no wait, enters after a 20 ms wait, and hits another edge after a 40 ms wait.](replays/media/timing.gif)](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/timing.mp4)

**[02 · Download timing comparison (1080p MP4)](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/timing.mp4)** · [Still frame](replays/media/timing.png) · [Replay code and trial IDs](replays/) · [Two-page working paper](output/pdf/entry-study.pdf)

The three runs above start with the same position, velocity and spring offset. With no wait, the peg reaches the rim 1.46 mm to the right of center. A 20 ms wait lets it enter. A 40 ms wait carries it too far along the other axis. The best delay depends on the starting state.

| **01 · Alignment failure** · [Preview](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/alignment.gif) · [Download MP4](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/alignment.mp4) | **03 · Calibration recovery** · [Preview](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/calibration.gif) · [Download MP4](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/calibration.mp4) |
|:---|:---|
| [![Two similar delayed readings lead to a pass and a miss.](replays/media/alignment.png)](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/alignment.gif) | [![On the stiffer support, the old predictor chooses immediate descent. The local refit waits and passes.](replays/media/calibration.png)](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/calibration.gif) |
| Both sensor readings are within 0.40 mm of center on each axis. Only one peg clears the rim. | On the same 90 N/m support, a local refit changes the decision from immediate descent to a 40 ms wait. |

All three clips replay selected **MuJoCo simulations** in slow motion. The top views show the peg footprint over the opening. A pass requires at least 3.5 mm of depth at **each** of 230, 240 and 250 ms after descent begins. The examples illustrate mechanisms. The experiments below measure how often the rules succeed.

## Can a controller pick when to descend?

In an exploratory follow-up, each rule attempts all **4,000 matched starts** on the 90 N/m support. At decision time, the controller can descend immediately or wait 40 ms. It gets no new readings during the wait. The 20 ms option in the three-way illustration is outside this two-action comparison.

| Timing rule | Pass rate | Misses rescued | Passes lost |
|:---|---:|---:|---:|
| Descend immediately | 39.55% | — | — |
| Always wait 40 ms | 39.60% | 843 | 841 |
| Use the predictor fitted at 40 N/m | 34.35% | 478 | 686 |
| Refit on 20 local hover trials | **60.39%** | 840.45 | 7.05 |

The last two columns compare outcomes **on the same starts** against immediate descent. The refit row averages 100 calibration batches on the same 4,000 test starts, so its counts are fractional.

**Why does a fixed wait change so little overall?** It saves 843 attempts and loses 841 others. On 1,575 starts neither option works, so even perfect foresight could pass at most 2,425 of 4,000 starts with these two choices.

The model lets the peg move laterally in the same way during hover and free descent until contact. That assumption makes hover calibration useful here and needs testing on hardware.

[Follow-up protocol and reproduction](replays/) · [Paired counts](replays/calibration.json) · [Calibration code](replays/calibration.py)

## Which descents should we attempt?

The [original pilot](output/pdf/entry-study.pdf) asks a different question. Each rule ranks 3,000 fixed trajectories at each stiffness and selects 1,500. No rule can change the descent time. The table reports **misses among the selected half** at 20 ms sensing delay. Lower is better.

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

The paper text describes the included run. Recheck the prose after changing simulation parameters. The class file retains its original distribution notice. For the additional timing experiment and videos, see the [replay instructions](replays/). OpenAI Codex assisted with the simulation, analysis, figures, replays and draft.
