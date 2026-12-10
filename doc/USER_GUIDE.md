# HoloTracker Python - User Guide

## 1. Running the pipeline: input options

In PowerShell, change to the project directory. Put 8-bit grayscale BMP files directly in `--dataset`. The number N of BMP files determines the sequence length. Files are sorted in natural numeric order. No calibration file or ground truth is required. Python 3.11, the packages in `requirements.txt`, and a compatible NVIDIA/CUDA setup are required.

```powershell
cd E:/msna6/test_chat_on_steroid/holotracker_py
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0
```

Detailed results are saved in `results/film_0` relative to the project directory (`holotracker_py/results/film_0` from its parent directory). The final trajectory file is `holotracker_py/results/film_0/tracks.csv`.

| Option | Default | Values / purpose |
|---|---|---|
| `--dataset` | Required | Directory containing the BMP files |
| `--out` | Required | Output directory |
| `--nx` | 1024 | Width in pixels (integer >= 64) |
| `--ny` | 1024 | Height in pixels (integer >= 64) |
| `--dx` | 0.175 | XY pixel spacing, µm (> 0) |
| `--dz` | 0.5 | Z spacing, µm (> 0) |
| `--nz` | 200 | Number of planes (integer >= 25) |
| `--na` | 0.8 | Numerical aperture (0 < NA <= 1.33) |
| `--high-pass` / `--radius-off` | 15 | Rejected central FFT radius in pixels; 0 disables it |
| `--low-pass` | 0 | Outer FFT radius in pixels; 0 disables it |
| `--remove-mean` | On | Remove the temporal background |
| `--no-remove-mean` | Off | Keep the raw signal |
| `--mean-mode` | `divide` | `divide` or `subtract` |
| `--mad` | 25 | Local threshold multiplier K (integer 1 to 100) |
| `--adaptive-mad` | On | Enable adaptive subdivision |
| `--no-adaptive-mad` | Off | Use a fixed K multiplier |
| `--focus` | `all` | `all`, `variance`, `tenegrad`, `gradient`, `laplacian`, `intensity`, `arithmetic`, or `geometric` |
| `--selection` | `legacy` | `legacy` or `all`: tracking-candidate selection. `legacy` compares the arithmetic tracking with the historical arithmetic/TENEGRAD fused candidate; `all` evaluates individual, agreement, and fused candidates. `legacy` often performs best in tested cases. |

`--focus` selects the Locate criteria to compute (`all` by default). `--selection` selects the candidates to evaluate for tracking (`legacy` by default). These options are independent. `--selection all` performs an exhaustive search; `legacy` uses the historical arithmetic/TENEGRAD strategy.

The fixed optical parameters are λ = 0.660 µm and medium refractive index 1.33. All BMP files must have dimensions `nx` by `ny`. By default, Z planes range from 0 to 99.5 µm. Halving `dz` and doubling `nz` keeps approximately the same depth and doubles volume memory. CUDA indexing requires `nx*ny*nz < 2^31`.

## 2. Tracking parameters and restart options

| Option | Default | Values / purpose |
|---|---|---|
| `--tracking` / `--tracking-mode` | `both` | `both`, `all`, `forward`, or `backward` |
| `--rx` / `--search-range-xy` | 5 | XY search radius, µm (> 0) |
| `--rz` / `--search-range-z` | 5 | Z search radius, µm (> 0) |
| `--memory` | 3 | Number of missing frames allowed (integer >= 0) |
| `--min-track` | 30 | Minimum measurements after reconnection (>= 1) |
| `--predictor` | 0 | 0 = off; 1 = on |
| `--no-predictor` | Off | Alias for `--predictor 0` |
| `--span` | 5 | Positions used to estimate velocity (>= 1) |
| `--adaptive-stop` | 0 | Minimum adaptive radius, µm; 0 disables it |
| `--adaptive-step` | 0.95 | Radius reduction factor (strictly between 0 and 1) |
| `--link-strategy` | `auto` | `auto`, `recursive`, `nonrecursive`, `numba`, `hybrid`, or `drop` |
| `--reuse-dicts` | Off | Reuse existing dictionaries |
| `--dicts` | None | Dictionary path; requires `--reuse-dicts` |
| `--help` / `-h` | Off | Show all options |

**Tracking direction.** `forward` processes frames in chronological order. `backward` processes them in reverse, then restores the original frame indices. `both` (the default) runs both directions and keeps only links shared by both runs in the consensus. `all` computes all three candidates (`both`, `forward`, and `backward`), scores them, and keeps the best; the final result may therefore be a one-direction track rather than the consensus.

**Predictor.** With `--predictor 1`, the search is centered on a position predicted by linear regression over recent positions (up to `--span`). With the default value 0, TrackPy uses the last position. `--span` also affects reconnection when the predictor is off. The radii define an ellipsoidal gate; `--memory` allows a particle to be recovered after a gap. `--min-track` is capped at the number N of frames.

**Adaptive TrackPy search.** This is separate from adaptive MAD localization. If a subnet is too dense, a positive `--adaptive-stop` smaller than `min(rx,rz)` allows the radii to be reduced by `--adaptive-step`. `--link-strategy` selects the subnet solver; `drop` may discard ambiguous links. Other pipeline correction thresholds are independent of these options.

The ten post-processing options and their defaults are listed in Section 8.

## 3. Command examples

**Full run with default parameters:**

```powershell
python tracking_unified.py --dataset data/film_0 --out results/film_0
```

**Different dimensions and reconstruction spacing:**

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_geometry --nx 512 --ny 384 `
    --dx 0.35 --dz 1 --nz 100
```

**Keep the raw background, or subtract the mean:**

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_raw --no-remove-mean
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_sub --mean-mode subtract
```

**Fixed threshold and adjusted numerical aperture:**

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_fixed --mad 25 --no-adaptive-mad --na 0.9
```

**One criterion, forward tracking, predictor enabled:**

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_arith --focus arithmetic --tracking forward `
    --rx 3 --rz 5 --memory 2 --min-track 20 --predictor 1
```

**Exhaustive tracking-candidate selection (non-default):**

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_selection_all --selection all
```

**Rerun tracking without optical reconstruction (default dictionaries):**

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_retrack --predictor 1 --reuse-dicts `
    --dicts results/film_0/loc_film_bruit_fond_plat_mean_adaptive_balanced
