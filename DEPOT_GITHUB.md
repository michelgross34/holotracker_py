# Préparation du dépôt GitHub

## État

- Code et documentation préparés dans le dépôt Git local `holotracker_py`.
- Cible prévue : `michelgross34/holotracker_py`, en privé.
- Commit local initial : `5ead13f` sur `main`.
- Le dépôt distant GitHub est `https://github.com/michelgross34/holotracker_py`.
- La branche `main` a été envoyée et suit `origin/main`.
- Les commits jusqu'à `774574c` ont été envoyés à GitHub par l'utilisateur. Les mises à jour de documentation suivantes restent locales tant qu'un `git push` n'a pas réussi.
- Le dernier `git push` depuis cette session a échoué faute d'identifiants GitHub disponibles (`SEC_E_NO_CREDENTIALS`).
- Le README et le guide distinguent désormais `--focus all` (défaut des critères de localisation) de `--selection legacy` (défaut de sélection du tracking). Le guide a été renommé `doc/USER_GUIDE.md` et `doc/USER_GUIDE.pdf` ; la page 1 du PDF a été rendue et inspectée.
- L'introduction du README a été réécrite en anglais pour expliquer la collecte élargie des informations de localisation, les hypothèses sur les trajectoires et le post-traitement ; elle rapporte le gain observé sur hologrammes simulés.
- Vérification du code : `--tracking both` est la valeur par défaut ; `--tracking all` compare explicitement forward, backward et leur consensus. Le README et le guide ont été corrigés en conséquence.
- Le README et `doc/USER_GUIDE.md` utilisent maintenant la commande par défaut sans `--tracking all`, décrivent `both` / `all` et indiquent le dossier `holotracker_py/results/film_0` ainsi que le fichier final `tracks.csv`.
- Les deux premières pages de `doc/USER_GUIDE.pdf` ont été régénérées depuis le guide et inspectées visuellement ; elles indiquent le défaut `both`, le comportement de `all` et les chemins de sortie.
- Vérification `both` / `all` : `tracking_directions()` donne `('both',)` ou `('both', 'forward', 'backward')`. Le candidat `both` est identique dans les deux modes ; un essai synthétique en mémoire sur 12 images et 2 particules a confirmé les positions, statistiques et événements identiques. Mais `all` sélectionne le candidat au meilleur score parmi les trois directions, donc son résultat final peut être forward ou backward au lieu du consensus `both`.
- Aucune compilation, aucun calcul et aucun test logiciel n'ont été exécutés pour cette mise à jour documentaire.
- Le `doc/USER_GUIDE.md` a été traduit en anglais et le `doc/USER_GUIDE.pdf` a été régénéré en 14 pages avec XeLaTeX. Les deux premières pages ont été rendues et vérifiées visuellement ; le texte extrait du PDF est en anglais. Aucun calcul ni test logiciel n'a été exécuté. La tentative d'installation de paquets Markdown/PDF par pip n'a pas abouti ; le PDF a finalement été généré à partir d'une conversion locale Markdown-LaTeX.
- Commit local de traduction : `545c6f4` (guide Markdown, PDF et présent journal). Le push vers `origin/main` a échoué avec `SEC_E_NO_CREDENTIALS`; l'écriture via le connecteur GitHub nécessite une approbation qui n'est pas disponible dans cette session. Ces fichiers restent donc à pousser depuis une session GitHub authentifiée.

## Contenu exclu

- `data/` : images d'entrée, environ 525 Mo.
- `results/` et `result/` : sorties calculées, environ 103 Mo (`result/` est une jonction Windows vers `results/`).
- caches Python, fichiers d'environnement et raccourcis Windows.

Le code source, `historical/`, les guides de `doc/`, le README et `requirements.txt` restent inclus. Les calculs et les tests n'ont pas été lancés.

## Reprise

Le dépôt distant ne contient que les fichiers suivis par Git ; vérifier que les données et résultats exclus ci-dessus restent hors du dépôt.
