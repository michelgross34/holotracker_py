# HoloTracker Python - guide d'utilisation

## 1. Lancer le calcul : toutes les options d'entrée

Depuis PowerShell, se placer dans le répertoire du projet. Les BMP monochromes 8 bits sont directement dans --dataset. Le nombre N de fichiers BMP fixe automatiquement la longueur du film. Le tri est numérique naturel ; aucun fichier de calibration ni vérité terrain n'est nécessaire. Python 3.11, requirements.txt et NVIDIA/CUDA compatible sont requis.

```powershell
cd E:/msna6/test_chat_on_steroid/holotracker_py
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0
```

Depuis le répertoire du projet, les résultats détaillés sont enregistrés dans `results/film_0`, soit `holotracker_py/results/film_0` depuis le répertoire parent. Le fichier final des trajectoires est `holotracker_py/results/film_0/tracks.csv`.

| Option | Défaut | Valeurs / fonction |
|---|---|---|
| --dataset | Obligatoire | Dossier contenant les BMP |
| --out | Obligatoire | Dossier de résultats |
| --nx | 1024 | Largeur, pixels (entier >= 64) |
| --ny | 1024 | Hauteur, pixels (entier >= 64) |
| --dx | 0.175 | Pas XY, µm (> 0) |
| --dz | 0.5 | Pas Z, µm (> 0) |
| --nz | 200 | Nombre de plans (entier >= 25) |
| --na | 0.8 | Ouverture numérique (0 < NA <= 1,33) |
| --high-pass / --radius-off | 15 | Rayon central rejeté, pixels FFT ; 0 = off |
| --low-pass | 0 | Rayon extérieur, pixels FFT ; 0 = off |
| --remove-mean | Actif | Retirer le fond temporel |
| --no-remove-mean | Inactif | Conserver le signal brut |
| --mean-mode | divide | divide / subtract |
| --mad | 25 | Multiplicateur local K (entier 1 à 100) |
| --adaptive-mad | Actif | Subdivision adaptative |
| --no-adaptive-mad | Inactif | Multiplicateur K fixe |
| --focus | all | all / variance / tenegrad / gradient / laplacian / intensity / arithmetic / geometric |
| --selection | legacy | legacy / all : stratégie de sélection du candidat de tracking. legacy compare le suivi arithmetic au candidat fusionné arithmetic/TENEGRAD ; all évalue les candidats individuels, d'accord et fusionnés. legacy donne souvent les meilleurs résultats dans les cas testés. |

`--focus` choisit les critères Locate calculés (all par défaut). `--selection` choisit les candidats évalués pour le tracking (legacy par défaut). Ce sont deux options indépendantes. Le mode `all` de `--selection` réalise une recherche exhaustive ; le mode `legacy` suit la stratégie historique arithmetic/TENEGRAD.

Les paramètres optiques fixes sont lambda = 0,660 µm et indice du milieu 1,33. Tous les BMP doivent correspondre à nx et ny. Par défaut : plans Z de 0 à 99,5 µm. Un pas axial deux fois plus petit avec deux fois plus de plans conserve environ la même profondeur et double la mémoire des volumes. La limite d'indexation CUDA est nx*ny*nz < 2^31.

## 2. Paramètres de tracking et options de reprise

| Option | Défaut | Valeurs / fonction |
|---|---|---|
| --tracking / --tracking-mode | both | both / all / forward / backward |
| --rx / --search-range-xy | 5 | Rayon XY, µm (> 0) |
| --rz / --search-range-z | 5 | Rayon Z, µm (> 0) |
| --memory | 3 | Images manquantes tolérées (entier >= 0) |
| --min-track | 30 | Mesures minimales après reconnexion (>= 1) |
| --predictor | 0 | 0 = désactivé ; 1 = activé |
| --no-predictor | Inactif | Alias de --predictor 0 |
| --span | 5 | Positions pour estimer la vitesse (>= 1) |
| --adaptive-stop | 0 | Rayon minimal adaptatif, µm ; 0 = off |
| --adaptive-step | 0.95 | Facteur de réduction (entre 0 et 1 exclus) |
| --link-strategy | auto | auto / recursive / nonrecursive / numba / hybrid / drop |
| --reuse-dicts | Inactif | Réutiliser les dictionnaires existants |
| --dicts | Aucun | Chemin des dictionnaires ; exige --reuse-dicts |
| --help / -h | Inactif | Afficher toutes les options |

**Sens de suivi.** `forward` suit la séquence dans l'ordre chronologique. `backward` la suit en sens inverse, puis restaure les indices d'image. `both` (défaut) exécute les deux sens et ne conserve dans le consensus que les liaisons communes aux deux suivis. `all` calcule ces trois candidats (`both`, `forward`, `backward`), les compare selon leur score et retient le meilleur ; le résultat final peut donc être un suivi dans un seul sens plutôt que le consensus.

**Prédicteur.** Avec --predictor 1, la recherche est centrée sur la position prédite par régression linéaire de la vitesse sur les dernières positions (au plus --span). Avec 0 (défaut), TrackPy utilise la dernière position. --span intervient aussi dans la reconnexion, même sans prédicteur. Les rayons définissent une porte ellipsoïdale ; --memory permet de retrouver une particule après une absence. --min-track est limité au nombre N d'images.

**Recherche adaptative TrackPy.** Distincte du MAD adaptatif de localisation : en cas de sous-réseau trop dense, un --adaptive-stop positif (inférieur à min(rx,rz)) permet de réduire les rayons par --adaptive-step. Le solveur --link-strategy traite les sous-réseaux ; drop peut abandonner des liaisons ambiguës. Les autres seuils de correction du pipeline restent indépendants de ces options.

Les dix options de post-traitement sont répertoriées avec leurs valeurs possibles et défauts en section 8.

## 3. Exemples de commandes

**Calcul complet, paramètres par défaut :**

```powershell
python tracking_unified.py --dataset data/film_0 --out results/film_0
```

**Autres dimensions et pas de reconstruction :**

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_geometry --nx 512 --ny 384 `
    --dx 0.35 --dz 1 --nz 100
```

**Sans retrait du fond ; ou soustraction de la moyenne :**

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_raw --no-remove-mean
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_sub --mean-mode subtract
```

**Seuillage fixe et ouverture numérique ajustée :**

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_fixed --mad 25 --no-adaptive-mad --na 0.9
```

**Un seul critère, suivi direct, prédicteur actif :**

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_arith --focus arithmetic --tracking forward `
    --rx 3 --rz 5 --memory 2 --min-track 20 --predictor 1
```

**Sélection exhaustive des candidats de tracking (mode non-default) :**

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_selection_all --selection all
```

**Refaire le tracking sans recalcul optique (dictionnaires par défaut) :**

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_retrack --predictor 1 --reuse-dicts `
    --dicts results/film_0/loc_film_bruit_fond_plat_mean_adaptive_balanced
