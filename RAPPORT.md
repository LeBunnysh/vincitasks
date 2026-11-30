# Rapport de TP – CI/CD M1

Nom(s) :
Dépôt : https://github.com/LeBunnysh/vincitasks

## Jour 1 – Contrôle des changements et premier pipeline

### Règles de protection choisies et justification

Ruleset `protection-main`, statut **Active**, appliqué à la branche par défaut (`main`).

| Règle | Risque couvert |
|---|---|
| **Restrict deletions** | Empêche la suppression de `main`, par erreur ou par malveillance, et donc la perte de l'historique de référence. |
| **Block force pushes** | Empêche la réécriture de l'historique partagé, qui pourrait effacer le travail des autres ou masquer une modification. |
| **Require a pull request before merging** | Plus aucun push direct : tout changement passe par une PR visible, relue et traçable. |
| **1 approbation obligatoire** | Applique le principe des « quatre yeux » : aucun code n'arrive en production sans avoir été relu par une autre personne. |
| **Dismiss stale approvals** | Une approbation ne couvre pas du code ajouté après la relecture : tout nouveau commit impose une nouvelle validation. |
| **Require review from Code Owners** | Les fichiers sensibles (notamment `.github/workflows/`) doivent être validés par leur responsable désigné dans `CODEOWNERS`. |
| **Require conversation resolution** | Aucune remarque de revue ne peut être ignorée : tous les fils de discussion doivent être résolus avant la fusion. |
| **Bypass list vide** | Personne, administrateur compris, ne peut contourner les règles : le contrôle s'applique à tout le monde. |

![Ruleset main (statut, bypass, cible)](captures/etape3-ruleset-1.png)
![Ruleset main (règles activées)](captures/etape3-ruleset-2.png)

### Preuve du refus de push direct

Un commit poussé directement sur `main` est rejeté par GitHub (`GH013: Repository rule violations` / `Changes must be made through a pull request`) :

![Push direct refusé](captures/etape4-push-refuse.png)

### Fichiers de contribution et PR « priorite »

- `.github/CODEOWNERS` et `.github/pull_request_template.md` ajoutés par PR (#1, #2).
- Champ `priorite` (`basse` / `normale` / `haute`, `normale` par défaut) ajouté par la PR #3 :
  - commits conventionnels : `feat: ajout du champ priorite`, `test: priorité par défaut, valide et invalide` ;
  - 3 tests ajoutés (priorité par défaut, priorité valide, priorité invalide refusée en 400) ;
  - revue demandée au binôme en tant que code owner, approbation puis fusion.

![PR priorite](captures/etape5-pr-priorite.png)

### Premier pipeline CI (étapes 7 et 8)

Workflow `.github/workflows/ci.yml` déclenché sur chaque push vers `main` et sur chaque PR vers `main`, avec des permissions minimales (`contents: read`). Étapes : checkout, Python 3.12, installation des dépendances, `ruff check .`, `pytest` (rapport JUnit).

Mesures de la première exécution (PR #5) :

| Mesure | Durée |
|---|---|
| Durée totale du job `test` | 11 s |
| Étape `pip install -r requirements-dev.txt` (sans cache) | 5 s |

![Check CI vert sur la PR #5](captures/etape8-pr-check.png)
![Durées du job et de pip install](captures/etape8-durees.png)

Le check CI est vert, mais la fusion reste bloquée tant que la PR n'a pas reçu l'approbation requise : les deux contrôles (revue humaine et pipeline) sont complémentaires.

### Durée du pipeline avant / après cache

| `pip install` | Durée |
|---|---|
| Sans cache | 5 s |
| Avec cache, 1er passage | *(étape 11)* |
| Avec cache, 2e passage | *(étape 11)* |

### Difficultés rencontrées

- Après l'activation du ruleset, une modification de `CODEOWNERS` a été committée directement sur `main` en local, et le push a été refusé. Le commit a été déplacé sur une branche (`chore/maj-codeowners`) puis fusionné via la PR #2. C'est une bonne illustration que la protection fonctionne.
- Le `git reset --hard origin/main` de l'étape 4 a effacé des modifications locales non committées : il faut committer ou mettre de côté (`git stash`) son travail avant un reset.

## Jour 2 – Build, versionnement et déploiement continu

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
