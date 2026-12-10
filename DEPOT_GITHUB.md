# Préparation du dépôt GitHub

## État

- Code et documentation préparés dans le dépôt Git local `holotracker_py`.
- Cible prévue : `michelgross34/holotracker_py`, en privé.
- Commit local initial : `5ead13f` sur `main`.
- Le dépôt distant GitHub n'a pas encore été créé et aucun envoi n'a été effectué.
- L'interface GitHub de cette session n'est pas accessible à l'automatisation ; le connecteur GitHub disponible ne permet pas de créer un dépôt.

## Contenu exclu

- `data/` : images d'entrée, environ 525 Mo.
- `results/` et `result/` : sorties calculées, environ 103 Mo (`result/` est une jonction Windows vers `results/`).
- caches Python, fichiers d'environnement et raccourcis Windows.

Le code source, `historical/`, les guides de `doc/`, le README et `requirements.txt` restent inclus. Les calculs et les tests n'ont pas été lancés.

## Reprise

Après création d'un dépôt GitHub vide nommé `holotracker_py` sous le compte `michelgross34`, ajouter son URL comme remote `origin` et pousser la branche `main` avec Git. Vérifier ensuite que les données et résultats ci-dessus ne figurent pas dans le dépôt distant.