```

Use the same film and localization parameters that produced the dictionaries. The BMP files are still needed for refocusing. Any change to optical parameters or MAD requires compatible dictionaries. Use a new output directory to preserve previous results. Older protocols without fingerprints cannot be reused. For optical settings from older benchmarks, use `--remove-mean --mean-mode divide --na 1.33` (the current automatic tracking has changed).

## 4. Dictionaries produced by Locate

`reconstruct_common.py` performs localization (Locate) and writes dictionaries with `save`. It calls functions from `geometry.py`, `historical/CCL3D.py`, and `adaptive_ccl.py`. A dictionary is a CSV table of independent detections, with one row per connected component retained in a hologram. It is not yet a trajectory: particle indices are local to each frame.

| `--focus` option | CSV filename (without `.csv`) |
|---|---|
| `variance` | `SUM_OF_VARIANCE` |
| `tenegrad` | `TENEGRAD` |
| `gradient` | `SUM_OF_GRADIENT` |
| `laplacian` | `SUM_OF_LAPLACIAN` |
| `intensity` | `SUM_OF_INTENSITY` |
| `arithmetic` | `MEAN_ARITH_ALL` |
| `geometric` | `MEAN_GEO_ALL` |
| `all` (default) | All seven files above |

Let A be the reconstructed field amplitude in a plane, M the local 9×9 mean, gx and gy its Sobel derivatives, and L its discrete Laplacian. The five maps are V = M[(A-M[A])²], T = M[sqrt(gx²+gy²)], G = M[gx²+gy²], P = M[L²], and I = M[A²]. The combined maps are the arithmetic mean (V+T+G+P+I)/5 and the geometric mean exp(mean of the five map logarithms + 10^-10). The maps are not individually normalized. The two means combine focusing volumes BEFORE segmentation; they do not combine lists of positions.

| Column | Contents |
|---|---|
| `frame` | Frame index, 0 to N-1 |
| `particle` | Detection index local to this frame |
| `x`, `y`, `z` | Criterion-weighted centroid, µm |
| `voxels` | Number of voxels in the connected component |
| `MAD` | Selected K multiplier (adaptive mode only) |
| `parent` | Initial component identifier (adaptive mode only) |

By default, `--focus all --adaptive-mad` produces 14 consolidated CSV files: seven with a fixed threshold and seven after adaptive subdivision. The directories are `loc_film_bruit_fond_plat_mean` and `loc_film_bruit_fond_plat_mean_adaptive_balanced`. Only the adaptive set is passed to tracking by default. `--no-adaptive-mad` computes and uses only the seven fixed dictionaries. With a single criterion, one CSV per set is produced. Directory names include `raw`, `mean`, or `subtract` according to normalization, and a suffix for non-standard K or focus settings.

Each directory also contains `by_frame/` (per-frame CSV files, `.done` markers, and adaptive `*_splits.csv` logs) and `protocol.json` (geometry, settings, criteria, and BMP fingerprints).

## 5. How dictionaries are selected for TrackPy

`--focus` controls localization criteria; `--selection` controls the tracking-candidate search. The defaults are `--focus all` and `--selection legacy`. `legacy` compares tracking on the arithmetic dictionary with a historical fusion built from the arithmetic and TENEGRAD dictionaries. It often performs best in tested cases, but this is not guaranteed for every dataset. `--selection all` tests individual criteria and pairwise associations, then ranks the trajectories without ground truth or a theoretical particle count.

The three candidate families below (individual dictionaries, agreements, and track fusions) describe exhaustive `--selection all` mode.

**1. Individual dictionaries.** Code: `focus_selection.py` (`select_candidates`), `tracking_simple.py` (`clean`, `link_trackpy`, `run_modes`, `consensus`, `join_fragments`, `filter_tracks`). Each of the seven CSV files is passed to TrackPy separately. Invalid points and points within a four-pixel XY border are excluded. Positions are linked using the selected radius, memory, and predictor. Fragments are reconnected and short tracks are filtered.

**2. Agreement dictionaries.** Code: `tracking_unified.py` (`accord`) and `tracking_simple.py` (`run_modes`). For each of the 21 criterion pairs, detections are matched frame by frame with the Hungarian algorithm, using a maximum XYZ distance of 1.5 µm. Only matched pairs are retained; their XYZ midpoint becomes a new detection. TrackPy processes this dictionary. This reduces isolated detections but may lose positions detected by only one criterion.

**3. Track fusion.** Code: `tracking_fusion.py` (`align`, `fuse`), called by `focus_selection.py` (`select_candidates`). Each agreement provides a track skeleton. The better-scoring individual track from the two criteria is used as the donor (historical exception: arithmetic is used for ARITH/TENEGRAD). Track matching requires spatial votes within 0.8 µm, at least 5 votes, and 80% purity. Missing positions are recovered from the donor if compatible with the track and not duplicated. Fusion occurs AFTER TrackPy calls; it is not a new dictionary passed to TrackPy.

| Candidates in `--selection all` | Per direction | With `--tracking all` |
|---|---:|---:|
| Individual tracks | 7 | 21 |
| Agreement tracks | 21 | 63 |
| Track fusions | 21 | 63 |
| Maximum total | 49 | 147 |

With `--selection all --tracking all`, forward and backward are computed only once for each individual or agreement dictionary; `both` is derived from those runs. Empty or unavailable candidates may be skipped. For example, with `--focus variance`, only that criterion is tracked in the requested directions; no multi-criterion agreement or fusion is created.

The detailed score is described on the following page. The top candidate is kept before velocity, crossing, Hermite, terminal-recovery, and refocusing corrections. In individual-criterion mode, corrections requiring multiple dictionaries are disabled. The selection score does not guarantee correct particle identity.

## 6. Selection score and tracking files

For each candidate, `tracking_unified.py` (`score`) and `focus_selection.py` (`support_score`, `select_candidates`) calculate this score before interpolation:

`S = N_measured - 12 E_internal - 2 E_boundary - 0.5 H - P`

| Term | Meaning |
|---|---|
| `N_measured` | Number of retained positions |
| `E_internal` | Unexplained endpoints inside the volume |
| `E_boundary` | Endpoints within 4 µm of a boundary |
| `H` | Number of missing positions in internal gaps |
| `P` | Multi-criterion support penalty |

Endpoints at the first or last frame are not penalized. With `--selection all --focus all`, detections from the seven dictionaries are grouped by frame, matching within 0.85 µm. Each group retains one measured position (arithmetic first, then TENEGRAD) and the number of supporting criteria. Candidate positions are matched to these groups within 1 µm. `P = N0 + 0.75 N1 + 0.25 N2`, where Nk counts positions supported by k criteria. There is no additional cost for 3 or more criteria. With `--selection legacy` or a single criterion, P = 0.

The highest-scoring candidate is selected. Ties keep the first candidate evaluated (arithmetic first; `both` before `forward` and `backward` when using `all`). This is a ground-truth-free heuristic: it favors numerous, continuous, mutually supported measurements but does not guarantee the best IDF1.

| File | Contents |
|---|---|
| `selection.csv` | Criteria, direction, scores, status, and `selected=True` for the winner |
| `selected_tracking.csv` | Selected tracks before corrections |
| `tracks.csv` | Final trajectories |
| `stages.csv` | Summary of each processing stage |
| `*_events.csv` | Accepted corrections |
| `run.json` | Settings, selected candidate, and source fingerprints |
| `frames.csv` | Frame index, filename, and BMP fingerprint |

The final `tracks.csv` contains `frame`, `trajectory` (track ID), `det_id` (unique position ID), `x,y,z` (µm), `estimated`, and `source`. Temporal estimates have `estimated=True` and a negative `det_id`. Optically measured positions have `estimated=False`. Fusion provenance columns may also be present. CSV uses commas as separators and periods as decimal marks.

## 7. Localization pipeline

1. **Read the sequence.** `geometry.py` (`bmp_paths`, `film_info`, `validate`) and `reconstruct_common.py` read and validate the BMPs. Sort the files in `--dataset`, determine N, and check `nx` and `ny`. `--dx` sets the lateral scale.
2. **Remove the temporal background.** `geometry.py` (`temporal_background`, `clean_hologram`), called by `reconstruct_common.py`, computes B(x,y), the pixelwise mean of the N holograms. By default (`--remove-mean --mean-mode divide`), use I/B. `subtract` computes I-B and shifts its minimum to zero. `--no-remove-mean` retains I. Normalization may attenuate stationary objects.
3. **Frequency filtering.** `geometry.py` (`spectral_grid`) builds the mask; `reconstruct_common.py` applies it to the 2D FFT. `--high-pass` (15 FFT pixels) rejects the central disk around k=0. Positive `--low-pass` limits the outer radius. `--na` (0.8 by default) limits spatial frequency to NA/λ in vacuum (λ = 0.660 µm). The mask also excludes evanescent waves. The filters are combined by intersection.
4. **Axial propagation.** `reconstruct_common.py` loops over Z planes and performs inverse CuPy FFTs; `geometry.py` provides kz. Multiply the filtered spectrum by exp(i*kz*z), with kz from dispersion in a medium of index 1.33. `--dz` and `--nz` set z = 0, dz, ..., (nz-1)dz.
5. **Focusing.** `reconstruct_common.py` (`maps`, `box`) computes maps; `historical/focus.py` (`focus`) provides a numerical reference check. Compute five base criteria and two means on the field amplitude. Propagation is shared; `--focus` selects which maps to use.
6. **Local MAD.** `historical/CCL3D.py` (`mailles_fond_mad`, `calc_threshold_local`) and `reconstruct_common.py` (`locate`) or `adaptive_ccl.py` (`adapt`) perform CuPy 26-connected segmentation. In 64×64×25 voxel cells (XY,Z), estimate the median b and median absolute deviation MAD. Interpolate threshold T = b + K × 1.4826 × MAD through the volume. `--mad` sets K; it is not a distance or percentage. K=25 by default; K=15 is more sensitive and K=35 more selective. Voxels above T are grouped using 26-connectivity.
7. **Automatic adjustment.** `adaptive_ccl.py` (`adapt`, `split_candidates`, `choose`) examines components of at least 50 voxels whose Z extent reaches 2 µm or XY extent reaches 0.8 µm. `--adaptive-mad` raises local K in steps of 5, up to 100. A split into 2 to 4 cores is accepted if the cores have at least 18 voxels, are separated and contrasted, and persist at the next threshold. The first accepted threshold is used; otherwise the original component remains. `--no-adaptive-mad` keeps K fixed, while median and MAD remain local.
8. **Centroids.** `historical/CCL3D.py` (`CCA_CUDA_float`) creates initial components; `adaptive_ccl.py` (`split_candidates`) creates child components; `reconstruct_common.py` (`save`) writes CSVs. Each component provides a criterion-weighted position in µm and its voxel count. The dictionaries in Section 4 are saved.
9. **Tracking.** `tracking_simple.py`, `tracking_unified.py`, `focus_selection.py`, and `tracking_fusion.py` select and link detections as described in Sections 5 and 6. The selected tracks then receive temporal corrections and, with `--focus all`, multi-criterion corrections and refocusing (using the same optical settings). The final result is `tracks.csv`.

The optical and tracking stages do not read theoretical positions. Interpolated positions are explicitly distinguished from measurements. Thresholds were validated on synthetic sequences; their suitability should be checked for new acquisitions.

## 8. TrackPy post-processing options

Each option below accepts 0 (off) or 1 (on); the default is 1. The options are independent and the processing order is fixed. The master switch `--postprocess 0` disables the nine corrections but keeps TrackPy, dictionary selection, and initial fragment reconnection.

| Option | Default | Purpose |
|---|---:|---|
| `--postprocess` | 1 | Master switch |
| `--velocity-correction` | 1 | Velocity continuity |
| `--crossing-correction` | 1 | Crossings |
| `--interpolation` | 1 | Hermite interpolation |
| `--terminal-recovery` | 1 | Endpoints |
| `--branch-repair` | 1 | Spurious branch (*) |
| `--low-refocus` | 1 | Low Z (*) |
| `--iterative-recovery` | 1 | Iterative extension (*) |
| `--isolated-correction` | 1 | Isolated points (*) |
| `--edge-refocus` | 1 | Edge refocusing (*) |

(*) These five operations require `--focus all`. If only one criterion is selected, they do not run even when set to 1.

Disable velocity correction and edge refocusing while retaining the other corrections:

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_test --velocity-correction 0 --edge-refocus 0
```

