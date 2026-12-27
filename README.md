# Does a centered plug stay aligned until contact?

A MuJoCo experiment on how sensing delay and lateral stiffness affect the decision to start a descent.

[Two-page working paper](output/pdf/entry-study.pdf) · [Methods and data format](METHODS.md) · [Model](fixture.xml) · [Simulation](simulate.py) · [Results](results/summary.json)

![Two observed plug positions near the center lead to different simulated depths.](figures/entry.png)

Two plugs look centered at the last reading. By the time they reach the opening, one has drifted onto the rim. These examples were selected for opposite outcomes. The full comparison uses 3,000 matched starting conditions across three stiffnesses.

**Scope.** This is an exploratory simulation of a square peg on a compliant support. A pass means at least 3.5 mm penetration at 230, 240 and 250 ms. The model omits rotation, a cable and a latch. It does not establish physical connector seating, safe force or hardware performance. The paper is a working draft, with author review pending.

## What changed when the support got stiffer?

At 20 ms sensing delay, each rule selects its best 1,500 of 3,000 simulated descents. Each cell gives the percentage of selected descents that miss the depth criterion. Lower is better.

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

The next question is whether a controller can decide when to wait, reobserve or realign, with a time limit and without access to future positions. An online controller also needs a separate test of how much calibration it requires. The offline ranking uses all candidates in a batch. Fixed-threshold results are provided separately.

## Reproduce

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

The paper text describes the included run. Recheck the prose after changing simulation parameters. The class file retains its original distribution notice. OpenAI Codex assisted with the simulation, analysis, figures and draft.
