# Rapport de TP – CI/CD M1

Nom(s) : Lucas Abraham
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

### Dockerfile (étapes 1 et 2)

Le `Dockerfile` est **multi-stage** :

- l'étape `build` installe les dépendances dans `/install` ;
- l'image finale, basée sur `python:3.12-slim`, ne reçoit que ce dossier, le code `app/` et `wsgi.py`.

| Exigence | Mise en œuvre |
|---|---|
| Cache des couches | `requirements.txt` est copié et installé **avant** le code : modifier le code ne relance pas `pip install`. `ARG`/`ENV APP_VERSION` est placé en fin de fichier pour ne pas invalider les couches précédentes à chaque version. |
| Utilisateur non root | `useradd --uid 10001`, puis `USER 10001` |
| Serveur | `gunicorn -b 0.0.0.0:8000 wsgi:app` |
| Version | `ARG APP_VERSION`, recopié dans `ENV APP_VERSION` et renvoyé par `/health` |
| Base SQLite | `VINCITASKS_DB=/tmp/vincitasks.db`, seul emplacement accessible en écriture pour l'utilisateur non root |
| Healthcheck | `HEALTHCHECK` en Python (`urllib`), car l'image slim ne contient pas `curl` |

Le `.dockerignore` exclut `.git`, `.venv`, `tests`, `*.db`, ainsi que les caches et les captures. Le contexte de build envoyé à Docker ne pèse ainsi que quelques centaines d'octets.

Test local : `/health` renvoie `{"status":"ok","version":"0.0.1-local"}`, `docker exec vt id` affiche `uid=10001(app)` et `docker ps` indique `(healthy)`.