Keep the selected tracking result without any subsequent corrections:

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_trackpy --postprocess 0
```

To isolate a correction, use `--reuse-dicts` with the same localization parameters and a distinct `--out` directory. `--interpolation 0` disables only Hermite interpolation: crossing correction and terminal recovery may still add estimated points. To add no temporal estimates, also disable `--crossing-correction` and `--terminal-recovery`.

## 9. Temporal correction order (1-4)

Input: `selected_tracking.csv`, chosen by `focus_selection.py` and `tracking_unified.py` after `tracking_simple.py` tracking and `tracking_fusion.py` fusion. It contains only selected measured positions before post-processing. Track IDs may change in later stages.

**1. Velocity-vector continuity.** `tracking_velocity.py` (`repair_velocity`) fits five positions around a join. If an angle break reaches 60 degrees, it searches for two free internal endpoints. Both new joins must have angles <= 40 degrees, speed <= 4.5 µm/frame, cost improvement >= 2, and ambiguity margin >= 0.75. The correction reassigns fragments without changing their coordinates or number of measurements.

Outputs: `velocity_continuity.csv`, `velocity_continuity_events.csv` (accepted joins), and `velocity_candidates.csv` (examined joins: a,b,c fragment IDs, join frames, angles, costs, gain, eligibility). Events are per reconnection, not per position.

**2. Crossings.** `tracking_fusion.py` (`resolve`) searches for a 2-to-12-frame gap associated with a nearby track. It linearly predicts between anchors on either side, then reassigns existing measurements by matching. Distance must be <= 0.85 µm and the difference between the two hypotheses >= 0.55 µm. Ambiguous assignments are replaced by explicit estimates.

Outputs: `crossings.csv` and `crossings_events.csv` (`left`/`right` tracks, `first`/`last` time window, `removed` measurements removed before reassignment, `mode`, and `method`).

**3. Hermite interpolation.** `tracking_simple.py` (`complete`) fills internal gaps of 1 to 20 frames with a cubic curve between bounding positions. Slopes come from neighboring positions and are limited to 2.5 µm/frame. Existing measurements are not smoothed. Points outside the volume are rejected.

Outputs: `hermite.csv` and `hermite_events.csv` (new interpolated positions with coordinates, `frame`, `trajectory`, `det_id`, `source`, and `estimated`). Negative estimate IDs are renumbered to remain unique.

**4. Terminal recovery.** `tracking_terminal_gaps.py` (`extend`) and `tracking_last_gaps.py` (`pool`) make two linear predictions from 5 and 8 measurements. They search up to 8 frames at the beginning and end, within the film and volume. Models must agree; a measured candidate must be within <= 1.25 µm of the prediction, with support from two criteria or distance <= 0.65 µm. At most two consecutive estimates may be accepted inside the volume, under stricter conditions.

Outputs: `terminal.csv` and `terminal_events.csv` (`trajectory`, `frame`, `source`, `model_spread` between the predictions in µm, and regression residual `fit_rms` in µm).

The multi-criterion pool groups detections by frame within 0.85 µm and retains one measured position plus the criteria supporting it. It is an in-memory dictionary, not an additional CSV.

## 10. Multi-criterion corrections (5-9)

These operations use all seven Locate dictionaries. The two refocusing operations reread the BMPs using the optical settings from the initial calculation.

**5. Persistent spurious branch.** `tracking_branch_repair.py` (`dictionary`, then `repair`, reverse mode) builds an in-memory arithmetic/TENEGRAD agreement dictionary within 0.85 µm. Quality Q is the square root of the product of voxel counts. It searches for an isolated alternative branch with Q >= 350 and Q >= 4 max(Q_current,50), across at least three suspicious positions. It selects a branch in reverse order based on motion and quality. XYZ positions are replaced only if at least three changes are selected.

Outputs: `reverse.csv` and `reverse_events.csv` (`trajectory`, `frame`, `quality_before`, `quality_after`, and correction distance in µm).

**6. Low-Z refocusing.** `refocus_low_common.py` and `tracking_refocus_apply.py` examine points at z < 9 µm and some predicted extensions at z <= 12 µm, subject to valid velocity. The full field is propagated over 0-15 µm, limited to the volume, at 0.1 µm spacing; local regions use 5- and 9-pixel windows. The arithmetic maximum with a 5-pixel window must agree in Z within 1.3 µm with TENEGRAD, variance, and Laplacian. An existing measurement is corrected in Z if the discrepancy is 0.8-5 µm; XY is kept. A missing point may be added.

Outputs: `low_refocus.csv`, `low_refocus_events.csv` (`trajectory`, `frame`, `action` add/replace, `prior_z`, `new_z`); detailed `low_refocus/targets.csv`, `profiles.csv`, and `peaks.csv` are described in Section 11.

**7. Iterative extension.** `tracking_iterative_gaps.py` (`extend`) refits both motion models after each accepted position. Model spread must be <= 1.5 µm, candidate distance <= 1.25 µm, and support from at least two criteria. It stops when no unambiguous measurement is available. It does not add extrapolated points.

Outputs: `iterative.csv` and `iterative_events.csv` (`trajectory`, `frame`, `source`, `support`, `prediction_distance`, `spread`).

**8. Isolated-point correction.** `tracking_iterative_gaps.py` (`repair_isolated`) finds an axial discrepancy >= 0.6 µm with small XY discrepancy (<= 0.5 µm) over five consecutive frames. It searches for another component at least three times larger, supported by at least three criteria, that improves continuity. XYZ may be replaced.

Outputs: `isolated.csv` and `isolated_events.csv` (`trajectory`, `frame`, `source`, `support`, `old_z`, `new_z`, `old_voxels`).

**9. Edge refocusing.** `refocus_edge_common.py` searches endpoints within <= 4 µm of an XY boundary using temporal prediction, a clipped ROI, an XY disk of radius 0.8 µm, and a Z sweep of +/-5 µm at 0.1 µm steps. Three criteria must agree spatially within 1 µm, including arithmetic or TENEGRAD; relative contrast must exceed 0.08. Up to 8 positions may be added per endpoint.

Outputs: `edge_refocus.csv`, `edge_refocus_events.csv`, and `edge_refocus/` (`tracks.csv`, `peaks.csv`, `events.csv`). The root `tracks.csv` is the final validated table whether refocusing is enabled or not.

## 11. Intermediate dictionaries and stage monitoring

Each of the nine operations writes a complete trajectory snapshot, not just a list of changes. Tables use the `tracks.csv` format: `frame`, `trajectory`, `det_id`, `x`, `y`, `z`, `estimated`, `source`, and optional fusion provenance and uncertainty columns. `*_events.csv` logs only changes made at that stage. A join or crossing event may affect multiple positions. Logs remain readable when they contain no events.

| Trajectory file | State after processing |
|---|---|
| `selected_tracking.csv` | Initial selection, before corrections |
| `velocity_continuity.csv` | 1. Velocity-based joins |
| `crossings.csv` | 2. Crossings |
| `hermite.csv` | 3. Internal gaps |
| `terminal.csv` | 4. Endpoints |
| `reverse.csv` | 5. Spurious branches |
| `low_refocus.csv` | 6. Low-Z refocusing |
| `iterative.csv` | 7. Measured extension |
| `isolated.csv` | 8. Isolated points |
| `edge_refocus.csv` | 9. Edges |
| `tracks.csv` | Copy of the final table |

A disabled stage saves an unchanged copy of the preceding stage and an empty event log. `postprocess.csv` records order, option, requested value, master switch, status (`executed`, `disabled`, or `requires_focus_all`), before/after counts, estimates before/after, event count, and output filename. `executed` means the correction was called, not necessarily that any position changed. `stages.csv` also records status and counts. `run.json` records effective options and statuses.

**Additional optical dictionaries.** `low_refocus/targets.csv` (frame, trajectory, predicted or existing XYZ, `existing`), `profiles.csv` (frame, trajectory, `norm`, `window`, `method`, z, normalized focus), and `peaks.csv` (maximum XYZ, window, criterion, `relative`, `global_max`, `existing`, prior XYZ) describe low-Z targets and maxima. They are produced only when targets are examined. `edge_refocus/peaks.csv` contains local maxima, predicted XYZ, relative contrast, and `interior_peak`; `events.csv` lists accepted additions with support and prediction distance. `edge_refocus/tracks.csv` is this module's result. Optical subdirectories are not needed when their stages are disabled.

**Traceability.** `estimated=True` and negative `det_id` identify interpolations/extrapolations; `source` identifies measurement and correction origins. Each table is checked for one point per (`trajectory`, `frame`) pair and unique `det_id` values. IDs are not theoretical particle identities. Corrections are heuristic; disabling one may improve or worsen a particular film.

## 12. Python module index

The single entry point is `tracking_unified.py` (`main`). It passes optical options to `reconstruct_common.py` and refocusing modules, selects dictionaries and tracking directions, runs corrections in the order described in Sections 9 and 10, and saves each state. The functions below are those used by this pipeline.

| Python file | Functions and responsibility |
|---|---|
| `tracking_unified.py` | `main`, `accord`, `score`, `check`: orchestration, agreements, scoring, validation, and stage saving |
| `geometry.py` | `bmp_paths`, `film_info`, `temporal_background`, `clean_hologram`, `spectral_grid`: inputs, normalization, optical mask |
| `reconstruct_common.py` | GPU propagation loop; `maps`, `box`, `locate`, `save`: focusing, fixed segmentation, dictionaries |
| `cuda_runtime.py` | `cuda_dll_context`: access to installed CUDA DLLs |
| `historical/CCL3D.py` | `mailles_fond_mad`, `calc_threshold_local`, `CCA_CUDA_float`: thresholds and initial centroids |
| `historical/focus.py` | `focus`: map validation against historical code |
| `adaptive_ccl.py` | `adapt`, `split_candidates`, `choose`: component subdivision and child centroids |
| `tracking_simple.py` | `link_trackpy`, `run_modes`, `consensus`, `join_fragments`, `filter_tracks`, `complete`: tracking, reconnection, interpolation |
| `focus_selection.py` | `select_candidates`, `support_score`, `methods`: criterion and direction selection, scoring |
| `tracking_fusion.py` | `align`, `fuse`, `crossing_windows`, `resolve`: track fusion and crossings |
| `tracking_last_gaps.py` | `pool`: group optical candidates by frame |
| `tracking_velocity.py` | `repair_velocity`, `fit`, `join`: velocity-vector continuity |
| `tracking_terminal_gaps.py` | `predict`, `extend`: predictions and endpoint recovery |
| `tracking_branch_repair.py` | `dictionary`, `repair`: reverse branch correction |
| `refocus_low_common.py` | GPU script: low-Z targets, profiles, and maxima |
| `tracking_refocus_apply.py` | `repair`: validate and apply low-Z maxima |
| `tracking_iterative_gaps.py` | `extend`, `repair_isolated`: extension and isolated-point correction |
| `refocus_edge_common.py` | GPU script: optical recovery near boundaries |

Historical propagation is not used for the main calculation: FFTs run directly in `reconstruct_common.py` and the two refocusing scripts. `historical/focus.py` is used as a numerical reference for the first plane of the first frame. `tracking_unified.py` writes and checks the files in Section 11 based on these module results.

## 13. Results files: `film_0`

### 13.1. Validated configuration and final file

Updated December 9, 2026; run completed at 21:36. This appendix's settings supersede earlier defaults in the preceding sections. No code or results were changed for this documentation update.

```powershell
python -u tracking_unified.py --dataset data/film_0 --out results/film_0
```

| Option | Default / role |
|---|---|
| `--selection` | `legacy` (default): arithmetic versus arithmetic/TENEGRAD fusion; often best in tested cases. `all`: exhaustive selection. |
| `--tracking` | `both`: forward/backward consensus. Other choices: `forward`, `backward`, `all`. |
| `--focus` | `all`: seven dictionaries; otherwise one criterion. |
| `--na` / `--mad` | 1.33 (propagating waves) / 25 with adaptive MAD. |
| `--workers` | 0: automatic (8 physical cores here); 1: sequential; N: up to N processes. Two independent jobs in legacy mode. |
| `--predictor` / `--postprocess` | 0 / 1: predictor off; all nine corrections on. |

**Final file: `results/film_0/tracks.csv`**

100 holograms, 100 trajectories, 10,000 positions (9,935 measured and 65 interpolated). Thirteen isolated-point corrections. The historical result is reproduced: same IDs and sources, maximum difference 0.215 nm. Total runtime 418.25 s; selection took 10.15 s.

Rows are ordered by trajectory, then frame. Coordinates are in µm. IDs are not ground-truth IDs. The final result is at the root of `--out`, not under `edge_refocus/`.

### 13.2. Trajectory fields

| Field | Meaning |
|---|---|
| `frame` | Hologram index: 0 to 99 for `film_0` |
| `det_id` | Unique position ID; negative for temporal estimates, non-negative for optical measurements |
| `x`, `y`, `z` | Physical coordinates in the reconstructed volume, µm |
| `trajectory` | Track ID; one position per (`trajectory`, `frame`) pair |
| `source` | Provenance, e.g. `primary` (arithmetic), `accord`, `arith_recovered`, `primary_<criterion>`, `interpolated_hermite`, `end_measured_...`, `end_extrapolated`, `isolated_...` |
| `estimated` | True for temporal estimates; False for optically measured positions, possibly corrected |
| `sigma_x`, `sigma_y`, `sigma_z` | Optional uncertainties in µm. Empty in `film_0`; Hermite computes none. |
| `arith_id`, `accord_id` | Optional fusion provenance: donor and agreement IDs; -1 or empty when not applicable. Absent from final `film_0` file. |

**Provenance of the 10,000 final positions**

| Source | Positions |
|---|---:|
| `primary` | 9,922 |
| `interpolated_hermite` | 65 |
| `isolated_SUM_OF_INTENSITY` | 11 |
| `isolated_MEAN_GEO_ALL` | 1 |
| `isolated_SUM_OF_VARIANCE` | 1 |

To extract a trajectory, select its `trajectory` ID and sort by `frame`. Do not treat the 65 interpolated positions as independent measurements.

### 13.3. The seven Locate dictionaries

`reconstruct_common.py` (`maps`, `locate`, `save`) and `adaptive_ccl.py` (`adapt`) create one file per criterion in both `loc_film_bruit_fond_plat_mean` (fixed) and `loc_film_bruit_fond_plat_mean_adaptive_balanced` (adaptive). Counts below are aggregated for `film_0`.

| CSV | Criterion; fixed / adaptive counts |
|---|---|
| `SUM_OF_VARIANCE.csv` | Local amplitude variance: 10,367 / 10,415 |
| `TENEGRAD.csv` | Sobel gradient magnitude: 9,374 / 9,382 |
| `SUM_OF_GRADIENT.csv` | Squared Sobel gradient: 10,259 / 10,313 |
| `SUM_OF_LAPLACIAN.csv` | Squared Laplacian: 10,517 / 10,554 |
| `SUM_OF_INTENSITY.csv` | Intensity (squared amplitude): 9,873 / 9,963 |
| `MEAN_ARITH_ALL.csv` | Arithmetic mean of five maps: 9,935 / 9,949 |
| `MEAN_GEO_ALL.csv` | Geometric mean of five maps: 10,037 / 10,077 |

All seven maps share one GPU propagation; the window is 9×9. Detections are connected-component centroids above the local threshold.

| Fields | Contents |
|---|---|
| `frame`, `particle` | Frame index and local detection ID (not a trajectory ID) |
| `x`, `y`, `z` | Criterion-weighted centroid, µm |
| `voxels` | Component voxel count |
| `MAD`, `parent` | Adaptive mode only: K multiplier and initial component ID |

### 13.4. Use and per-frame files

| Adaptive dictionary | Use in the legacy pipeline |
|---|---|
| `MEAN_ARITH_ALL` | Initial tracking, TENEGRAD agreement, fusion donor, branches, terminal recovery, and isolated points |
| `TENEGRAD` | Initial agreement, branches, and terminal recovery |
| `MEAN_GEO_ALL` | Terminal recovery, iterative extension, and isolated-point correction |
| `SUM_OF_GRADIENT` | Terminal recovery, iterative extension, and isolated-point correction |
| `SUM_OF_VARIANCE` | Terminal recovery, iterative extension, and isolated-point correction |
| `SUM_OF_INTENSITY` | Terminal recovery, iterative extension, and isolated-point correction |
| `SUM_OF_LAPLACIAN` | Terminal recovery and iterative extension |

Fixed dictionaries are for diagnostics; only adaptive dictionaries feed tracking by default. `--no-adaptive-mad` selects the fixed set. With all corrections enabled, all seven criteria are useful. In legacy mode, if corrections that use them are disabled, only required criteria are produced; base maps needed for the arithmetic mean are still computed.

| File under `by_frame/` | Description |
|---|---|
| `000_<criterion>.csv` to `099_<criterion>.csv` | Per-frame detections with the same fields as the aggregate CSV; 700 files per directory |
| `000_<criterion>_splits.csv` to `099_<criterion>_splits.csv` | 700 adaptive logs; `config` profile, `parent` component, `level` MAD threshold, `nchildren` cores, initial `parent_x/y/z`, and `parent_voxels` |
| `000.done` to `099.done` | Per-frame completion markers used for resuming |
| `protocol.json` at Locate root | Criteria, geometry, normalization, filters, NA, MAD profile/threshold, and BMP fingerprints |

Locate total: 2,114 CSVs (707 fixed and 1,407 adaptive). `.done` files and JSON are not included in this count.

### 13.5. Tracking and fusion dictionaries

Tracking tables use the fields in Section 13.2. Legacy mode ranks two candidates (`arith`, `fusion`); the agreement track is an intermediate. These files are present in `film_0`.

| CSV | Contents / `film_0` count |
|---|---|
| `accord.csv` | 9,379 detections (`frame`, `particle`, `x`, `y`, `z`): midpoints of TENEGRAD/arithmetic pairs within XYZ distance <= 1.5 µm |
| `arith_bidirectional.csv` | 9,935 positions, 101 tracks; arithmetic TrackPy consensus followed by reconnection |
| `accord_bidirectional.csv` | 9,246 positions, 105 tracks; TrackPy consensus on the agreement dictionary |
| `fusion_candidate.csv` | 9,735 positions, 105 tracks; arithmetic/agreement fusion with `arith_id` and `accord_id` |
| `fusion_mapping.csv` | 100 rows; `arith`, `accord` track IDs, votes, total, purity, and accepted decision |
| `fusion_candidate_events.csv` | 489 recovery events in the fusion candidate, not the selected result; `action`, `trajectory`, `frame` |
| `selection.csv` | Two candidates: arith (9,879) and fusion (9,503.5); arith is selected |
| `selected_tracking.csv` | Copy of the selected 9,935 arithmetic positions before corrections |
| `selected_bidirectional.csv` | Copy of selected tracking only when selected direction is `both` |

With `--tracking all`, tracking files have `_forward`, `_backward`, and `_bidirectional` suffixes; `fusion_candidate.csv`, `fusion_mapping.csv`, and `fusion_candidate_events.csv` without a suffix are for `both`. With `--selection all`, up to 49 candidates are evaluated per direction, or 147 with `--tracking all`. Other candidates remain in memory; their scores are in `selection.csv`. `selected_fusion_mapping.csv` and `selected_fusion_events.csv` exist only if a fusion is selected.

### 13.6. Stage snapshots and logs

`tracking_unified.py` writes every complete stage and its corresponding log. A log is empty when no correction is accepted. Counts below are positions / events.

| Stage CSV (and `*_events.csv` log) | Processing and `film_0` counts |
|---|---|
| `velocity_continuity.csv` | `tracking_velocity.py`: velocity-based join exchange; 9,935 / 1 |
| `crossings.csv` | `tracking_fusion.py`: crossing correction; 9,935 / 0 |
| `hermite.csv` | `tracking_simple.py`: internal interpolation; 10,000 / 65 |
| `terminal.csv` | `tracking_terminal_gaps.py`: endpoint recovery; 10,000 / 0 |
| `reverse.csv` | `tracking_branch_repair.py`: reverse correction; 10,000 / 0 |
| `low_refocus.csv` | `refocus_low_common.py` and `tracking_refocus_apply.py`: low Z; 10,000 / 0 |
| `iterative.csv` | `tracking_iterative_gaps.py`: iterative extension; 10,000 / 0 |
| `isolated.csv` | `tracking_iterative_gaps.py`: isolated-point correction; 10,000 / 13 |
| `edge_refocus.csv` | `refocus_edge_common.py`: edge refocusing; 10,000 / 0 |
| `tracks.csv` | Validated final state; 10,000 positions |

Correction-log fields include: `velocity_continuity_events.csv` / `velocity_candidates.csv` (a,b,c tracks, join frames, old/new costs and angles, gain, prediction residuals, eligibility); `crossings_events.csv` (action, left/right, time window, removed points, mode, method); and `hermite_events.csv` (trajectory, frame, det_id, XYZ, source, estimated).

Other logs: `terminal_events.csv` (trajectory, frame, source, model spread, fit RMS); `reverse_events.csv` (quality before/after, distance); `low_refocus_events.csv` (action and prior/new Z); `iterative_events.csv` (source, support, prediction distance, spread); `isolated_events.csv` (source, support, old/new Z and voxel count); `edge_refocus_events.csv` (method, support, prediction distance).

Control files: `frames.csv` identifies the 100 BMPs by frame, filename, and SHA-256. `selection.csv` records candidates, criteria, directions, status, score, measurement/track counts, internal and boundary endpoints, holes, support penalty, and selection. In `all` mode it also has support0/1/2/3plus. `stages.csv` records status, score, counts, positions, estimates, and events. `postprocess.csv` records order, option, requested/master values, status, before/after counts, events, and output. `endpoints.csv` diagnoses endpoints with edge distance and classification.

Internal dictionaries are not exported: `tracking_last_gaps.pool` groups the seven criteria by frame (position p, point list pts, criteria m, support, primary). `tracking_branch_repair.dictionary` builds arithmetic/TENEGRAD agreement within 0.85 µm, with quality equal to the square root of the voxel-count product. Temporary tracking tables also remain in memory.

### 13.7. Refocusing and verified inventory

| File under `results/film_0/` | Fields / contents |
|---|---|
| `low_refocus/targets.csv` | `trajectory`, `frame`, XYZ, `existing`: existing or predicted target |
| `low_refocus/profiles.csv` | `trajectory`, `frame`, `norm`, `window`, `method`, `z`, `focus`: normalized depth profile |
| `low_refocus/peaks.csv` | Candidate peaks with normalized mode, window, criterion, XYZ, relative value, global maximum, existing, prior XYZ |
| `edge_refocus/peaks.csv` | Local peaks, window, criterion, XYZ, relative contrast, predicted XYZ, `interior_peak` |
| `edge_refocus/events.csv` | Accepted additions with support and prediction distance |
| `edge_refocus/tracks.csv` | Final snapshot from the edge module |
| `run.json` | Effective options, selection, workers, timings, Python-module fingerprints, statuses |
| `localisation_protocol.json` | Copy of the Locate protocol used for tracking |
| `pipeline.log` | Command, options, per-frame progress, candidates, stages, errors, start/end time, exit code |

Verified inventory for the latest `film_0`: 2,150 CSVs (2,114 in Locate, 33 at the root, and 3 under `edge_refocus`). No CSVs under `low_refocus` (no targets). `edge_refocus/peaks.csv` and `events.csv` are empty and have no header; root correction logs have headers. The calculation completed normally (`exit_code=0`). Backups `film_0_backup_20261209_210141` (initial calculation) and `film_0_backup_20261209_212843` (exhaustive selection, NA=0.8) are separate from the current result.

## 14. Subdirectory dictionaries

Detailed inventory of the default `film_0` run completed December 9, 2026 at 21:36. Paths below are relative to `results/film_0/`. Conditional schemas come from the Python scripts; counts were read from the generated CSV files.

### 14.1. `edge_refocus/` - edge refocusing

Module: `refocus_edge_common.py`, called after `isolated.csv`. It searches for missing terminal positions when an endpoint is within 4 µm of an XY edge. It uses velocity predictions from 5 and 8 measurements, a clipped ROI, an XY disk of radius 0.8 µm, and a Z sweep of +/-5 µm in 0.1 µm steps, limited to the volume.

| File | Role and `film_0` contents |
|---|---|
| `tracks.csv` | Complete tracks after this refocusing: 10,000 rows, 100 tracks. No additions accepted. |
| `peaks.csv` | Candidate optical maxima before selection; one row per window and criterion per search. Empty in `film_0` (no searches logged). |
| `events.csv` | Terminal positions actually added. Empty in `film_0` (no additions). |

`tracks.csv` fields: `frame`, `trajectory` (zero-based frame and track ID); `det_id` (unique position ID, negative for estimates); `x`, `y`, `z` (volume coordinates in µm); `source`, `estimated` (origin and estimate flag; optical additions use `edge_refocus_<criterion>` and `estimated=False`); optional `sigma_x/y/z` uncertainties (empty in `film_0`); optional `arith_id`, `accord_id` fusion provenance (-1 for new optical additions, if present).

The pipeline rereads and validates `edge_refocus/tracks.csv`, then writes root `edge_refocus.csv` and `tracks.csv`. The final reference file remains `results/film_0/tracks.csv`.

**`peaks.csv`: one row per explored maximum.** Fields: `trajectory`, `frame` (track/frame searched); `window` (5 or 9 pixels); `method` (`arith`, `ten`, `variance`, `gradient`, `lap`, or `intensity`); `x`, `y`, `z` (criterion maximum in µm); `relative_contrast` = (Z-profile maximum - profile median) / maximum, with a numerical denominator floor; `pred_x/y/z` (predicted XYZ in µm); `interior_peak` (True when not at the first or last Z plane searched).

**`events.csv`: accepted additions only.** Fields: `trajectory`, `frame`, `method` (selected criterion among agreeing peaks), `support` (number of distinct criteria agreeing within 1 µm), and `prediction_distance` (XYZ distance to prediction in µm).

Selection uses window 5, an interior maximum, contrast > 0.08, and at least three agreeing criteria including arithmetic or TENEGRAD. A point must be within 2.8 µm of the prediction and previous point, and at least 2 µm from existing positions. At most 8 additions per endpoint. Not every peak is accepted. With no candidates, `peaks.csv` and `events.csv` may be empty without headers, as in `film_0`; the root `edge_refocus_events.csv` keeps a stable header.

### 14.2. Locate - fixed-MAD dictionaries

Directory: `loc_film_bruit_fond_plat_mean/`. Module: `reconstruct_common.py` maps and historical thresholding/CCL. `mean` means division by the temporal mean of the holograms, not the arithmetic-mean criterion.

K=25 for all components. Local median b and robust scale 1.4826 × MAD are computed; threshold b + K × robust scale is interpolated through the volume. Components use 26-connectivity and map-weighted centroids. These tables are not adaptively subdivided.

| Aggregate CSV (100 frames) | Criterion and row count |
|---|---|
| `SUM_OF_VARIANCE.csv` | Local amplitude variance: 10,367 detections |
| `TENEGRAD.csv` | Sobel gradient magnitude: 9,374 detections |
| `SUM_OF_GRADIENT.csv` | Squared Sobel gradient: 10,259 detections |
| `SUM_OF_LAPLACIAN.csv` | Squared Laplacian: 10,517 detections |
| `SUM_OF_INTENSITY.csv` | Intensity (squared amplitude): 9,873 detections |
| `MEAN_ARITH_ALL.csv` | Arithmetic mean of five maps: 9,935 detections |
| `MEAN_GEO_ALL.csv` | Geometric mean of five maps: 10,037 detections |

Columns: `frame` (hologram 0-99), `particle` (local detection number for this frame and criterion), `x/y/z` (component's weighted centroid in µm), `voxels` (component voxel count). `by_frame/000_<criterion>.csv` to `099_<criterion>.csv` have the same columns for one frame: 700 per-frame CSVs plus 7 aggregate CSVs = 707 CSVs. There are also 100 `.done` markers. `protocol.json` describes the calculation (see Section 14.4).

These dictionaries are the reference for adaptive thresholding and are not used by default for tracking. `--no-adaptive-mad` uses the fixed set directly.

### 14.3. Locate - adaptive-MAD dictionaries

Directory: `loc_film_bruit_fond_plat_mean_adaptive_balanced/`. Modules: `reconstruct_common.py` and `adaptive_ccl.py` (`adapt`, `split_candidates`, `choose`). Starting from the same initial components, eligible clusters are examined at K=30, 35, ..., 100. The `balanced` profile requires separated, contrasted cores that persist at K+5. When a split is accepted, child centroids replace the parent centroid; otherwise the original point remains.

| Aggregate CSV (100 frames) | Detections; accepted splits; added detections; maximum K |
|---|---|
| `SUM_OF_VARIANCE.csv` | 10,415; 46; +48; K=90 |
| `TENEGRAD.csv` | 9,382; 8; +8; K=45 |
| `SUM_OF_GRADIENT.csv` | 10,313; 54; +54; K=85 |
| `SUM_OF_LAPLACIAN.csv` | 10,554; 37; +37; K=95 |
| `SUM_OF_INTENSITY.csv` | 9,963; 89; +90; K=95 |
| `MEAN_ARITH_ALL.csv` | 9,949; 14; +14; K=75 |
| `MEAN_GEO_ALL.csv` | 10,077; 37; +40; K=90 |

Aggregate and per-frame columns: `frame`, `particle` (frame and local detection ID); `x/y/z` (weighted centroid of unsplit parent or child core, µm); `voxels` (retained component size); `MAD` (local K multiplier, 25 if unchanged, raised K if split); `parent` (initial connected-component index for this frame and criterion; multiple children can share a parent).

These are the seven dictionaries actually used by the default legacy pipeline. ARITH and TENEGRAD make the two initial candidates; other criteria support later corrections. `particle` is not a track ID and must not be used to link frames.

### 14.4. Locate - per-frame files and protocol

| Filename | Contents |
|---|---|
| `by_frame/000_<criterion>.csv` to `099_<criterion>.csv` | 700 adaptive CSVs with the eight fields in Section 14.3 |
| `by_frame/000_<criterion>_splits.csv` to `099_<criterion>_splits.csv` | 700 split logs; one row per split parent, with a header even when there are no splits |
| `by_frame/000.done` to `099.done` | 100 per-frame completion markers (not CSV) |
| `protocol.json` | Reconstruction and provenance metadata (not CSV) |

Adaptive `*_splits.csv` columns: `config` (profile, `balanced` by default); `parent` (initial component index for frame and criterion); `level` (K multiplier used for the split); `nchildren` (number of cores, detections gained = nchildren - 1); `parent_x/y/z` (pre-split centroid in µm); `parent_voxels` (initial component size).

`protocol.json` in each Locate directory records `methods` (criteria); `NX`, `NY`, `NZ`, `DX`, `DZ` (geometry); `window`; initial `MAD`; optical `high_pass`, `low_pass`, `na`, `normalization`; `nframes`, `files` (BMP count and indices, names, SHA-256); historical film name; connectivity 26; `truth_used_for_detection: false`; and threshold mode, adaptive profile, and adaptive levels.

Inventory: 1,407 adaptive CSVs (7 aggregate, 700 per-frame, 700 split logs) + 707 fixed CSVs = 2,114. Fixed and adaptive dictionaries are separate; aggregate files concatenate per-frame files and contain no tracking.

### 14.5. `low_refocus/` - targets and profiles

Module: `refocus_low_common.py`, called on `reverse.csv`. It searches existing positions with Z < 9 µm and predicted endpoints with Z <= 12 µm, subject to valid velocity. The full field is propagated from 0 to 15 µm (limited by the volume) at 0.1 µm steps. A local region is centered on each target, with an XY disk of radius 0.5 µm.

`targets.csv` lists targets before refocusing: `trajectory`, `frame`, `x/y/z` (existing or predicted position in µm), and `existing` (True for an existing point, False for a predicted endpoint).

`profiles.csv` stores axial focusing profiles: `trajectory`, `frame`, `norm` (optical normalization: `mean`/division, `subtract`, or `raw`), `window` (5 or 9 pixels), `method` (`intensity`, `ten`, `arith`, `lap`, or `var`), `z` (plane depth, µm), and `focus` (maximum in the XY disk for this plane, divided by the global maximum of the same criterion and window profile).

Profiles contain one row per depth, criterion, window, and target. At the nominal 151 planes, this is 1,510 rows per target (151 × 5 criteria × 2 windows). None of these files exists in the latest `film_0`: the script reported `NO_REFOCUS_TARGETS`. The directory is empty, but the stage is enabled; this is not an error.

### 14.6. `low_refocus/` - peaks and validation

`peaks.csv` lists candidate profile maxima: `trajectory`, `frame`, `norm`, `window`, `method`; `z`, `x`, `y` (peak depth and XY maximum in µm); `relative` (candidate peak divided by the profile global maximum); `global_max` (True for the always-included global maximum); `existing` (whether the target position existed); `prior_z`, `prior_x`, `prior_y` (initial or predicted coordinates).

Secondary peaks use a minimum prominence of 1.5% of the profile global maximum. The global maximum is included even at the profile edge.

Validation: `tracking_refocus_apply.py` uses global maxima with window 5 and requires arithmetic, TENEGRAD, variance, and Laplacian depths to agree within 1.3 µm. An existing measurement may be corrected in Z only (discrepancy 0.8-5 µm); a missing position may be added if compatible with the prediction and other tracks.

The validation module does not create `low_refocus/tracks.csv`. Accepted results are in root `low_refocus.csv` and `low_refocus_events.csv` under `--out`. The log contains `trajectory`, `frame`, `action`, `prior_z`, `new_z`. No correction occurred in `film_0`.

**Summary of the four `film_0` subdirectories**

| Subdirectory | CSV files present |
|---|---:|
| `edge_refocus` | 3 (2 empty) |
| `loc_film_bruit_fond_plat_mean` | 707 |
| `loc_film_bruit_fond_plat_mean_adaptive_balanced` | 1,407 |
| `low_refocus` | 0 (no targets) |

Subdirectory total: 2,117 CSVs; with 33 CSVs at the root, 2,150 overall. Inventory verified without changing results or code.
