# Rapport de TP – CI/CD M1

Nom(s) : Lucas Abraham, Lucas Coulombel, Mathis Boulout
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

![PR priorite : modèle de PR rempli](captures/etape5-pr-modele.png)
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

### Test cassé volontairement (étape 9)

`test_health` a été modifié pour attendre `"status" == "ko"` (commit `test: casse volontaire de test_health`) :

- le pipeline passe au **rouge** sur la PR #5 : `ruff` est vert, puis l'étape `pytest` échoue ;
- ligne de cause dans les logs : `AssertionError: assert 'ok' == 'ko'`, sur `FAILED tests/test_tasks.py::test_health` ;
- correction par `git revert HEAD` (pas de réécriture d'historique), puis le pipeline repasse au vert.

![PR en échec](captures/etape9-pr-rouge.png)
![Ligne de cause dans les logs](captures/etape9-log-erreur.png)
![Retour au vert après revert](captures/etape9-retour-vert.png)

**Temps entre le push et la détection de l'échec : environ 17 s** (push à 13:30:07 UTC, run démarré à 13:30:12, échec de `pytest` à 13:30:22, croix rouge à 13:30:24).

**Pourquoi cette durée est importante pour l'équipe :**
- Le développeur est encore dans son contexte : il corrige en quelques secondes ce qui prendrait beaucoup plus de temps à diagnostiquer des heures ou des jours plus tard.
- Le défaut est bloqué **avant** la fusion : il n'atteint ni `main`, ni les collègues, ni la production. Ce sont précisément les deux incidents de production causés par du code non testé qu'on veut éviter.
- Une boucle de retour courte encourage à pousser souvent, par petits incréments, ce qui limite la taille et le risque de chaque changement.
- Si le pipeline devenait lent (plusieurs minutes), les développeurs seraient tentés de le contourner ou d'empiler les changements avant de le lancer. Garder un pipeline rapide (cache, parallélisation) est donc un enjeu à part entière.

### Industrialisation du pipeline (étapes 10 et 13)

Le workflow est découpé en deux jobs (PR « ci: industrialisation du pipeline ») :

- **`Lint (ruff)`** : analyse statique, rapide, exécutée en premier.
- **`Tests (Python 3.11)`** et **`Tests (Python 3.12)`** : matrice sur deux versions de Python, avec `needs: lint`. Les tests ne démarrent que si le lint passe, ce qui évite de consommer des minutes de CI sur du code qui ne respecte pas les règles de base.
- `fail-fast: false` : si une version échoue, l'autre va quand même au bout, ce qui permet de savoir exactement quelle version pose problème.
- **Artefact JUnit** : `actions/upload-artifact@v4` avec `if: always()`. Le rapport est donc archivé même quand les tests échouent, c'est-à-dire précisément quand on en a besoin. Le nom de l'artefact inclut la version Python pour éviter un conflit entre les deux jobs de la matrice.
- **Permissions minimales** : `contents: read` au niveau du workflow.
- **`concurrency`** (`group: ci-${{ github.ref }}`, `cancel-in-progress: true`) : un nouveau push sur la même branche annule l'exécution en cours, devenue obsolète. On économise ainsi des minutes de runner et on obtient plus vite le résultat du dernier commit.
- **Badge CI** ajouté en haut du `README.md`.

![Graphe lint puis matrice de tests, 2 artefacts](captures/etape10-graphe-jobs.png)

### Durée du pipeline avant / après cache (étape 11)

Cache activé via `actions/setup-python@v5` (`cache: pip`, clé basée sur le hash de `requirements-dev.txt`). Les durées ont été relevées dans l'onglet Actions (granularité : la seconde).

| Étape `pip install` | Lint (ruff) | Tests 3.11 | Tests 3.12 |
|---|---|---|---|
| **Sans cache** (workflow 2 jobs, avant l'étape 11) | 9 s | 4 s | 4 s |
| **Avec cache, 1er passage** (cache vide : *miss*, puis sauvegarde) | 4 s | 5 s | 3 s |
| **Avec cache, 2e passage** (cache trouvé : *hit*) | 4 s | **2 s** | **2 s** |

Pour référence, le premier pipeline à job unique (étape 8) mettait 5 s sur `pip install`.

**Analyse :**
- Au 1er passage, le cache n'existe pas encore : `pip install` télécharge tout, comme sans cache, et l'étape « Post Run setup-python » enregistre le cache à la fin du job. Ce passage ne peut donc pas être plus rapide.
- Au 2e passage, le cache est restauré : `pip install` passe de 4 s à **2 s** pour les jobs de test (environ −50 %). Les paquets ne sont plus téléchargés depuis PyPI, seulement installés.
- Le gain se retrouve en partie dans l'étape `setup-python`, qui prend 1 à 3 s pour restaurer le cache. La durée totale des jobs (9 à 12 s) varie donc peu. Avec seulement 7 dépendances légères (environ 13 Mo, dont 11 Mo pour ruff), il y a peu à gagner, et la variabilité des runners (±2 s) est du même ordre que le gain.
- Sur un vrai projet avec des centaines de dépendances (par exemple numpy, pandas ou des SDK cloud), le téléchargement domine et le cache fait gagner des minutes par exécution. Le cache sert aussi de protection quand PyPI est lent ou indisponible.
- La clé de cache est liée au hash de `requirements-dev.txt` : dès qu'une dépendance change, le cache est invalidé et reconstruit. On ne risque donc pas d'installer des versions périmées.

![Cache hit et restauration du cache pip](captures/etape11-cache.png)

### Checks obligatoires (étape 12)

Dans le ruleset `protection-main` :

- **Require status checks to pass** avec les 3 checks `Lint (ruff)`, `Tests (Python 3.11)` et `Tests (Python 3.12)` : une PR ne peut plus être fusionnée si le lint ou un test échoue, sur l'une ou l'autre des versions de Python. La CI devient un **contrôle bloquant**, et non plus un simple indicateur qu'on peut ignorer.
- **Require branches to be up to date before merging** : la branche doit intégrer le dernier état de `main` et avoir été testée sur cet état. Deux PR vertes séparément ne peuvent donc pas casser `main` une fois combinées.

![Checks obligatoires dans le ruleset](captures/etape12-ruleset-checks.png)

Preuve du blocage : un test cassé volontairement sur la PR #6 fait échouer `Tests (Python 3.11)` et `Tests (Python 3.12)`. Les trois checks portent le badge **Required**, et le bouton *Merge pull request* est grisé. Même avec l'approbation du code owner, la PR ne pourrait pas être fusionnée tant que les tests sont rouges. Le test a ensuite été rétabli par `git revert`.

![Merge bloqué par les checks en échec](captures/etape12-merge-bloque.png)

### Difficultés rencontrées

- Après l'activation du ruleset, une modification de `CODEOWNERS` a été committée directement sur `main` en local, et le push a été refusé. Le commit a été déplacé sur une branche (`chore/maj-codeowners`) puis fusionné via la PR #2. C'est une bonne illustration que la protection fonctionne.
- Le `git reset --hard origin/main` de l'étape 4 a effacé des modifications locales non committées : il faut committer ou mettre de côté (`git stash`) son travail avant un reset.

## Jour 2 – Build, versionnement et déploiement continu

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
