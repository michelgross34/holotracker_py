# Préparation du dépôt GitHub

## État

- Code et documentation préparés dans le dépôt Git local `holotracker_py`.
- Cible prévue : `michelgross34/holotracker_py`, en privé.
- Commit local initial : `5ead13f` sur `main`.
- Le dépôt distant GitHub est `https://github.com/michelgross34/holotracker_py`.
- La branche `main` a été envoyée et suit `origin/main`.
- La mise à jour `ef878be` est enregistrée localement, mais son envoi a échoué faute d'identifiants GitHub disponibles dans cette session (`SEC_E_NO_CREDENTIALS`). Relancer `git push` depuis un terminal authentifié pour publier `ORIGINE.md` et ce rapport.

## Contenu exclu

- `data/` : images d'entrée, environ 525 Mo.
- `results/` et `result/` : sorties calculées, environ 103 Mo (`result/` est une jonction Windows vers `results/`).
- caches Python, fichiers d'environnement et raccourcis Windows.

Le code source, `historical/`, les guides de `doc/`, le README et `requirements.txt` restent inclus. Les calculs et les tests n'ont pas été lancés.

## Reprise

Le dépôt distant ne contient que les fichiers suivis par Git ; vérifier que les données et résultats exclus ci-dessus restent hors du dépôt.
