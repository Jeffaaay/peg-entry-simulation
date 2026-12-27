# Pilot protocol and audit notes

## Design

The simulation tests a pre-descent decision in a simplified assembly task. A rigid square peg has three translational degrees of freedom. The support applies a linear spring force relative to a randomized equilibrium, plus viscous damping. The commanded center is always the origin. The servo starts after a 100 ms observation period. Descents run open-loop in the lateral axes apart from the spring, damping and contact. No robot or competition software is required.

- The model file uses SI units. Saved lateral measurements and depths use millimeters. The simulator integrates at 0.5 ms. The outcome check repeats the entire test set at 0.25 ms, with the same starting states. A positive depth means the tip is below the rim.
- Common random numbers pair the three stiffnesses. The fit seed is 5101 and the test seed is 5102. Trial IDs start at zero within each split. Offset, Gaussian initial perturbation, velocity and Gaussian observation error are independent. Only support stiffness changes across a matched triplet. Latencies are separate views of each trajectory.
- The predictor uses ordinary least squares from seven noisy past coordinates to the clean pre-contact coordinate at 50 ms. The two axes share seven weights. The target has no decision-time role. Scores use the larger absolute predicted component because the aperture is square. The noise model has no occlusion or bias. The fitted rules assume known latency. Local calibration uses simulated ground truth that may be unavailable on hardware.
- The pooled predictor uses even calibration IDs at 40 N/m and odd IDs at 90 N/m. No initial state is duplicated within this 1,000-trial fit. The middle stiffness is unseen by the pooled fit. This is a calibration-budget comparison, not a comparison with an optimal observer.
- Score ranking uses a stable sort. Lower scores receive priority. Budgeted selection picks the first fraction of each test batch, without outcome labels. Fixed selection uses the median calibration score for each rule and latency. The last-sample, window-max, trend and transferred rules retain their 40 N/m cutoffs. The pooled and local rules use their respective calibration medians.
- The 95% percentile intervals resample 3,000 test IDs with replacement 1,000 times, using the same draw for all rules and re-ranking at 50% in each replicate. Seed 5103 is reused across stiffnesses. Intervals condition on the fitted weights, model and parameter distribution. They omit uncertainty from refitting, model mismatch and multiple comparisons.
- This is exploratory. A smaller preliminary screen used different test seeds at different stiffnesses. That motivated the matched design. The matched samples were inspected before adding the pooled comparator and expanding the integration check. No claim of preregistration or independent confirmation is made.

## Result files

The compressed JSON Lines files in [results](results/) are ordinary gzip streams. Each line is an array, in this order:

1. Test ID, shared across stiffnesses.
2. Eleven noisy x,y pairs in mm, at -100 through 0 ms in 10 ms steps.
3. Clean x,y coordinates at +50 ms in mm, used only for inspection in test data.
4. Depths at +230, +240 and +250 ms in mm.
5. Boolean depth label at 0.5 ms integration step.
6. Boolean depth label from a separate rollout at 0.25 ms.

Values in the compressed files are rounded to eight decimals. The replay test recomputes the scores and checks all reported operating points and the finer-step labels at half coverage. Calibration samples are reproducible from the seed. The summary includes coefficients, thresholds, matched comparisons, examples and all release counts. A miss is a released trajectory that fails the depth criterion. A rejected good trial would have passed despite being withheld. The percentage denominator is the released count. With zero releases the rate is undefined. All labels are simulated.

The example selection uses the first pass and first miss whose largest measured absolute offset at -20 ms is below 0.45 mm at 40 N/m. This selection deliberately illustrates opposite outcomes. It is not a prevalence estimate.

## Proposed follow-up

1. Freeze this script and define a fresh seed set before examining new outcomes. Compare against a calibrated state-space observer and a version using identified stiffness. Vary calibration budget and repeat fits.
2. Cross lateral stiffness with peg clearance, damping, friction and small rotations. Hold at least one geometry out entirely. Record maximum contact force as well as sustained depth and abstention.
3. Test fixed thresholds with measurement bias, sensor dropout and uncertain delay. Add cable and latch models before considering connector-specific claims. A physical validation study would need its own measurements and protocol.

## Sources

The simulator is described by [Todorov, Erez and Tassa](https://roboti.us/lab/papers/TodorovIROS12.pdf). [Tracy et al.](https://arxiv.org/abs/2312.09190) study connector force modeling. [Geifman and El-Yaniv](https://papers.nips.cc/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html) provide context for comparing risk at different levels of coverage. No data or assets were taken from these works.