```

Utiliser le même film et les mêmes paramètres de localisation que lors de la production des dictionnaires. Les BMP restent requis pour les refocalisations. Toute modification optique ou du MAD exige des dictionnaires compatibles. Employer un dossier de sortie neuf pour conserver les résultats précédents. Les protocoles anciens sans empreintes ne sont pas réutilisables. Pour les réglages optiques des anciens benchmarks : --remove-mean --mean-mode divide --na 1.33 (le tracking automatique actuel a évolué).

## 4. Dictionnaires produits par Locate

Le module reconstruct_common.py réalise la localisation (Locate) et écrit les dictionnaires avec save. Il appelle les fonctions de geometry.py, historical/CCL3D.py et adaptive_ccl.py. Un dictionnaire est un tableau CSV de détections indépendantes, une ligne par composante connexe retenue dans un hologramme. Ce n'est pas encore une trajectoire : les numéros de particules sont locaux à chaque image.

| Option --focus | Nom du CSV (sans .csv) |
|---|---|
| variance | SUM_OF_VARIANCE |
| tenegrad | TENEGRAD |
| gradient | SUM_OF_GRADIENT |
| laplacian | SUM_OF_LAPLACIAN |
| intensity | SUM_OF_INTENSITY |
| arithmetic | MEAN_ARITH_ALL |
| geometric | MEAN_GEO_ALL |
| all (défaut) | Les sept fichiers ci-dessus |

Soit A l'amplitude du champ reconstruit dans un plan, M la moyenne locale 9 x 9, gx et gy ses dérivées Sobel, et L son Laplacien discret. Les cinq cartes sont V = M[(A-M[A])²], T = M[sqrt(gx²+gy²)], G = M[gx²+gy²], P = M[L²], I = M[A²]. Les deux cartes combinées sont la moyenne arithmétique (V+T+G+P+I)/5 et la moyenne géométrique exp(moyenne des cinq logarithmes des cartes + 10^-10). Ces cartes ne sont pas normalisées individuellement. Les deux moyennes combinent des volumes de focalisation AVANT la segmentation, pas des listes de positions.

| Colonne | Contenu |
|---|---|
| frame | Indice d'image, 0 à N-1 |
| particle | Indice local de détection dans cette image |
| x, y, z | Centroïde pondéré par le critère, en µm |
| voxels | Nombre de voxels de la composante connexe |
| MAD | Multiplicateur K retenu (adaptatif uniquement) |
| parent | Identifiant de la composante initiale (adaptatif uniquement) |

Par défaut, --focus all --adaptive-mad produit 14 CSV consolidés : sept au seuil fixe et sept après subdivision adaptative. Les dossiers sont loc_film_bruit_fond_plat_mean et loc_film_bruit_fond_plat_mean_adaptive_balanced. Seul le jeu adaptatif est transmis au tracking par défaut. --no-adaptive-mad ne calcule et n'utilise que les sept dictionnaires fixes. Avec un seul critère, un CSV par jeu est produit. Le nom des dossiers inclut raw, mean ou subtract selon la normalisation, et un suffixe pour les réglages non standards de K ou de focus.

Chaque dossier contient aussi by_frame/ (CSV par image, marqueurs .done, et journaux *_splits.csv pour l'adaptatif) et protocol.json (géométrie, réglages, critères et empreintes des BMP).

## 5. Comment les dictionnaires sont choisis pour TrackPy

`--focus` contrôle les critères de localisation ; `--selection` contrôle la recherche des candidats de tracking. Les deux valeurs par défaut sont `--focus all` et `--selection legacy`. Le mode legacy compare un suivi du dictionnaire arithmetic à une fusion historique construite à partir des dictionnaires arithmetic et TENEGRAD. Il donne souvent les meilleurs résultats dans les cas testés, sans garantie pour chaque jeu de données. Le mode `--selection all` teste les critères et les associations par paires, puis classe les trajectoires sans vérité terrain ni nombre théorique de particules.

Les trois familles de candidats décrites ci-dessous (dictionnaires individuels, accords et fusions) détaillent le mode exhaustif `--selection all`.

**1. Dictionnaires individuels.** Code : focus_selection.py (select_candidates), tracking_simple.py (clean, link_trackpy, run_modes, consensus, join_fragments, filter_tracks). Les sept CSV servent séparément d'entrée à TrackPy. Les points invalides et ceux de la bande XY de quatre pixels sont exclus. Les positions sont associées selon le rayon, la mémoire et le prédicteur choisis. Les fragments sont reconnectés et les pistes courtes filtrées.

**2. Dictionnaires d'accord.** Code : tracking_unified.py (accord) et tracking_simple.py (run_modes). Pour chacune des 21 paires de critères, on apparie les détections image par image par l'algorithme hongrois, avec une distance XYZ maximale de 1,5 µm. Seuls les couples appariés sont retenus ; leur milieu XYZ forme une nouvelle détection. TrackPy traite ce nouveau dictionnaire. Cela réduit les détections isolées mais peut perdre des positions visibles avec un seul critère.

**3. Fusion des suivis.** Code : tracking_fusion.py (align, fuse), appelé par focus_selection.py (select_candidates). Chaque accord constitue un squelette de trajectoires. Le suivi individuel de meilleur score des deux critères sert de donneur (exception historique : arithmétique pour ARITH/TENEGRAD). L'appariement des pistes exige des votes spatiaux à 0,8 µm, au moins 5 votes et une pureté de 80 %. Des positions manquantes sont récupérées du donneur si elles restent compatibles avec la trajectoire, sans doublon. La fusion intervient APRES les appels à TrackPy, et non comme un nouveau dictionnaire soumis à TrackPy.

| Candidats en --selection all | Par sens | Avec --tracking all |
|---|---:|---:|
| Suivis individuels | 7 | 21 |
| Suivis sur les accords | 21 | 63 |
| Fusions de suivis | 21 | 63 |
| Total maximal | 49 | 147 |

En mode --selection all avec --tracking all, forward et backward sont calculés une seule fois par dictionnaire individuel ou accord ; both est dérivé de ces deux suivis. Des candidats vides ou indisponibles peuvent être exclus. Avec --focus variance, par exemple, seul ce critère est suivi, dans les sens demandés ; ni accord ni fusion multicritère.

Le score détaillé est décrit à la page suivante. Le meilleur candidat est conservé avant les corrections de vitesse, croisements, Hermite, récupération terminale et refocalisation. En mode individuel, les corrections nécessitant plusieurs dictionnaires sont désactivées. Le score de sélection ne constitue pas une garantie d'identité correcte.

## 6. Score de sélection et fichiers de tracking

Pour chaque candidat, tracking_unified.py (score) et focus_selection.py (support_score, select_candidates) calculent le score S suivant, avant interpolation :

S = N_mesures - 12 E_int - 2 E_bord - 0,5 H - P

| Terme | Signification |
|---|---|
| N_mesures | Nombre de positions retenues |
| E_int | Extrémités inexpliquées à l'intérieur du volume |
| E_bord | Extrémités proches du bord (4 µm) |
| H | Nombre de positions manquantes dans les trous internes |
| P | Pénalité de concordance multicritère |

Les extrémités au premier ou dernier instant du film ne sont pas pénalisées. En mode --selection all, pour --focus all, les détections des sept dictionnaires sont regroupées par image, avec appariement à 0,85 µm. Chaque groupe conserve une position mesurée (priorité arithmétique puis TENEGRAD) et le nombre de critères qui le soutiennent. Les positions du candidat sont appariées à ces groupes, à 1 µm au maximum. P = N0 + 0,75 N1 + 0,25 N2, où Nk compte les positions soutenues par k critères. Aucun coût supplémentaire pour 3 critères ou plus. En mode --selection legacy ou avec un seul critère, P = 0.

Le candidat de score maximal est retenu. En cas d'égalité, le premier évalué est conservé (arithmétique en premier ; both avant forward et backward si all). Le score est une heuristique sans vérité terrain : il favorise les mesures nombreuses, continues et concordantes, mais ne garantit pas la meilleure IDF1.

| Fichier | Contenu |
|---|---|
| selection.csv | Critères, sens, scores, statut et selected=True du gagnant |
| selected_tracking.csv | Pistes sélectionnées avant corrections |
| tracks.csv | Trajectoires finales |
| stages.csv | Bilan de chaque étape |
| *_events.csv | Corrections acceptées |
| run.json | Réglages, candidat retenu et empreintes sources |
| frames.csv | Indice, nom et empreinte de chaque BMP |

Le CSV final tracks.csv contient frame, trajectory (identifiant de piste), det_id (identifiant unique de position), x,y,z (µm), estimated et source. Les estimations temporelles portent estimated=True et det_id négatif. Les positions optiquement mesurées portent estimated=False. Les colonnes de provenance de fusion peuvent aussi être présentes. CSV : virgule comme séparateur, point décimal.

## 7. Cheminement du calcul de localisation

1. **Lecture du film.** Code : geometry.py (bmp_paths, film_info, validate) et reconstruct_common.py (lecture et validation des BMP). Trier les BMP du dossier --dataset ; déterminer N, vérifier nx et ny. --dx fixe l'échelle latérale.

2. **Suppression du fond temporel.** Code : geometry.py (temporal_background, clean_hologram), appelé par reconstruct_common.py. Calculer B(x,y), moyenne pixel par pixel des N hologrammes. Par défaut (--remove-mean --mean-mode divide), utiliser I/B. Le mode subtract calcule I-B, puis décale le minimum à zéro. --no-remove-mean conserve I. La normalisation peut atténuer les objets immobiles.

3. **Filtrage fréquentiel.** Code : geometry.py (spectral_grid) pour le masque ; reconstruct_common.py pour la FFT et son application. FFT 2D ; --high-pass (15 pixels FFT) rejette le disque central k=0 ; --low-pass (0 par défaut) limite le rayon extérieur si positif. --na (0,8) limite la fréquence spatiale à NA/lambda dans le vide (lambda = 0,660 µm). Le masque exclut aussi les ondes évanescentes. Les trois filtres se combinent par intersection.

4. **Propagation axiale.** Code : reconstruct_common.py (boucle sur les plans Z et FFT inverse CuPy) ; geometry.py (spectral_grid) pour kz. Multiplier le spectre filtré par exp(i*kz*z), avec kz issu de la dispersion dans le milieu d'indice 1,33. La FFT inverse donne le champ complexe pour chaque plan. --dz et --nz fixent les positions z = 0, dz, ..., (nz-1)*dz.

5. **Focalisation.** Code : reconstruct_common.py (maps, box) ; historical/focus.py (focus) pour le contrôle numérique de référence. Calculer les cartes sur l'amplitude du champ : cinq critères de base et deux moyennes. La propagation est commune. --focus choisit les cartes à exploiter.

6. **MAD local.** Code : historical/CCL3D.py (mailles_fond_mad, calc_threshold_local) ; reconstruct_common.py (locate) ou adaptive_ccl.py (adapt) pour la segmentation 26-voisins CuPy. Dans des mailles de 64 x 64 x 25 voxels (XY,Z), estimer la médiane b et l'écart absolu médian MAD. Le seuil T = b + K x 1,4826 x MAD est interpolé dans le volume. --mad fixe K, pas une distance ni un pourcentage. K=25 par défaut ; K=15 est plus sensible, K=35 plus sélectif. Les voxels au-dessus de T sont regroupés par connexité 26.

7. **Ajustement automatique.** Code : adaptive_ccl.py (adapt, split_candidates, choose). --adaptive-mad examine les composantes d'au moins 50 voxels dont l'étendue Z atteint 2 µm ou XY atteint 0,8 µm. K est augmenté localement par pas de 5, jusqu'à 100. Une division en 2 à 4 noyaux est acceptée si les noyaux ont au moins 18 voxels, sont séparés, contrastés et persistent au seuil suivant. Le premier seuil admissible est retenu ; sinon la composante initiale reste inchangée. --no-adaptive-mad maintient K fixe, avec médiane et MAD toujours locaux.

8. **Centroïdes.** Code : historical/CCL3D.py (CCA_CUDA_float) pour les composantes initiales ; adaptive_ccl.py (split_candidates) pour les enfants ; reconstruct_common.py (save) pour les CSV. Chaque composante fournit une position pondérée par sa carte de focalisation, en µm, et sa taille en voxels. Les dictionnaires de la section 4 sont enregistrés.

9. **Tracking.** Code : tracking_simple.py (link_trackpy, run_modes, consensus, join_fragments) ; tracking_unified.py (accord, score), focus_selection.py (select_candidates, support_score), tracking_fusion.py (align, fuse). Les dictionnaires alimentent la procédure de sélection décrite sections 5 et 6. Le suivi retenu bénéficie ensuite des corrections temporelles et, avec --focus all, des corrections multicritères et refocalisations (mêmes réglages optiques). Le résultat final est tracks.csv.

Les étapes optiques et de tracking ne lisent pas les positions théoriques. Les positions interpolées sont explicitement distinguées des mesures. Les seuils ont été validés sur des films synthétiques ; leur pertinence doit être vérifiée pour de nouvelles acquisitions.

## 8. Options des corrections après TrackPy

Toutes les options de cette section prennent 0 (désactivé) ou 1 (activé). Leur valeur par défaut est 1. Elles sont indépendantes ; l'ordre de passage reste fixe. Le commutateur général --postprocess 0 désactive les neuf corrections, mais conserve TrackPy, la sélection des dictionnaires et la reconnexion initiale des fragments.

| Option | Défaut | Valeurs / fonction |
|---|---|---|
| --postprocess | 1 | 0 / 1 : interrupteur général |
| --velocity-correction | 1 | 0 / 1 : continuité des vitesses |
| --crossing-correction | 1 | 0 / 1 : croisements |
| --interpolation | 1 | 0 / 1 : Hermite |
| --terminal-recovery | 1 | 0 / 1 : extrémités |
| --branch-repair | 1 | 0 / 1 : branche parasite (*) |
| --low-refocus | 1 | 0 / 1 : faible Z (*) |
| --iterative-recovery | 1 | 0 / 1 : prolongement itératif (*) |
| --isolated-correction | 1 | 0 / 1 : points isolés (*) |
| --edge-refocus | 1 | 0 / 1 : refocalisation aux bords (*) |

(*) Ces cinq opérations nécessitent --focus all. Si un seul critère est sélectionné, elles ne sont pas exécutées, même avec la valeur 1.

Exemple : désactiver la correction de vitesse et la refocalisation aux bords, conserver les autres corrections :

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_test --velocity-correction 0 --edge-refocus 0
```

