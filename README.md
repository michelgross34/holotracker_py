# HoloTracker Python Unified V2

This repository contains a modified version of the HoloTracker code. The upstream HoloTracker repository remains unchanged: [DigitalHolography/HoloTracker](https://github.com/DigitalHolography/HoloTracker).

## Modifications

1. The graphical user interface is no longer used. The program is controlled from the command line.
2. The code runs HoloTracker's Locate stage with all available localization methods and saves the resulting dictionaries in separate directories.
3. The code adjusts the MAD threshold to find settings that produce the best localization results.
4. It selects the most suitable dictionary, or combination of dictionaries, for tracking.
5. The tracking code is the same as HoloTracker's, but tracking is run in both forward and reverse time order.
6. After tracking, the trajectory file is checked to find and correct errors. The code also consults Locate logs and outputs from methods that were not used for the selected tracking dictionary. It uses these additional localization results to validate detections and recover particles that the selected method missed. Trajectory checks also use expected particle behavior: a particle (for example, a bacterium) should not suddenly disappear in the middle of a sequence unless it leaves the detection area, and it should not change direction too abruptly. Post-processing can correct velocity discontinuities, crossings, gaps, branches, isolated points, and some detections near image edges or at low Z.

## Overall approach

The main idea is to localize particles with many methods so their results can be cross-checked. The code uses this evidence to validate detections, recover missed particles, and check that the final trajectories are consistent with expected particle behavior.

## Usage

Place the BMP input frames in `data/film_0` or provide another directory with `--dataset`. The number of BMP files determines the sequence length.

```powershell
python tracking_unified.py --dataset data/film_0 --out results/film_0 --tracking all
```

By default, the temporal mean is removed using division (`--mean-mode divide`), the numerical aperture is 0.8, adaptive MAD thresholding is enabled, and `--tracking all` compares forward, backward, and consensus tracking. Use `--no-remove-mean` to keep the original signal, or `--mean-mode subtract` to subtract the temporal mean.

`--focus all` (the default) computes dictionaries for all seven localization criteria. The separate `--selection legacy` option (also the default) compares the arithmetic-only tracking candidate with the historical fusion of arithmetic and TENEGRAD; it often gives the best results in tested cases. Use `--selection all` for exhaustive candidate selection. The chosen candidate and its scores are recorded in `selection.csv`. Post-processing is enabled by default; `--postprocess 0` disables all post-tracking corrections. Each correction also has an individual command-line option.

See the [user guide](doc/USER_GUIDE.md) and [PDF guide](doc/USER_GUIDE.pdf) for all options, output files, processing steps, and defaults. Python dependencies are listed in `requirements.txt`.
