# Replaying the insertion trials

Each film follows simulated motion from 100 ms before the decision until 250 ms after the last descent begins. The camera is a custom orthographic rendering of the [MuJoCo fixture](../fixture.xml). The gold peg, brushed finish, engraved scale and lighting are visual aids. They add no forces or geometry to the simulation.

| Replay | Seed and zero-based trial | Wait | Minimum of three depths |
|:---|:---|:---|:---|
| [01 · Alignment](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/alignment.gif) · [MP4](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/alignment.mp4) · [still](media/alignment.png) | 5102 · 61 and 9, at 40 N/m | Both 0 ms | 5.38 and 0.00 mm |
| [02 · Timing](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/timing.gif) · [MP4](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/timing.mp4) · [still](media/timing.png) | 7302 · 51, at 90 N/m | 0, 20 and 40 ms | 0.00, 5.36 and 0.00 mm |
| [03 · Calibration](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/calibration.gif) · [MP4](https://raw.githubusercontent.com/Jeffaaay/peg-entry-simulation/main/replays/media/calibration.mp4) · [still](media/calibration.png) | 7302 · 9, at 90 N/m | 0 and 40 ms | 0.00 and 5.38 mm |

The clips deliberately show contrasting outcomes. Trial IDs are local to each seed. The two trials numbered 9 are unrelated. The first pair comes from the [pilot examples](../results/summary.json). The other examples are from a separate timing experiment.

## Reading the frames

- The clock shows simulated time relative to the decision. Each panel freezes at its own end time. Playback slows near the rim. Every displayed pose comes from a 0.5 ms simulation step.
- The white square is the 6 mm opening. The gold outline is the 4 mm peg footprint. Coral marks projected overlap with the plate, which can occur while the tip is still in the air. In the first film, the mint cross stays at the last noisy sensor reading from −20 ms.
- The trace shows tip depth in millimeters against the common clock. Zero is the top of the plate. The dashed line is 3.5 mm. The white dots mark checks 230, 240 and 250 ms after each descent begins. The final number is the lowest **of those three readings**. A displayed 0.00 mm includes tiny solver penetrations rounded to two decimals.
- Near the rim, about 50 ms after descent starts, the three timing runs have lateral coordinates of (1.46, −0.02), (0.85, 0.80) and (0.20, 1.31) mm. Only the middle footprint fits within the ±1 mm clearance on both axes at that instant. The depth checks determine the outcome.

## How the calibration decision works

The controller sees seven noisy positions from −80 to −20 ms. It predicts lateral position at +50 and +90 ms, corresponding to descent now or after 40 ms. For each action it scores the larger of the two absolute predicted offsets. It chooses the smaller score and breaks ties in favor of immediate descent. It cannot abstain or take another reading.

The original predictor uses 800 simulations at 40 N/m with clean position targets. The local predictor uses 20 hover trials at 90 N/m with noisy targets. In this model, horizontal and vertical dynamics are independent before contact. A peg held above the plate can therefore supply lateral calibration targets at both horizons. Each fit uses ordinary least squares with separate weights for the two horizons and shared weights across axes. This comparison changes stiffness, sample size and target noise together.

For the selected calibration example, the old fit predicts maximum offsets of 1.43 and 1.78 mm. It chooses the smaller one and descends immediately, even though both exceed the clearance. The first local refit predicts 1.22 and 0.37 mm and waits 40 ms. This case illustrates why allowing a decision to wait can change an outcome.

The [aggregate results](calibration.json) use two sets of 2,000 starts, with seeds 7302 and 7303. Both physical actions run on each start. We compare their outcomes with the same immediate-descent baseline. All 100 refits reuse those starts. The repeats measure variation across calibration samples. There are still only 4,000 distinct test starts. The 20 ms wait in film 02 is an illustrative third rollout and does not enter the two-action scores. The follow-up is exploratory and uses the same simplified model as the [selection pilot](../METHODS.md).

## Reproduce

Run from the repository root using the [pilot environment](../README.md#reproduce-the-pilot). The numeric checks run on the CPU without a display, fonts or video encoder. The first checks the seven trajectories against saved checkpoints. The second recomputes the two-action experiment and compares it with `calibration.json`.

~~~sh
python replays/traces.py
python replays/calibration.py
~~~

For media generation, the tested Linux setup uses OpenGL 3.3 or newer with EGL, the Ubuntu Sans and Ubuntu Sans Mono variable fonts in `/usr/share/fonts/truetype/ubuntu/`, and FFmpeg with libx264. Adjust `FONT_DIR` in [render.py](render.py) if necessary. Graphics drivers and encoders can change pixels and file sizes.

~~~sh
python -m pip install Pillow==12.2.0 PyOpenGL==3.1.10
python replays/render.py
~~~

To render a single clip, add `--scene alignment`, `--scene timing` or `--scene calibration`. Use `--posters` to generate only the stills. The complete run writes three silent 15.5-second H.264 MP4s at 1920 × 1080 and 30 fps, three PNGs and three looping GIF previews to [media](media/).