Exemple : obtenir le tracking sélectionné sans aucune correction postérieure :

```powershell
python tracking_unified.py --dataset data/film_0 `
    --out results/film_0_trackpy --postprocess 0
```

Pour isoler l'effet d'une correction, employer --reuse-dicts avec les mêmes paramètres de localisation et un dossier --out distinct. --interpolation 0 désactive seulement Hermite : les croisements et la récupération terminale peuvent encore produire des points estimés. Pour ne produire aucune estimation temporelle, désactiver aussi --crossing-correction et --terminal-recovery.

## 9. Ordre des corrections temporelles (1 à 4)

Entrée : selected_tracking.csv, choisi par focus_selection.py et tracking_unified.py après les suivis de tracking_simple.py et les fusions de tracking_fusion.py. Cette table contient uniquement les positions mesurées retenues avant post-traitement. Les identifiants de trajectoire peuvent changer lors des étapes suivantes.

**1. Continuité du vecteur vitesse.** tracking_velocity.py, repair_velocity. Régressions sur cinq positions autour d'un raccord. Si une rupture d'angle atteint 60 degrés, recherche de deux extrémités internes libres. Les deux nouveaux raccords doivent avoir des angles <= 40 degrés, vitesse <= 4,5 µm/image, gain de coût >= 2 et marge d'ambiguïté >= 0,75. La correction réaffecte les fragments sans changer leurs coordonnées ni leur nombre de mesures.

Sorties : velocity_continuity.csv, velocity_continuity_events.csv (raccords acceptés) et velocity_candidates.csv (raccords examinés : a,b,c = identifiants des trois fragments, images du raccord, angles, coûts, gain, eligible). Les événements sont un par reconnexion, non un par position.

**2. Croisements.** tracking_fusion.py, resolve. Cherche un trou de 2 à 12 images associé à une autre piste proche. Prédiction linéaire entre ancrages de part et d'autre. Réattribution des mesures présentes par appariement ; distance <= 0,85 µm et écart entre les deux hypothèses >= 0,55 µm. Les associations ambiguës sont remplacées par une estimation explicite.

Sorties : crossings.csv et crossings_events.csv (left/right : pistes, first/last : fenêtre temporelle, removed : mesures retirées de cette fenêtre avant réattribution, mode, method).

**3. Interpolation Hermite.** tracking_simple.py, complete. Remplit les trous internes de 1 à 20 images par une cubique entre les deux positions encadrantes. Pentes calculées à partir des positions voisines et limitées à 2,5 µm/image. Aucun lissage des mesures existantes. Rejet des points hors volume.

Sorties : hermite.csv et hermite_events.csv (les nouvelles positions interpolées, avec coordonnées, frame, trajectory, det_id, source et estimated). Les identifiants négatifs des estimations sont renumérotés pour rester uniques.

**4. Récupération terminale.** tracking_terminal_gaps.py, extend ; tracking_last_gaps.py, pool. Deux prédictions linéaires sur 5 et 8 mesures. Recherche jusqu'à 8 images au début et à la fin, sans sortir du film ou du volume. Les modèles doivent être compatibles ; un candidat mesuré doit se trouver à <= 1,25 µm de la prédiction, avec concordance de deux critères ou proximité <= 0,65 µm. Au plus deux estimations consécutives peuvent être acceptées à l'intérieur du volume sous des conditions plus strictes.

Sorties : terminal.csv et terminal_events.csv (trajectory, frame, source, model_spread : divergence des deux modèles en µm, fit_rms : résidu de régression en µm).

Le pool multicritère regroupe les détections par image à 0,85 µm ; il conserve une position réelle et la liste des critères qui la soutiennent. C'est un dictionnaire interne en mémoire, non un CSV supplémentaire.

## 10. Corrections multicritères (5 à 9)

Ces opérations utilisent les sept dictionnaires de Locate. Les deux refocalisations relisent les BMP avec les réglages optiques du calcul initial.

**5. Branche parasite persistante.** tracking_branch_repair.py, dictionary puis repair (mode reverse). Dictionnaire interne d'accord arithmétique/TENEGRAD à 0,85 µm, qualité Q = racine du produit des nombres de voxels. Recherche d'une branche alternative isolée, Q >= 350 et Q >= 4 max(Q_actuel,50), sur au moins trois positions suspectes. Sélection rétrograde selon mouvement et qualité. Remplacement de positions XYZ seulement si au moins trois changements sont retenus.

Sorties : reverse.csv et reverse_events.csv (trajectory, frame, quality_before, quality_after, distance de correction en µm).

**6. Refocalisation à faible Z.** refocus_low_common.py puis tracking_refocus_apply.py, repair. Examine les points z < 9 µm et certains prolongements z <= 12 µm. Repropagation du champ entier, extraction de ROI, plans 0 à 15 µm (limitée au volume), pas de 0,1 µm, fenêtres 5 et 9 pixels. Le maximum arithmétique à fenêtre 5 doit concorder en Z à 1,3 µm avec TENEGRAD, variance et Laplacien. Une mesure existante est corrigée en Z si l'écart vaut 0,8 à 5 µm ; XY est conservé. Un point manquant peut être ajouté.

Sorties : low_refocus.csv, low_refocus_events.csv (trajectory, frame, action add/replace, prior_z, new_z) ; low_refocus/targets.csv, profiles.csv et peaks.csv détaillés section 11.

**7. Prolongement itératif.** tracking_iterative_gaps.py, extend. Réajustement des deux modèles de mouvement après chaque position acceptée ; divergence <= 1,5 µm, candidat à <= 1,25 µm, support d'au moins deux critères. Arrêt dès qu'aucune mesure non ambiguë n'est disponible. Pas d'extrapolation ajoutée.

Sorties : iterative.csv et iterative_events.csv (trajectory, frame, source, support, prediction_distance, spread).

**8. Correction des points isolés.** tracking_iterative_gaps.py, repair_isolated. Sur cinq images consécutives, détecte un écart axial >= 0,6 µm avec faible écart XY (<= 0,5 µm). Recherche une autre composante, trois fois plus volumineuse, soutenue par au moins trois critères et améliorant la continuité. Les coordonnées XYZ peuvent être remplacées.

Sorties : isolated.csv et isolated_events.csv (trajectory, frame, source, support, old_z, new_z, old_voxels).

**9. Refocalisation aux bords.** refocus_edge_common.py. Extrémités à <= 4 µm d'un bord XY ; prédiction temporelle, ROI tronquée, disque XY de 0,8 µm, balayage Z de +/-5 µm au pas 0,1 µm. Concordance spatiale de trois critères à 1 µm, incluant arithmétique ou TENEGRAD ; contraste relatif > 0,08. Au plus 8 positions par extrémité.

Sorties : edge_refocus.csv, edge_refocus_events.csv et edge_refocus/ (tracks.csv, peaks.csv, events.csv). Le fichier final tracks.csv à la racine est la dernière table validée, que la refocalisation soit active ou non.

## 11. Dictionnaires intermédiaires et contrôle des étapes

Les tables de trajectoires produites par chacune des neuf opérations sont des instantanés complets (et non de simples listes de différences). Elles utilisent le format de tracks.csv : frame, trajectory, det_id, x, y, z, estimated, source, et éventuellement colonnes de provenance de fusion et d'incertitude. Les CSV *_events contiennent uniquement les événements de modification de l'étape. Un journal de raccord ou de croisement peut concerner plusieurs positions. Les journaux sont lisibles même lorsqu'ils ne contiennent aucun événement.

| Fichier de trajectoires | État après traitement |
|---|---|
| selected_tracking.csv | Sélection initiale, avant corrections |
| velocity_continuity.csv | 1. Raccords selon la vitesse |
| crossings.csv | 2. Croisements |
| hermite.csv | 3. Trous internes |
| terminal.csv | 4. Extrémités |
| reverse.csv | 5. Branches parasites |
| low_refocus.csv | 6. Refocalisation à faible Z |
| iterative.csv | 7. Prolongement mesuré |
| isolated.csv | 8. Points isolés |
| edge_refocus.csv | 9. Bords |
| tracks.csv | Copie de la dernière table |

Une étape désactivée sauvegarde une copie inchangée de l'étape précédente et un journal d'événements vide. postprocess.csv indique l'ordre, l'option, la valeur demandée, le commutateur général, le statut (executed, disabled ou requires_focus_all), les effectifs avant/après, les estimations avant/après, le nombre d'événements et le nom du fichier. executed signifie que la correction a été appelée, pas nécessairement qu'une position a changé. stages.csv contient aussi le statut et les effectifs. run.json contient les options et les statuts effectifs.

**Dictionnaires optiques complémentaires :** les fichiers low_refocus/targets.csv (frame, trajectory, XYZ prédit ou existant, existing), profiles.csv (frame, trajectory, norm, window, method, z, focus normalisé) et peaks.csv (maxima XYZ, fenêtre, critère, relative, global_max, existing, prior_x/y/z) décrivent les cibles et maxima de faible profondeur. Ils ne sont produits que si des cibles sont examinées. edge_refocus/peaks.csv contient les maxima locaux, les XYZ prédits, le contraste relatif et interior_peak ; events.csv liste les ajouts acceptés avec le support et la distance à la prédiction. edge_refocus/tracks.csv est le résultat de ce module. Les dossiers optiques ne sont pas nécessaires quand les étapes correspondantes sont désactivées.

**Traçabilité :** estimated=True et det_id négatif distinguent les interpolations/extrapolations ; source identifie l'origine des mesures et corrections. Chaque table est contrôlée pour garantir un seul point par couple trajectory/frame et des det_id uniques. Les identifiants ne sont pas des identités théoriques. Les corrections sont heuristiques ; désactiver une correction peut améliorer ou dégrader un film particulier.

## 12. Index des modules Python du pipeline

Le point d'entrée unique est tracking_unified.py (main). Il transmet les options optiques à reconstruct_common.py et aux modules de refocalisation, sélectionne les dictionnaires et les sens de suivi, appelle les corrections dans l'ordre des sections 9 et 10 et enregistre chaque état. Les fonctions indiquées ci-dessous sont celles effectivement utilisées dans ce pipeline.

| Fichier Python | Fonctions et responsabilité |
|---|---|
| tracking_unified.py | main, accord, score, check : orchestration, accords, score, contrôle et sauvegarde des étapes |
| geometry.py | bmp_paths, film_info, temporal_background, clean_hologram, spectral_grid : entrées, normalisation et masque optique |
| reconstruct_common.py | Boucle GPU de propagation ; maps, box, locate, save : focalisation, segmentation fixe et dictionnaires |
| cuda_runtime.py | cuda_dll_context : accès aux DLL CUDA installées |
| historical/CCL3D.py | mailles_fond_mad, calc_threshold_local, CCA_CUDA_float : seuils et centroïdes initiaux |
| historical/focus.py | focus : contrôle des cartes par comparaison au code historique |
| adaptive_ccl.py | adapt, split_candidates, choose : subdivision des amas et centroïdes enfants |
| tracking_simple.py | link_trackpy, run_modes, consensus, join_fragments, filter_tracks, complete : suivi, reconnexion, interpolation |
| focus_selection.py | select_candidates, support_score, methods : choix des critères, des sens et du meilleur score |
| tracking_fusion.py | align, fuse, crossing_windows, resolve : fusion des suivis et croisements |
| tracking_last_gaps.py | pool : regroupement des candidats optiques par image |
| tracking_velocity.py | repair_velocity, fit, join : continuité du vecteur vitesse |
| tracking_terminal_gaps.py | predict, extend : prédictions et récupération terminale |
| tracking_branch_repair.py | dictionary, repair : correction rétrograde des branches |
| refocus_low_common.py | Script GPU : cibles, profils et maxima à faible Z |
| tracking_refocus_apply.py | repair : validation et application des maxima à faible Z |
| tracking_iterative_gaps.py | extend, repair_isolated : prolongement et points isolés |
| refocus_edge_common.py | Script GPU : récupération optique près des bords |

La propagation historique n'est pas appelée pour le calcul principal : les FFT sont exécutées directement dans reconstruct_common.py et les deux scripts de refocalisation. historical/focus.py est utilisé comme référence de contrôle numérique lors du calcul du premier plan de la première image. Les fichiers de la section 11 sont écrits et contrôlés par tracking_unified.py, à partir des résultats de ces modules.

## 13. Fichiers de résultats : film_0

**13.1. Configuration validée et fichier final**

Mise à jour du 9 décembre 2026, calcul terminé à 21 h 36. Les réglages de cette annexe remplacent les anciens défauts indiqués dans les sections précédentes. Aucun code ni résultat n'a été modifié pour cette mise à jour documentaire.

python -u tracking_unified.py --dataset data/film_0 --out results/film_0

| Option | Valeur par défaut / rôle |
|---|---|
| --selection | legacy (défaut) : arithmétique contre fusion arithmétique/TENEGRAD ; souvent le meilleur dans les cas testés. all : sélection exhaustive. |
| --tracking | both : consensus direct/inverse. Autres : forward, backward, all. |
| --focus | all : sept dictionnaires ; sinon un critère individuel. |
| --na / --mad | 1,33 (ondes propagatives) / 25, avec MAD adaptatif. |
| --workers | 0 : automatique (8 cœurs physiques ici). 1 : séquentiel ; N : au plus N processus. Deux jobs indépendants en legacy. |
| --predictor / --postprocess | 0 / 1 : prédicteur désactivé, neuf corrections actives. |

**Fichier final : results/film_0/tracks.csv**

100 hologrammes, 100 trajectoires, 10 000 positions (9 935 mesurées, 65 interpolées). 13 corrections de points isolés. Le résultat historique est reproduit : mêmes identifiants, mêmes sources, écart maximal XYZ de 0,215 nm. Durée totale 418,25 s ; sélection 10,15 s.

Ligne par position ; tri trajectory puis frame. Les coordonnées sont en µm. Les identifiants ne sont pas ceux de la vérité terrain. Le résultat final est à la racine du dossier --out, non dans edge_refocus/.

### 13.2. Champs des trajectoires

| Champ | Signification |
|---|---|
| frame | Numéro de l'hologramme : 0 à 99 pour film_0. |
| det_id | Identifiant unique de position. Négatif pour estimation temporelle ; non négatif pour mesure optique. |
| x, y, z | Coordonnées physiques dans le volume reconstruit, en µm. |
| trajectory | Identifiant de la trajectoire ; une seule position par couple (trajectory, frame). |
| source | Provenance : primary (arithmétique), accord, arith_recovered, primary_<critère>, interpolated_hermite, end_measured_..., end_extrapolated, isolated_..., etc. |
| estimated | True si estimée temporellement ; False si issue d'une mesure optique, éventuellement corrigée. |
| sigma_x, sigma_y, sigma_z | Incertitudes éventuelles en µm. Vides dans film_0 ; aucune incertitude calculée par Hermite. |
| arith_id, accord_id | Colonnes facultatives de provenance : identifiant donneur et identifiant d'accord dans les fusions ; -1 ou vide si non applicable. Absentes du fichier final film_0. |

**Provenance des 10 000 positions du fichier final**

| Valeur source | Nombre de positions |
|---|---|
| primary | 9 922 |
| interpolated_hermite | 65 |
| isolated_SUM_OF_INTENSITY | 11 |
| isolated_MEAN_GEO_ALL | 1 |
| isolated_SUM_OF_VARIANCE | 1 |

Pour extraire une trajectoire, sélectionner son identifiant trajectory et trier par frame. Ne pas traiter les 65 interpolations comme de nouvelles mesures indépendantes.

### 13.3. Les sept dictionnaires Locate

reconstruct_common.py (maps, locate, save), adaptive_ccl.py (adapt). Un fichier par critère, dans chacun des deux dossiers loc_film_bruit_fond_plat_mean (fixe) et loc_film_bruit_fond_plat_mean_adaptive_balanced (adaptatif). Le tableau donne les effectifs agrégés observés pour film_0.

| Nom du CSV | Critère et effectifs fixe / adaptatif |
|---|---|
| SUM_OF_VARIANCE.csv | Variance locale de l'amplitude : 10 367 / 10 415. |
| TENEGRAD.csv | Amplitude du gradient de Sobel : 9 374 / 9 382. |
| SUM_OF_GRADIENT.csv | Carré du gradient de Sobel : 10 259 / 10 313. |
| SUM_OF_LAPLACIAN.csv | Carré du Laplacien : 10 517 / 10 554. |
| SUM_OF_INTENSITY.csv | Intensité (amplitude au carré) : 9 873 / 9 963. |
| MEAN_ARITH_ALL.csv | Moyenne arithmétique des cinq cartes : 9 935 / 9 949. |
| MEAN_GEO_ALL.csv | Moyenne géométrique des cinq cartes : 10 037 / 10 077. |

Les sept cartes sont issues d'une propagation GPU commune ; fenêtre 9 x 9. Les détections sont les centroïdes des composantes connexes au-dessus du seuil local.

**Champs communs et spécifiques**

| Champ | Contenu |
|---|---|
| frame, particle | Indice d'image et identifiant local de détection (pas une trajectoire). |
| x, y, z | Centroïde pondéré par le critère, en µm. |
| voxels | Nombre de voxels de la composante. |
| MAD, parent | Adaptatif uniquement : multiplicateur K utilisé et identifiant de la composante initiale. |

### 13.4. Utilisation et fichiers par image

| Dictionnaire adaptatif | Utilisation dans le pipeline legacy |
|---|---|
| MEAN_ARITH_ALL | Suivi initial, accord TENEGRAD, donneur de fusion, branches, récupération terminale et points isolés. |
| TENEGRAD | Accord initial, branches et récupération terminale. |
| MEAN_GEO_ALL | Récupération terminale, prolongement itératif et correction des points isolés. |
| SUM_OF_GRADIENT | Récupération terminale, prolongement itératif et correction des points isolés. |
| SUM_OF_VARIANCE | Récupération terminale, prolongement itératif et correction des points isolés. |
| SUM_OF_INTENSITY | Récupération terminale, prolongement itératif et correction des points isolés. |
| SUM_OF_LAPLACIAN | Récupération terminale et prolongement itératif. |

Les dictionnaires fixes servent au diagnostic ; seuls les adaptatifs alimentent le tracking par défaut. --no-adaptive-mad sélectionne les dictionnaires fixes. Avec toutes les corrections actives, les sept critères sont utiles. En legacy, si les corrections qui les utilisent sont désactivées, seuls les critères nécessaires sont produits ; les cartes de base nécessaires à la moyenne arithmétique restent calculées.

| Fichier sous by_frame/ | Description |
|---|---|
| 000_<critère>.csv à 099_<critère>.csv | Détections par image ; mêmes champs que le CSV agrégé. 700 fichiers par dossier. |
| 000_<critère>_splits.csv à 099_<critère>_splits.csv | 700 journaux adaptatifs. config = profil, parent = composante, level = seuil MAD, nchildren = noyaux, parent_x/y/z = centroïde initial, parent_voxels = taille initiale. |
| 000.done à 099.done | Marqueurs de fin par image ; permettent la reprise. |
| protocol.json (racine Locate) | Critères, géométrie, normalisation, filtres, NA, profil/seuil MAD, empreintes BMP. |

Total Locate : 2 114 CSV (707 fixes et 1 407 adaptatifs). Les fichiers .done et JSON ne sont pas inclus dans ce total.

### 13.5. Dictionnaires de tracking et fusion

Les tables de suivi utilisent les champs décrits en 13.2. Mode legacy : deux candidats classés (arith, fusion) ; le suivi d'accord est un intermédiaire. Les fichiers ci-dessous sont présents dans film_0.

| CSV | Contenu / effectif film_0 |
|---|---|
| accord.csv | 9 379 détections : frame, particle, x, y, z. Milieux des paires TENEGRAD/arithmétique à distance XYZ <= 1,5 µm. |
| arith_bidirectional.csv | 9 935 positions, 101 trajectoires ; consensus TrackPy arithmétique puis reconnexion. |
| accord_bidirectional.csv | 9 246 positions, 105 trajectoires ; consensus TrackPy du dictionnaire d'accord. |
| fusion_candidate.csv | 9 735 positions, 105 trajectoires ; fusion arithmétique/accord. Colonnes arith_id et accord_id. |
| fusion_mapping.csv | 100 lignes. arith, accord : identifiants de pistes ; votes, total, purity : appariement spatial ; accepted : décision. |
| fusion_candidate_events.csv | 489 événements de récupération dans la fusion candidate, non dans le résultat retenu. action, trajectory, frame. |
| selection.csv | 2 candidats : arith (9 879) et fusion (9 503,5). Le premier est retenu. |
| selected_tracking.csv | Copie des 9 935 positions arithmétiques sélectionnées avant corrections. |
| selected_bidirectional.csv | Copie du suivi retenu uniquement lorsque le sens sélectionné est both. |

En --tracking all, suffixes _forward, _backward et _bidirectional pour les suivis ; fusion_candidate.csv, fusion_mapping.csv et fusion_candidate_events.csv sans suffixe pour both. En --selection all, jusqu'à 49 candidats par sens, soit 147 pour --tracking all. Les autres candidats restent en mémoire, avec scores dans selection.csv. selected_fusion_mapping.csv et selected_fusion_events.csv seulement si une fusion est retenue.

### 13.6. États successifs et journaux

tracking_unified.py écrit chaque état complet et le journal correspondant. Le journal est vide si aucune correction n'est retenue. Les effectifs observés sont indiqués en fin de ligne : positions / événements.

| État CSV (et journal *_events.csv) | Traitement et effectifs |
|---|---|
| velocity_continuity.csv | tracking_velocity.py : échange de raccords selon vitesse. 9 935 / 1. |
| crossings.csv | tracking_fusion.py : correction de croisements. 9 935 / 0. |
| hermite.csv | tracking_simple.py : interpolation interne. 10 000 / 65. |
| terminal.csv | tracking_terminal_gaps.py : récupération d'extrémités. 10 000 / 0. |
| reverse.csv | tracking_branch_repair.py : correction rétrograde. 10 000 / 0. |
| low_refocus.csv | refocus_low_common.py et tracking_refocus_apply.py : faible Z. 10 000 / 0. |
| iterative.csv | tracking_iterative_gaps.py : prolongement itératif. 10 000 / 0. |
| isolated.csv | tracking_iterative_gaps.py : correction de points isolés. 10 000 / 13. |
| edge_refocus.csv | refocus_edge_common.py : refocalisation aux bords. 10 000 / 0. |
| tracks.csv | État final contrôlé. 10 000 positions. |

**Champs des journaux de corrections (I)**

| Journal | Champs et signification |
|---|---|
| velocity_continuity_events.csv ; velocity_candidates.csv | a,b,c = pistes ; left_frame,right_frame = coupure ; old_cost,old_angle ; new_cost1/2,new_angle1/2 ; gain ; old_forward/backward et new_forward/backward1/2 = résidus de prédiction ; eligible = admissibilité. |
| crossings_events.csv | action, left, right, first, last, removed, mode, method : pistes, fenêtre temporelle, points retirés et décision. |
| hermite_events.csv | trajectory, frame, det_id, x, y, z, source, estimated : positions ajoutées. |

### 13.7. Journaux, contrôles et dictionnaires internes

| Journal | Champs et signification |
|---|---|
| terminal_events.csv | trajectory, frame, source, model_spread, fit_rms : divergence des deux prédictions et résidu. |
| reverse_events.csv | trajectory, frame, quality_before, quality_after, distance : qualité optique et déplacement. |
| low_refocus_events.csv | trajectory, frame, action, prior_z, new_z : ajout ou remplacement. |
| iterative_events.csv | trajectory, frame, source, support, prediction_distance, spread. |
| isolated_events.csv | trajectory, frame, source, support, old_z, new_z, old_voxels. |
| edge_refocus_events.csv | trajectory, frame, method, support, prediction_distance. |

| Fichier de contrôle | Champs et signification |
|---|---|
| frames.csv | frame, filename, sha256 : identification des 100 BMP. |
| selection.csv | candidate, kind, criteria, direction, status, score, measured, tracks, interior_ends, boundary_ends, internal_holes, support_penalty, selection_score, selected. En all : support0/1/2/3plus. |
| stages.csv | stage, status, score, measured, tracks, interior_ends, boundary_ends, internal_holes, positions, estimated, events. |
| postprocess.csv | order, option, requested, master, status, positions_before/after, estimated_before/after, events, output. |
| endpoints.csv | trajectory, endpoint, frame, edge_distance, classification, x, y, z : diagnostic des extrémités. |

Dictionnaires internes non exportés : tracking_last_gaps.pool regroupe les sept critères par image (position p, liste pts, critères m, support et primary). tracking_branch_repair.dictionary construit l'accord arithmétique/TENEGRAD à 0,85 µm, avec qualité égale à la racine du produit des voxels. Les tables de suivi temporaires sont également conservées en mémoire.

### 13.8. Refocalisation et inventaire vérifié

| Fichier relatif à results/film_0/ | Champs et contenu |
|---|---|
| low_refocus/targets.csv | trajectory, frame, x, y, z, existing : cible existante ou prédite. |
| low_refocus/profiles.csv | trajectory, frame, norm, window, method, z, focus : profil normalisé en profondeur. |
| low_refocus/peaks.csv | trajectory, frame, norm, window, method, z, x, y, relative, global_max, existing, prior_z/x/y : maxima candidats. |
| edge_refocus/peaks.csv | trajectory, frame, window, method, x, y, z, relative_contrast, pred_x/y/z, interior_peak : maxima près des bords. |
| edge_refocus/events.csv | trajectory, frame, method, support, prediction_distance : ajouts acceptés. |
| edge_refocus/tracks.csv | Instantané final du module aux bords. |
| run.json | Options effectives, sélection, workers, durées, empreintes des modules Python et statuts. |
| localisation_protocol.json | Copie du protocole Locate utilisé pour le tracking. |
| pipeline.log | Commande, options, progression par image, candidats, étapes, erreurs, heure de début/fin et code retour. |

**Inventaire vérifié sur le dernier film_0**

2 150 CSV : 2 114 dans Locate, 33 à la racine, 3 sous edge_refocus. Aucun CSV dans low_refocus (aucune cible). edge_refocus/peaks.csv et events.csv sont vides, sans en-tête ; les journaux de correction à la racine ont des en-têtes. Le calcul s'est terminé normalement (exit_code=0).

Les archives film_0_backup_20261209_210141 (calcul initial) et film_0_backup_20261209_212843 (sélection exhaustive, NA=0,8) sont distinctes du résultat actuel.

## 14. Dictionnaires des sous-répertoires

Inventaire détaillé du calcul par défaut de film_0 terminé le 9 décembre 2026 à 21 h 36. Les chemins ci-dessous sont relatifs à results/film_0/. Les schémas conditionnels sont tirés des scripts Python ; les effectifs sont relevés dans les CSV réellement produits.

**14.1. edge_refocus/ — refocalisation aux bords**

Module : refocus_edge_common.py, appelé après isolated.csv. Il recherche des positions terminales manquantes si l'extrémité est à 4 µm ou moins d'un bord XY. Il utilise les prédictions de vitesse sur 5 et 8 mesures, une ROI tronquée, un disque XY de rayon 0,8 µm et un balayage Z de ±5 µm au pas 0,1 µm, limité au volume.

| Fichier | Rôle et contenu dans film_0 |
|---|---|
| tracks.csv | Table complète des trajectoires après cette refocalisation : 10 000 lignes, 100 trajectoires. Aucun ajout accepté ici. |
| peaks.csv | Maxima optiques candidats avant décision, une ligne par fenêtre et critère pour chaque recherche. Fichier vide dans film_0 (aucune recherche enregistrée). |
| events.csv | Liste des positions terminales effectivement ajoutées. Fichier vide dans film_0 (aucun ajout). |

**tracks.csv : description des colonnes**

| Colonne | Signification |
|---|---|
| frame, trajectory | Image (indice à partir de 0) et identifiant de piste. |
| det_id | Identifiant unique de position ; négatif pour estimation. |
| x, y, z | Position XYZ en µm dans le repère du volume. |
| source, estimated | Origine de la position et indicateur d'estimation ; un ajout optique porte edge_refocus_<critère> et estimated=False. |
| sigma_x, sigma_y, sigma_z | Incertitudes éventuelles ; vides pour film_0. |
| arith_id, accord_id | Provenance facultative des fusions ; -1 pour les nouveaux ajouts optiques, si présents. |

Le pipeline relit edge_refocus/tracks.csv, le contrôle, puis écrit edge_refocus.csv et tracks.csv à la racine. Le fichier final de référence reste results/film_0/tracks.csv.

### 14.1. edge_refocus/ — maxima et événements

**peaks.csv : une ligne par maximum exploré**

| Champ | Description |
|---|---|
| trajectory, frame | Piste et image où une position est recherchée. |
| window | Taille de la fenêtre de focalisation : 5 ou 9 pixels. |
| method | arith, ten, variance, gradient, lap ou intensity. |
| x, y, z | Coordonnées du maximum du critère en µm. |
| relative_contrast | (maximum du profil Z - médiane du profil) / maximum, avec plancher numérique au dénominateur. |
| pred_x, pred_y, pred_z | XYZ prédit à partir des deux modèles temporels, en µm. |
| interior_peak | True si le maximum ne se trouve pas au premier ou dernier plan de la recherche axiale. |

**events.csv : uniquement les ajouts validés**

| Champ | Description |
|---|---|
| trajectory, frame | Piste et image de la mesure ajoutée. |
| method | Critère choisi parmi les maxima concordants. |
| support | Nombre de critères distincts en accord à moins de 1 µm. |
| prediction_distance | Distance XYZ du maximum retenu à la prédiction, en µm. |

Sélection : fenêtre 5, maximum intérieur, contraste > 0,08 ; au moins trois critères concordants, dont arith ou ten. Le point doit rester à 2,8 µm ou moins de la prédiction et du dernier point, et à 2 µm ou plus des positions déjà présentes. Au plus 8 ajouts par extrémité.

Les maxima ne sont pas tous acceptés. En l'absence de candidats, peaks.csv et events.csv peuvent être vides sans en-tête, comme dans film_0. Le journal edge_refocus_events.csv à la racine, lui, conserve un en-tête stable.

### 14.2. Locate — dictionnaires au MAD fixe

Répertoire : loc_film_bruit_fond_plat_mean/

Module : reconstruct_common.py, cartes maps, seuillage/CCL historique. Le nom mean désigne la division par la moyenne temporelle des hologrammes, et non le critère de moyenne arithmétique.

K=25 pour toutes les composantes. La médiane b et l'échelle robuste 1,4826 × MAD sont calculées localement ; seuil b + K × échelle robuste, interpolé sur le volume. Composantes connexes 26-voisins et centroïdes pondérés par la carte. Pas de subdivision adaptative dans ces tables.

| CSV agrégé (100 images) | Critère et nombre de lignes |
|---|---|
| SUM_OF_VARIANCE.csv | Variance locale de l’amplitude : 10 367 détections. |
| TENEGRAD.csv | Amplitude du gradient de Sobel : 9 374 détections. |
| SUM_OF_GRADIENT.csv | Carré du gradient de Sobel : 10 259 détections. |
| SUM_OF_LAPLACIAN.csv | Carré du Laplacien : 10 517 détections. |
| SUM_OF_INTENSITY.csv | Intensité (amplitude au carré) : 9 873 détections. |
| MEAN_ARITH_ALL.csv | Moyenne arithmétique des cinq cartes : 9 935 détections. |
| MEAN_GEO_ALL.csv | Moyenne géométrique des cinq cartes : 10 037 détections. |

| Colonne | Signification |
|---|---|
| frame | Numéro de l'hologramme (0 à 99). |
| particle | Numéro local de la détection dans cette image et ce critère. |
| x, y, z | Centroïde pondéré de la composante, en µm. |
| voxels | Nombre de voxels de la composante connexe. |

by_frame/000_<critère>.csv à 099_<critère>.csv : mêmes colonnes, mais une seule image. 700 CSV par image au total, 7 CSV agrégés, soit 707 CSV. 100 marqueurs .done. protocol.json décrit les paramètres du calcul (voir 14.4).

Ces dictionnaires servent de référence au seuillage adaptatif. Ils ne sont pas utilisés par le tracking par défaut. --no-adaptive-mad utilise directement le jeu fixe.

### 14.3. Locate — dictionnaires MAD adaptatifs

Répertoire : loc_film_bruit_fond_plat_mean_adaptive_balanced/

Modules : reconstruct_common.py et adaptive_ccl.py (adapt, split_candidates, choose). À partir des mêmes composantes initiales, les amas admissibles sont examinés à K=30,35,...,100. Profil balanced : noyaux séparés, contrastés et persistants à K+5. Si une division est validée, ses centroïdes enfants remplacent le centroïde parent. Sinon le point initial reste inchangé.

| CSV agrégé (100 images) | Effectifs, divisions acceptées et K maximal observé |
|---|---|
| SUM_OF_VARIANCE.csv | 10 415 détections ; 46 divisions ; +48 détections ; K max = 90. |
| TENEGRAD.csv | 9 382 détections ; 8 divisions ; +8 détections ; K max = 45. |
| SUM_OF_GRADIENT.csv | 10 313 détections ; 54 divisions ; +54 détections ; K max = 85. |
| SUM_OF_LAPLACIAN.csv | 10 554 détections ; 37 divisions ; +37 détections ; K max = 95. |
| SUM_OF_INTENSITY.csv | 9 963 détections ; 89 divisions ; +90 détections ; K max = 95. |
| MEAN_ARITH_ALL.csv | 9 949 détections ; 14 divisions ; +14 détections ; K max = 75. |
| MEAN_GEO_ALL.csv | 10 077 détections ; 37 divisions ; +40 détections ; K max = 90. |

**Champs des sept fichiers agrégés et des CSV par image**

| Colonne | Signification |
|---|---|
| frame, particle | Indice d'image et numéro local de détection dans la table adaptative. |
| x, y, z | Centroïde pondéré du parent non divisé ou du noyau enfant, en µm. |
| voxels | Nombre de voxels de la composante retenue. |
| MAD | Multiplicateur K du seuil local, 25 si inchangé ; K relevé si division. |
| parent | Indice de la composante connexe initiale (dans cette image et ce critère). Plusieurs enfants peuvent partager ce parent. |

Ce sont les sept dictionnaires réellement utilisés par le pipeline legacy par défaut. ARITH et TENEGRAD construisent les deux candidats initiaux ; les autres critères contribuent aux corrections ultérieures. particle n'est pas un identifiant de trajectoire et ne doit pas servir à relier des images.

### 14.4. Locate — fichiers par image et protocole

| Nom de fichier | Contenu |
|---|---|
| by_frame/000_<critère>.csv à 099_<critère>.csv | 700 CSV adaptatifs, avec les huit champs décrits en 14.3. |
| by_frame/000_<critère>_splits.csv à 099_<critère>_splits.csv | 700 journaux de subdivision : une ligne par parent effectivement divisé ; en-tête même si aucune division. |
| by_frame/000.done à 099.done | 100 marqueurs de fin de calcul par image, non CSV. |
| protocol.json | Métadonnées de reconstruction et de provenance ; non CSV. |

**Champs de *_splits.csv (adaptatif uniquement)**

| Colonne | Signification |
|---|---|
| config | Profil adaptatif, balanced par défaut. |
| parent | Indice de la composante initiale dans l'image et le critère. |
| level | Multiplicateur K retenu pour la division. |
| nchildren | Nombre de noyaux retenus ; le gain de détections est nchildren - 1. |
| parent_x, parent_y, parent_z | Centroïde initial avant division, en µm. |
| parent_voxels | Taille de la composante initiale, en voxels. |

**protocol.json (dans chacun des deux dossiers Locate)**

methods : critères ; NX, NY, NZ, DX, DZ : géométrie ; window : fenêtre ; MAD : K initial ; high_pass, low_pass, na, normalization : optique ; nframes, files : nombre de BMP et leurs indices, noms et SHA-256 ; film : nom historique ; connectivity : 26 ; truth_used_for_detection : false ; threshold_mode, adaptive_profile, adaptive_levels : mode et seuils.

Inventaire : 1 407 CSV adaptatifs (7 agrégés, 700 par image, 700 journaux) + 707 CSV fixes = 2 114 CSV. Les dictionnaires fixes et adaptatifs sont distincts ; les agrégés concatènent les fichiers par image, sans tracking.

### 14.5. low_refocus/ — cibles et profils

Module : refocus_low_common.py, appelé sur reverse.csv. Il cherche des positions existantes à Z < 9 µm et des extrémités prédites à Z <= 12 µm, avec vitesse admissible. Le champ entier est propagé sur 0 à 15 µm (limité au volume), au pas 0,1 µm. Région locale centrée sur la cible, disque XY de rayon 0,5 µm.

**targets.csv : liste des cibles avant refocalisation**

| Champ | Description |
|---|---|
| trajectory, frame | Piste et image de la cible. |
| x, y, z | Position existante ou prédite, en µm. |
| existing | True pour un point déjà présent ; False pour une position terminale prédite. |

**profiles.csv : profils axiaux de focalisation**

| Champ | Description |
|---|---|
| trajectory, frame | Piste et image de la cible. |
| norm | Normalisation optique : mean (division), subtract ou raw. |
| window | Fenêtre de focalisation 5 ou 9 pixels. |
| method | intensity, ten, arith, lap ou var. |
| z | Profondeur du plan en µm. |
| focus | Maximum dans le disque XY pour ce plan, divisé par le maximum global du profil du même critère et de la même fenêtre. |

Les profils contiennent une ligne par profondeur, critère, fenêtre et cible. Au réglage nominal de 151 plans, cela représente 1 510 lignes par cible effectivement analysée (151 × 5 critères × 2 fenêtres).

Aucun de ces fichiers n'existe dans le dernier film_0 : le script a affiché NO_REFOCUS_TARGETS. Le dossier est vide, mais l'étape est activée. Cela ne constitue pas une erreur.

### 14.6. low_refocus/ — maxima et validation

**peaks.csv : maxima candidats des profils**

| Champ | Description |
|---|---|
| trajectory, frame | Piste et image de la cible. |
| norm, window, method | Normalisation, fenêtre et critère du profil. |
| z, x, y | Profondeur du pic et position du maximum XY, en µm. |
| relative | Valeur du maximum candidat divisée par le maximum global du profil. |
| global_max | True pour le maximum global (toujours inclus). |
| existing | Indique si la position cible existait déjà. |
| prior_z, prior_x, prior_y | Coordonnées initiales ou prédites, en µm. |

Les pics secondaires sont recherchés avec une proéminence minimale de 1,5 % du maximum global du profil. Le maximum global est ajouté même s'il est en bord du profil.

Validation : tracking_refocus_apply.py utilise les maxima globaux à fenêtre 5, avec accord des profondeurs arith, ten, var et lap à 1,3 µm. Une mesure existante peut être corrigée uniquement en Z (écart 0,8 à 5 µm) ; une position manquante peut être ajoutée si elle reste compatible avec la prédiction et les autres pistes.

Le module de validation ne crée pas de tracks.csv dans low_refocus/. Les résultats acceptés sont dans low_refocus.csv et low_refocus_events.csv à la racine de --out. Le journal contient trajectory, frame, action, prior_z, new_z. Dans film_0, aucune correction n'a eu lieu.

**Bilan des quatre sous-répertoires pour film_0**

| Sous-répertoire | CSV réellement présents |
|---|---|
| edge_refocus | 3 (dont 2 vides) |
| loc_film_bruit_fond_plat_mean | 707 |
| loc_film_bruit_fond_plat_mean_adaptive_balanced | 1 407 |
| low_refocus | 0 (aucune cible) |

Total sous-répertoires : 2 117 CSV ; avec les 33 CSV à la racine, total général : 2 150. Inventaire vérifié sans modification des résultats ni du code.
