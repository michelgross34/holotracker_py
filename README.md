# HoloTracker Python Unified V2

Guide: [doc/GUIDE_UTILISATION.md](doc/GUIDE_UTILISATION.md) et [PDF](doc/GUIDE_UTILISATION.pdf).

Placer les fichiers BMP directement dans data/film_0 (ou le dossier --dataset). Le nombre de BMP détermine la durée du film. La moyenne temporelle est retirée par division par défaut (`--mean-mode divide`) ; utiliser --no-remove-mean pour désactiver cette correction.

```powershell
python tracking_unified.py --dataset data/film_0 --out results/film_0 --tracking all
```

Ouverture numérique par défaut : 0,8. Pour les anciens benchmarks, utiliser `--remove-mean --na 1.33`.

Pour soustraire la moyenne : `--mean-mode subtract` (alias `substract`).

Seuillage adaptatif MAD actif par défaut (`--adaptive-mad`). Pour conserver un multiplicateur local fixe : `--no-adaptive-mad --mad 25`.

`--focus all` (defaut) compare les sept suivis individuels et leurs accords/fusions par paires. Pour un seul critere : `--focus arithmetic`, par exemple. Le choix et les scores sont dans `selection.csv`.

--tracking all (default) compares forward, backward and both (consensus) jointly with --focus. Use --tracking forward, backward or both to restrict. Options: --rx, --rz, --memory, --min-track, --predictor, --span, --adaptive-stop, --adaptive-step, --link-strategy. See the guide.

Predictor: --predictor 0 (default) or --predictor 1. See GUIDE_UTILISATION for all options and defaults, Locate dictionaries and selection score.

Postprocessing: --postprocess 0 disables all nine corrections; each has its own 0/1 option (default 1). See guide sections 8-11 for the complete option list, Python modules, execution order and output tables.

Les sections 7, 9, 10 et 12 du guide indiquent les fichiers Python et les fonctions responsables de chaque étape du pipeline.