![Test local de l'image](captures/j2-etape2-test-local.png)

**Comparaison des tailles :**

| Image de base | Taille sur disque | Taille du contenu |
|---|---|---|
| `python:3.12` (complète) | **1,62 Go** | 405 Mo |
| `python:3.12-slim` | **222 Mo** | 47,6 Mo |

L'image slim est environ **7 fois plus petite**. L'image complète embarque des compilateurs, des en-têtes et des outils système inutiles à l'exécution. Une image plus petite se télécharge plus vite, ce qui accélère le déploiement et le retour arrière, et elle réduit la surface d'attaque : moins de paquets, donc moins de CVE potentielles.

![Comparaison des tailles](captures/j2-etape2-tailles.png)

### Publication sur GHCR (étapes 3 et 4)

Le job `image` de `cd.yml` se déclenche sur un push dans `main` et sur les tags `v*.*.*`. Il enchaîne :

1. `setup-buildx-action` ;
2. la connexion à `ghcr.io` avec `GITHUB_TOKEN` ;
3. le calcul des tags avec `metadata-action` (`type=sha` et `type=semver,pattern={{version}}`) ;
4. le build et le push avec `build-push-action`, en passant `APP_VERSION` en `build-args`.

Le cache de build utilise `cache-from/cache-to: type=gha,mode=max`. Les résumés de build montrent **50 % des étapes servies depuis le cache**, pour un build de 5 à 7 s.

Sur un push dans `main`, la version vaut `sha-xxxxxxx`. Sur le tag `v1.0.0`, elle vaut `1.0.0`.

![Tags 1.0.0 et sha dans GHCR](captures/j2-etape4-ghcr-tags.png)

**Digest de l'image 1.0.0 :**

```
ghcr.io/lebunnysh/vincitasks@sha256:36fb05f99d9e4ed71a9aca96a6668d9061d37bd1930985359763ac49e39d4091
```

![Digest de l'image 1.0.0](captures/j2-etape4-digest.png)

**Tag ou digest :** un tag (`1.0.0`, `sha-e577f4f`) est une étiquette lisible mais **mobile** : on peut la repousser vers une autre image, et la même référence peut donc désigner deux contenus différents dans le temps. Le digest `sha256:` est l'empreinte cryptographique du contenu de l'image : il est **immuable** et garantit qu'on déploie exactement les octets testés. C'est pour cette raison que les déploiements se font par digest.

### Permissions minimales

Le workflow déclare `permissions: {}` au niveau global. Chaque job demande uniquement ce dont il a besoin :

| Job | Permissions |
|---|---|
| `image` | `contents: read`, `packages: write` |
| `deploy-recette`, `deploy-production`, `rollback` | `contents: read` (checkout des scripts), `packages: read` |
| `release` | `contents: write` |

Aucun secret n'est écrit en clair : seul `secrets.GITHUB_TOKEN` est utilisé, et il est éphémère. Les sorties de jobs (image, version) passent par des variables `env:` plutôt que par une interpolation `${{ }}` directement dans `run:`, ce qui évite l'injection de commandes.

### Environnements recette et production (étapes 5 à 7)

| Environnement | Protection | Branches et tags autorisés |
|---|---|---|
| `recette` | aucune | `main`, `v*` |
| `production` | **Required reviewers** | `main`, `v*` |

La règle de tag `v*` est indispensable : sans elle, un déploiement déclenché par un tag de version serait refusé par l'environnement.

![Environnements recette et production](captures/j2-etape5-environnements.png)

Chaîne de déploiement : `image` → `deploy-recette` → `deploy-production`. Chaque déploiement :

- utilise la **référence immuable** `ghcr.io/lebunnysh/vincitasks@sha256:…` exposée en sortie du job `image` ;
- lance `scripts/smoke-test.sh`, qui vérifie que `/health` répond avec **la version attendue**, et pas seulement que l'application répond.

![Attente d'approbation de la production](captures/j2-etape7-attente-approbation.png)

![Résumé du déploiement en production](captures/j2-etape7-resume.png)

Déploiement constaté : image `ghcr.io/lebunnysh/vincitasks@sha256:6f023bd4e902c75ab6d89d855bd43d0845e3a23dea2f5f9a0a1c13685a14257b`, version `sha-f55b94b`, commit `f55b94b`, auteur `LeBunnysh`.

### Release v1.1.0 (étape 8)

Le job `release` ne s'exécute que sur les tags (`if: startsWith(github.ref, 'refs/tags/v')`), après la production. Il crée la release GitHub avec des notes générées automatiquement (`gh release create --generate-notes --verify-tag`). Sur le run du tag `v1.1.0`, les quatre jobs sont passés : image, recette, production (après approbation) et release.

![Pipeline v1.1.0](captures/j2-etape8-pipeline.png)

![Release v1.1.0](captures/j2-etape8-release.png)

**Pourquoi un incrément mineur (1.0.0 → 1.1.0) :** la version apporte une **nouvelle fonctionnalité** (le champ priorité des tâches), et elle est **rétrocompatible** : le champ a une valeur par défaut, et les clients comme les données existants continuent de fonctionner sans modification. Selon semver :

- une rupture de compatibilité aurait imposé un incrément majeur (2.0.0) ;
- une simple correction de bug, un patch (1.0.1).

*Remarque :* dans ce TP, la PR « priorité » avait déjà été fusionnée au Jour 1, avant le tag v1.0.0. Le code est donc techniquement présent dans les deux versions, mais la numérotation suit le scénario de l'énoncé.

### Retour arrière (étapes 9 et 10)

`rollback.yml` fonctionne ainsi :

- il est déclenché par `workflow_dispatch` avec une entrée obligatoire `version` ;
- il s'exécute dans l'environnement `production`, et passe donc lui aussi par l'approbation ;
- il tire `ghcr.io/lebunnysh/vincitasks:<version>` et échoue explicitement (`::error::`) si l'image n'existe pas ;
- il redéploie puis lance le test de fumée avec la version demandée.

**Exercice d'incident :** la 1.1.0 est déclarée défectueuse, il faut revenir à la 1.0.0.

| Moment | Heure |
|---|---|
| Décision de retour arrière (T0) | 11:42:03 |
| Lancement de *Rollback production* | 11:43:07 |
| Approbation, puis démarrage du job | 11:43:23 |
| Image 1.0.0 tirée, conteneur relancé | 11:43:31 |
| **Test de fumée réussi (T1)** | **11:43:33** |

**Temps de restauration mesuré : 1 min 30 s.**

![Rollback vers 1.0.0](captures/j2-etape10-rollback.png)

**Analyse :** sur 90 s, seules **10 s** correspondent à l'exécution technique (pull, redémarrage, test de fumée). Le reste est humain :

- 64 s pour ouvrir l'interface et lancer le workflow ;
- 16 s d'attente d'approbation.

**Deux idées pour réduire ce temps :**

1. **Réduire la part humaine.** Une procédure d'incident documentée avec le lien direct vers le workflow, ou un rollback lancé en une commande (`gh workflow run rollback.yml -f version=1.0.0`). Une notification immédiate des reviewers (Slack, mobile) et plusieurs approbateurs d'astreinte. On peut aussi prévoir un rollback **automatique** si le test de fumée post-déploiement échoue.
2. **Supprimer le pull et le redémarrage.** Garder la version précédente encore en marche (déploiement **blue/green**) et simplement rebasculer le trafic, ou s'appuyer sur un orchestrateur (`kubectl rollout undo`) qui conserve les révisions précédentes.

En situation réelle, le temps de détection de l'incident s'ajouterait à ce chiffre : le MTTR complet dépend aussi de la supervision.

### Difficultés rencontrées

- **Commit fait sur `main` en local** au lieu de `feat/conteneurisation`. La branche poussée était vide, donc aucune PR n'était possible. Le commit a été déplacé sur la bonne branche, et `main` a été réaligné sur `origin/main`.
- **Pull de l'image impossible sur Mac Apple Silicon** (`no matching manifest for linux/arm64/v8`). L'image n'est construite que pour `linux/amd64`, la plateforme du runner. Solution : `docker pull --platform linux/amd64` ou `docker buildx imagetools inspect` pour lire le digest. Une amélioration possible est de construire une image multi-architecture (`platforms: linux/amd64,linux/arm64`).
- **Premier déploiement en production passé sans approbation.** La règle *Required reviewers* n'avait pas été enregistrée sur l'environnement. Après correction, un *Re-run* a bien bloqué la production en *Waiting*. La protection dépend donc entièrement de la configuration de l'environnement, et il faut la vérifier.

  ![Production déployée sans approbation avant correction](captures/j2-etape7-prod-sans-approbation.png)
- **Review des code owners obligatoire.** Les PR touchant le `Dockerfile` et les scripts nécessitaient l'approbation d'un autre code owner, puisque l'auteur ne peut pas approuver sa propre PR.
- Les logs GitHub Actions affichent des durées et pas des heures. Les heures exactes s'obtiennent avec *Show timestamps* (en UTC) ou avec l'API GitHub.

## Jour 3 – Sécurité dans le pipeline (secrets, SAST, SCA)

## Jour 4 – DAST, non-régression, performance du pipeline
