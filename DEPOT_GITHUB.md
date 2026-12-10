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
- Aucune compilation, aucun calcul et aucun test logiciel n'ont été exécutés pour cette mise à jour documentaire.

## Contenu exclu

- `data/` : images d'entrée, environ 525 Mo.
- `results/` et `result/` : sorties calculées, environ 103 Mo (`result/` est une jonction Windows vers `results/`).
- caches Python, fichiers d'environnement et raccourcis Windows.

Le code source, `historical/`, les guides de `doc/`, le README et `requirements.txt` restent inclus. Les calculs et les tests n'ont pas été lancés.

## Reprise

Le dépôt distant ne contient que les fichiers suivis par Git ; vérifier que les données et résultats exclus ci-dessus restent hors du dépôt.
