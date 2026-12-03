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

### Partie A – Chasse aux secrets et durcissement

#### Inventaire des secrets (étape 1)

`gitleaks git -v` (version 8.30.1) analyse les 27 commits de l'historique et trouve **1 fuite**.

| Fichier et ligne | Règle gitleaks | Vrai secret ou faux positif ? | Justification |
|---|---|---|---|
| `app/config.py:10` (commit `8113ea0`) | `generic-api-key` | **Vrai secret** | `STORAGE_SECRET_ACCESS_KEY` : clé secrète d'accès au stockage, 40 caractères aléatoires (entropie 5,13). Elle donnerait un accès en lecture et en écriture aux fichiers de l'application. |

La lecture manuelle de `app/config.py` révèle **deux autres secrets que gitleaks n'a pas signalés** (faux négatifs) :

| Fichier et ligne | Détecté par | Nature | Pourquoi gitleaks le rate |
|---|---|---|---|
| `app/config.py:8` `SECRET_KEY` | bandit (B105) | **Vrai secret** : clé de signature des sessions Flask | Valeur lisible (une courte phrase, masquée ici) dont l'entropie est trop faible pour la règle générique |
| `app/config.py:9` `STORAGE_ACCESS_KEY_ID` | gitleaks 8.24.3 uniquement (voir étape 4) | **Identifiant sensible**, couplé à la clé secrète | Avec gitleaks 8.30.1, la règle `aws-access-token` attend `AKIA` suivi de 16 caractères base32 (`A-Z`, `2-7`). La valeur contient les chiffres `0` et `1`, qui sortent de ce format. |

**bandit** (`bandit -r app wsgi.py`) lève deux alertes **B105** (*hardcoded_password_string*) : `SECRET_KEY` (ligne 8) et `STORAGE_SECRET_ACCESS_KEY` (ligne 10). Il signale aussi B104 (écoute sur `0.0.0.0` dans `wsgi.py`), B608 (injection SQL dans la recherche) et B506 (`yaml.load` non sûr), qui seront traités dans la partie SAST.

**Les deux outils ne trouvent pas la même chose**, car ils ne cherchent pas de la même façon :

- **gitleaks** analyse le **texte de tout l'historique Git**, quel que soit le langage. Il s'appuie sur des expressions régulières de formats connus (jetons GitHub, AWS…) et sur l'**entropie**. Il trouve la clé aléatoire, mais pas une valeur lisible comme celle de `SECRET_KEY`.
- **bandit** analyse l'**arbre syntaxique Python** de la **version courante** uniquement. B105 se déclenche quand une chaîne littérale est affectée à une variable dont le **nom** évoque un secret (`secret`, `password`, `token`…). Il trouve donc `SECRET_KEY` quelle que soit sa valeur, mais ignore `STORAGE_ACCESS_KEY_ID` (aucun mot-clé dans le nom) et ne voit rien de ce qui a disparu de l'historique.

Les deux outils sont complémentaires, et aucun n'est exhaustif : la relecture humaine reste nécessaire.

#### Procédure de remédiation si les secrets étaient réels (étape 2)

On applique la règle **R1** de la PSSI : tout secret exposé est révoqué sous 24 heures.

1. **Révoquer et remplacer immédiatement**, avant toute modification du code. Le secret est public dès qu'il a été poussé, et le retirer du code ne le rend pas secret à nouveau.
   - Désactiver la clé de stockage chez le fournisseur.
   - Générer une nouvelle paire de clés.
   - Changer la `SECRET_KEY` Flask. Toutes les sessions sont alors invalidées, et les utilisateurs devront se reconnecter.
2. **Déployer les nouvelles valeurs** dans le gestionnaire de secrets (ici les secrets d'environnement GitHub), puis redéployer pour que l'application les utilise. Vérifier que le service fonctionne.
3. **Prévenir**, dans cet ordre : le **RSSI** (incident de sécurité, avec l'horodatage de la découverte et de la révocation pour prouver le délai de 24 h), le **responsable de l'application** et l'**équipe**. Si des données personnelles ont pu être consultées, il faut aussi prévenir le **DPO** : une notification à la CNIL sous 72 h peut s'imposer (RGPD).
4. **Vérifier l'absence d'usage frauduleux** sur toute la période d'exposition, du premier commit (`8113ea0`, le 30/11) jusqu'à la révocation :
   - consulter les journaux d'accès du stockage (CloudTrail ou équivalent) : appels venant d'adresses IP inconnues, volumes de téléchargement anormaux, création de ressources ;
   - consulter les journaux applicatifs : sessions forgées avec l'ancienne `SECRET_KEY` ;
   - consulter les alertes de facturation ;
   - comme le dépôt est **public**, partir du principe que des robots ont collecté la clé en quelques minutes.
5. **Corriger le code** : remplacer les valeurs par des variables d'environnement (étape 3), puis ajouter la détection automatique en CI et en pre-commit (étape 4) pour empêcher une récidive.
6. **Faire un retour d'expérience** : comprendre la cause (un `TODO` jamais traité) et documenter la procédure.

**Faut-il réécrire l'historique Git** (`git filter-repo` ou BFG) ?

- *Avantages* : le secret disparaît des clones futurs et de la navigation GitHub, et les scanners ne le signalent plus. Cela évite aussi qu'un secret oublié et **non révoqué** reste exploitable.
- *Risques* : tous les SHA de commit changent. Il faut un `push --force` sur `main`, ce qui est contraire au ruleset du Jour 1 et impose de le désactiver temporairement. Tous les collaborateurs doivent re-cloner, sinon l'ancien historique revient au prochain push. Les PR, tags, releases et la traçabilité (images `sha-xxxxxxx`) pointent alors vers des commits qui n'existent plus.
- *Ce que cela ne résout pas* : le secret a déjà pu être copié par des forks, des clones locaux, des caches GitHub (les commits restent accessibles par leur SHA tant que le support GitHub ne les a pas purgés) ou des robots de collecte. **Seule la révocation neutralise le secret.**

**Choix retenu** : on révoque et on **ne réécrit pas** l'historique. Les empreintes des secrets révoqués sont listées dans `.gitleaksignore`, avec leur date de révocation. On ne réécrirait l'historique qu'en complément, si le secret ne pouvait pas être révoqué (par exemple une clé fournie par un tiers).

#### Externalisation des secrets (étape 3)

- Dans `app/config.py`, chaque valeur en dur est remplacée par `os.environ.get("NOM", "")` : `SECRET_KEY`, `STORAGE_ACCESS_KEY_ID` et `STORAGE_SECRET_ACCESS_KEY`.
- Un secret d'environnement **`SECRET_KEY`** est créé dans l'environnement `production`. Les jobs `deploy-production` et `rollback` le reçoivent via `env: SECRET_KEY: ${{ secrets.SECRET_KEY }}`, et `scripts/deploy.sh` le transmet au conteneur avec `docker run -e SECRET_KEY`. Le nom seul est passé : la valeur n'apparaît ni dans la commande ni dans les logs, où GitHub la masque de toute façon.
- La règle **R7** est respectée, puisque le secret est stocké dans un gestionnaire dédié et n'est accessible qu'aux jobs de l'environnement `production`, après approbation.
- Les 9 tests passent toujours, et bandit ne lève plus d'alerte B105.

![Secret d'environnement SECRET_KEY](captures/j3-etape3-secret-env.png)

#### gitleaks en CI et en pre-commit (étape 4)

Le workflow `security.yml` contient le job `secrets`, qui fait un checkout complet (`fetch-depth: 0`) puis lance `gitleaks-action`.

**Le job échoue-t-il alors que les secrets ont été retirés ? Oui, lors d'un scan complet.** Retirer une ligne crée un **nouveau** commit, mais ne modifie pas les anciens : la clé est toujours présente dans le commit `8113ea0`, et gitleaks analyse **l'historique**, pas seulement l'état actuel. C'est voulu, puisque n'importe qui peut encore lire ce commit.

À noter : sur une `pull_request`, gitleaks-action n'analyse que les commits de la PR. C'est pourquoi le workflow se lance aussi chaque semaine et à la demande (`schedule`, `workflow_dispatch`), afin de rescanner régulièrement tout l'historique.

Puisque le secret est révoqué, son empreinte (`Fingerprint`) est ajoutée à **`.gitleaksignore`**, avec la date de révocation en commentaire. Le scan complet repasse alors au vert. Toute **nouvelle** fuite reste bloquante.

![gitleaks : historique avant et après .gitleaksignore](captures/j3-etape4-gitleaks-historique.png)

**Incident réel détecté par la CI sur la PR #12.** Le job `Secrets (gitleaks)` a échoué sur le commit du rapport, alors que le hook pre-commit l'avait laissé passer. En rédigeant le rapport, l'identifiant `STORAGE_ACCESS_KEY_ID` avait été recopié en clair. Les deux versions de gitleaks ne détectent pas la même chose :

| Où | Version de gitleaks | Règle `aws-access-token` | Résultat |
|---|---|---|---|
| Poste (pre-commit) | 8.30.1 | `AKIA` + 16 caractères `[A-Z2-7]` (format base32 réel d'AWS) | non détecté |
| CI (`gitleaks-action` v2.3.9) | 8.24.3, la version par défaut de l'action | `AKIA` + 16 caractères `[A-Z0-9]` | **détecté** |

Remédiation :

- la valeur a été retirée du rapport (un rapport ne doit jamais citer un secret, même révoqué) ;
- le commit de la branche a été réécrit avant le merge (`commit --amend` puis `push --force-with-lease` sur la branche de PR uniquement, jamais sur `main`). La fuite n'a donc jamais atteint la branche protégée ;
- l'empreinte de l'identifiant dans le commit d'origine `8113ea0` a été ajoutée à `.gitleaksignore`, puisqu'il est révoqué, pour que le scan complet hebdomadaire reste exploitable.

Leçons :

1. Défense en profondeur : le contrôle en CI a rattrapé ce que le contrôle local avait manqué.
2. Les versions des outils doivent être **maîtrisées et alignées** entre le poste et la CI, sinon les deux contrôles n'appliquent pas la même politique.

**Pre-commit** : `.pre-commit-config.yaml` déclare le hook `gitleaks` (v8.30.1), activé avec `pre-commit install`. Une tentative de commit d'un faux jeton `ghp_` suivi de 36 caractères est **refusée** (règle `github-pat`) : la fuite est arrêtée sur le poste du développeur, avant même d'atteindre GitHub.

![Commit refusé par le hook pre-commit](captures/j3-etape4-precommit-refuse.png)

**Secret scanning et Push protection** sont activés dans *Settings › Code security*. GitHub refuse alors côté serveur un push contenant un secret reconnu, même si le développeur n'a pas installé le hook.

![Secret scanning et push protection activés](captures/j3-etape4-secret-scanning.png)

On obtient ainsi trois niveaux de défense : le poste du développeur (pre-commit), le serveur (push protection) et le pipeline (gitleaks en CI, scan complet périodique).

#### Durcissement des workflows (étape 5)

Les 4 workflows (`ci.yml`, `cd.yml`, `rollback.yml`, `security.yml`) ont été durcis :

| Mesure | Mise en œuvre | Risque couvert |
|---|---|---|
| `permissions: {}` au niveau du workflow | Chaque job déclare son minimum : `contents: read` pour la CI ; `packages: write` uniquement pour le build ; `contents: write` uniquement pour la release ; `pull-requests: read` pour gitleaks | Un job compromis ne peut pas utiliser le `GITHUB_TOKEN` au-delà de son besoin (R7) |
| `persist-credentials: false` sur **tous** les `actions/checkout` | Aucun job ne pousse dans le dépôt | Le jeton n'est plus écrit dans `.git/config`, où une étape suivante (dépendance, script) pourrait le lire |
| Épinglage par **SHA de commit complet** | **Toutes** les actions sont épinglées, pas seulement checkout et setup-python. Exemple : `actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0` | Un tag (`@v4`) peut être déplacé vers un code malveillant si le dépôt de l'action est compromis (attaque de la chaîne d'approvisionnement). Un SHA est immuable, et le commentaire garde la version lisible. |
| Aucune interpolation `${{ github.event… }}` dans un `run:` | Vérifié avec `grep` : aucune occurrence. Les valeurs dynamiques passent par `env:` | Empêche l'injection de commandes via un titre de PR ou un nom de branche contrôlé par un attaquant |

#### Dependabot (étape 6)

`.github/dependabot.yml` surveille chaque semaine les trois écosystèmes :

- `pip` : `requirements.txt` ;
- `github-actions` : il met aussi à jour les SHA épinglés et leur commentaire de version, ce qui rend l'épinglage maintenable ;
- `docker` : l'image de base `python:3.12-slim` du `Dockerfile`.

![PR ouvertes par Dependabot](captures/j3-etape6-dependabot.png)

Quelques minutes après le merge, Dependabot a ouvert **11 PR**. Chaque PR passe la CI (4 checks sur 4, dont gitleaks) et attend une revue, comme n'importe quelle contribution.

| Écosystème | PR | Observation |
|---|---|---|
| `github-actions` | `gitleaks-action` 2.3.9 → 3.0.0, `checkout` 4.4.0 → 7.0.1, `setup-python` 5.6.0 → 7.1.0, `metadata-action` 5.10.0 → 6.2.0, `setup-buildx-action` 3.12.0 → 4.4.1 | Ce sont toutes des **montées de version majeure**. Dependabot met à jour le SHA épinglé **et** le commentaire de version. Il faut lire le changelog de chaque action (changements de paramètres, passage à Node 24) avant de fusionner. |
| `pip` | `requests` 2.31.0 → 2.34.2, `jinja2` 3.1.4 → 3.1.6, `pyyaml` 6.0.2 → 6.0.4, `pytest` 8.3.3 → 9.2.0, `ruff` 0.7.4 → 0.17.6 | Les versions de `requests` et `jinja2` utilisées sont **anciennes**. Elles seront confrontées aux bases de vulnérabilités avec `pip-audit` (règle R3). `pytest` et `ruff` sont des outils de développement : leur montée peut casser la CI (nouvelles règles de lint), ce que les checks détecteront. |
| `docker` | `python` 3.12-slim → 3.15-slim | C'est un **changement de version de l'interpréteur**, pas un simple correctif : le tag `3.12-slim` reçoit déjà les correctifs de la branche 3.12. Or la CI ne teste que Python 3.11 et 3.12 : des checks verts ne prouvent donc pas que l'application fonctionne en 3.15. Avant de fusionner, il faut ajouter 3.15 à la matrice de tests (et vérifier la compatibilité des dépendances). |

Dependabot ouvre au maximum **5 PR à la fois par écosystème** (`open-pull-requests-limit` par défaut). Les mises à jour suivantes arriveront quand celles-ci seront fusionnées ou fermées.

Les PR Dependabot ne sont pas fusionnées à ce stade, conformément à l'énoncé. Elles seront évaluées dans la partie suivante : la CI et l'analyse SCA doivent passer avant le merge.

#### Correspondance avec la PSSI

| Règle | Couverture après la partie A |
|---|---|
| R1 – aucun secret dans le code ni l'historique | Secrets externalisés et révoqués, gitleaks en CI et en pre-commit, push protection |
| R2 – revue distincte et approbation tracée | Ruleset et CODEOWNERS (Jour 1), approbation de l'environnement `production` (Jour 2) |
| R5 – image minimale, non root | `python:3.12-slim`, UID 10001 (Jour 2). L'analyse de l'image reste à faire. |
| R7 – moindre privilège, secrets en coffre | `permissions: {}` et droits par job, secrets d'environnement GitHub |
| R3, R4, R6, R9 | À traiter dans les parties suivantes (SCA, SAST bloquant, SBOM, DAST) |

### Partie B – Pipeline de sécurité

#### Workflow `security.yml` complété (étape 7)

Le workflow se déclenche sur `push` vers `main`, sur `pull_request` vers `main`, chaque lundi à 6 h (`cron: "0 6 * * 1"`) et à la demande (`workflow_dispatch`). Les cinq jobs sont **indépendants** (aucun `needs:`), donc ils s'exécutent en parallèle.

| Job | Outil | Ce qu'il fait | Bloquant ? | Règle PSSI |
|---|---|---|---|---|
| `secrets` – Secrets (gitleaks) | gitleaks | Recherche de secrets dans le code et l'historique (partie A) | Oui | R1 |
| `sast` – SAST (Semgrep) | Semgrep (conteneur `semgrep/semgrep`) | `semgrep scan --config p/python --config p/owasp-top-ten --sarif`, puis envoi du SARIF dans **Security › Code scanning** avec `upload-sarif` | Non (rapport) | R4 |
| `bandit` – SAST (Bandit) | Bandit | `bandit -r app wsgi.py --severity-level medium` : échec dès une alerte moyenne | Oui | R4 |
| `sca` – SCA (pip-audit + Trivy) | pip-audit, Trivy `fs` | Vulnérabilités connues des dépendances. Trivy : `HIGH,CRITICAL`, `ignore-unfixed: true`, `exit-code: "1"` | Oui | R3 |
| `image` – Image (Trivy + SBOM) | Trivy, upload-artifact | Build de l'image, scan avec les mêmes seuils, SBOM **CycloneDX** archivé **90 jours** | Oui | R5, R6, R10 |

Choix de mise en œuvre :

- **Moindre privilège (R7)** : `permissions: {}` au niveau du workflow. Seul `sast` reçoit `security-events: write`, indispensable pour publier le SARIF. Tous les autres jobs n'ont que `contents: read`.
- **Épinglage par SHA** des nouvelles actions, comme en partie A : `github/codeql-action/upload-sarif` v3.39.5 et `aquasecurity/trivy-action` v0.36.0. Dependabot les tiendra à jour.
- **Conditions `if: success() || failure()`** sur les étapes qui suivent un scan bloquant :
  - Trivy `fs` s'exécute même si pip-audit a échoué, pour avoir les deux rapports ;
  - le SBOM est produit et archivé même si le scan de l'image échoue (R6) ;
  - le SARIF Semgrep est envoyé dans tous les cas.

  Le job reste rouge, mais aucune preuve n'est perdue.
- **Le job `image` reconstruit l'image** à partir du code du commit analysé. Il n'utilise pas l'image publiée, pour que l'analyse ait lieu **avant** la publication (R5).

#### Contrôles obligatoires (étape 8)

Les checks `Secrets (gitleaks)`, `SAST (Bandit)`, `SCA (pip-audit + Trivy)` et `Image (Trivy + SBOM)` ont été ajoutés aux status checks requis du ruleset `protection-main`, à côté de Lint et Tests. `SAST (Semgrep)` n'y figure pas : il est informatif d'après l'énoncé.

![Status checks requis du ruleset protection-main](captures/j3-etape8-checks-requis.png)

Sur le code actuel, le workflow **échoue** comme attendu : 3 jobs bloquants sur 4 sont rouges. Seul gitleaks passe, puisque les secrets ont été traités en partie A.

![Run Security en échec : Bandit, SCA et Image rouges](captures/j3-etape8-run-echec.png)

Sur la PR, le merge est bloqué tant que ces checks échouent :

![Checks en échec sur la PR #26](captures/j3-etape8-pr-checks-echec.png)

#### Problèmes détectés

**Code applicatif (SAST)**

| Outil | Règle | Fichier | Sévérité | Description |
|---|---|---|---|---|
| Bandit | B608 `hardcoded_sql_expressions` (CWE-89) | `app/routes.py:70` | Moyenne | Requête SQL construite par concaténation du paramètre `q` : **injection SQL** |
| Semgrep | `tainted-sql-string` | `app/routes.py:70` | ERROR | Même problème, avec suivi de la donnée depuis la requête HTTP |
| Bandit | B506 `yaml_load` (CWE-20) | `app/routes.py:78` | Moyenne | `yaml.load(..., Loader=yaml.Loader)` sur le corps de la requête : **instanciation d'objets arbitraires**, voire exécution de code |
| Semgrep | `avoid-pyyaml-load` | `app/routes.py:78` | ERROR | Même problème |
| Bandit | B104 `hardcoded_bind_all_interfaces` (CWE-605) | `wsgi.py:6` | Moyenne | `app.run(host="0.0.0.0", debug=True)` : écoute sur toutes les interfaces, avec le débogueur Werkzeug actif |
| Semgrep | `avoid_app_run_with_bad_host` | `wsgi.py:6` | WARNING | Même problème |
| Semgrep | `dependabot-missing-cooldown` | `.github/dependabot.yml:3, 8, 13` | MEDIUM | Aucun délai de carence : une version malveillante publiée à l'instant serait proposée tout de suite (risque chaîne d'approvisionnement) |

Bandit et Semgrep trouvent les **mêmes trois failles** dans le code Python. Semgrep analyse en plus les fichiers de configuration, comme `dependabot.yml`. Les résultats Semgrep sont consultables dans **Security › Code scanning**.

![Alertes Semgrep dans Security › Code scanning (PR #26)](captures/j3-etape8-code-scanning.png)

Les 6 alertes sont rattachées à `refs/pull/26/merge`. La vue par défaut, filtrée sur `branch:main`, reste vide tant que le workflow n'a pas tourné sur `main`.

**Dépendances (SCA)**

| Outil | Paquet (version) | Vulnérabilités | Corrigé dans | Sévérité (Trivy) |
|---|---|---|---|---|
| pip-audit | `flask` 3.0.3 | PYSEC-2026-2151 | 3.1.3 | Faible |
| pip-audit | `werkzeug` 3.0.3 | PYSEC-2026-2044, -2045, -2046, -2320, -3417, -4312 | 3.0.6 à 3.1.9 | Moyenne |
| pip-audit | `jinja2` 3.1.4 | PYSEC-2026-1471, -1472, -1475 | 3.1.5 / 3.1.6 | Moyenne |
| pip-audit | `requests` 2.31.0 | PYSEC-2026-1872, -1873, -2275 | 2.32.0 à 2.33.0 | Moyenne |
| pip-audit (local uniquement) | `urllib3` 2.6.3 | PYSEC-2026-141, -142, -4175, -4176, -4177 | 2.7.0 / 2.8.0 | – |

Le job `sca` échoue **à cause de pip-audit**, qui bloque sur toute vulnérabilité connue, **quelle que soit sa sévérité**. Trivy `fs` trouve les mêmes paquets (1 faible et 12 moyennes), mais **aucune haute ni critique**. Avec le seuil `HIGH,CRITICAL`, il passe donc.

Les deux outils n'appliquent pas la même politique. Celle de Trivy correspond à la règle **R3**, qui porte sur les sévérités hautes et critiques. Celle de pip-audit est plus stricte. Elle reste justifiée ici, car toutes ces vulnérabilités ont un correctif disponible.

`urllib3` n'est pas épinglé dans `requirements.txt`. En local (venv Python 3.9), la version résolue était 2.6.3, vulnérable. La CI et l'image résolvent une version plus récente (2.8.0 dans l'image) : c'est la conséquence d'une dépendance transitive non verrouillée.

**Image de conteneur**

| Outil | Composant | CVE | Sévérité | Version installée | Corrigée dans |
|---|---|---|---|---|---|
| Trivy (image) | `libzstd1` (paquet Debian 13.8 de `python:3.12-slim`) | CVE-2026-124851 | **HAUTE** | 1.5.7+dfsg-1 | 1.5.7+dfsg-1+deb13u1 |

La vulnérabilité vient de **l'image de base**, pas du code. Un correctif existe, donc `ignore-unfixed` ne l'écarte pas. Elle se corrige en reconstruisant l'image sur une version récente de `python:3.12-slim`, ou en ajoutant un `apt-get upgrade` dans le Dockerfile.

Constat supplémentaire : le scan de l'image **déjà publiée** `ghcr.io/lebunnysh/vincitasks:1.1.0` remonte aussi un **secret CRITICAL** (règle Trivy `aws-access-key-id`, `/app/app/config.py:9`). Cette image a été construite avant l'externalisation des secrets (partie A). Corriger le code ne suffit donc pas : **les images déjà publiées contiennent toujours les secrets**. Il faut les retirer du registre, ou au moins les considérer comme compromises, ce qui confirme l'importance de la révocation (R1). C'est aussi pour cela que le job `image` analyse l'image **avant** de la publier.

#### Correspondance avec la PSSI après la partie B

| Règle | Contrôle automatique | État actuel du code |
|---|---|---|
| R1 | gitleaks (bloquant) | Conforme. Les images publiées avant la partie A contiennent encore les secrets révoqués. |
| R3 | pip-audit et Trivy `fs`/`image` (bloquants) | **Non conforme** : 1 CVE haute dans l'image (libzstd1), dépendances Python vulnérables |
| R4 | Bandit (bloquant, sévérité moyenne et plus) et Semgrep (rapport) | **Non conforme** : injection SQL, désérialisation YAML, bind 0.0.0.0 |
| R5 | Scan Trivy de l'image avant publication | Image slim, non root. CVE de l'image de base à corriger. |
| R6 | SBOM CycloneDX archivé 90 jours | Conforme : artefact `sbom-cyclonedx` |
| R10 | Rétention de 90 jours de l'artefact SBOM | Partiel : la rétention des journaux du dépôt est à vérifier dans Settings › Actions |

Tant que ces problèmes ne sont pas corrigés, **aucune PR ne peut être fusionnée dans `main`**. Le pipeline applique la PSSI et en produit la preuve.

### Partie C – Remédiation, non-régression et conformité

Tout le travail est fait sur la branche `fix/securite`. L'historique des commits suit la méthode demandée : d'abord les tests, ensuite les corrections.

#### Correction des failles (étape 9)

**Méthode.** Les tests de `tests/test_security.py` ont été écrits et commités **avant** toute correction (commit `test: tests de non-régression sécurité`). On les a exécutés sur l'ancien code, puis le code a été corrigé. Pour chaque faille, il y a au moins un test qui prouve la correction et, si nécessaire, un test qui vérifie que la fonctionnalité marche toujours.

| Faille (outil, règle) | Test de non-régression | Correction |
|---|---|---|
| Injection SQL (Bandit B608, Semgrep `tainted-sql-string`), `app/routes.py` | `test_recherche_injection_sql_ne_renvoie_rien` : `?q=' OR '1'='1` doit renvoyer `[]`. `test_recherche_jokers_sql_traites_comme_du_texte` : `?q=%` ne doit pas tout renvoyer | **Requête paramétrée** `LIKE ? ESCAPE '\'`. Les jokers `%` et `_` saisis par l'utilisateur sont échappés : ils sont traités comme du texte |
| Désérialisation YAML (Bandit B506, Semgrep `avoid-pyyaml-load`), `app/routes.py` | `test_import_yaml_objet_python_refuse` : un document `!!python/object/apply:os.system` doit être refusé avec un **400**. `test_import_yaml_qui_n_est_pas_une_liste_refuse` | `yaml.safe_load`, qui n'instancie aucun objet Python. Une `YAMLError` renvoie 400, et seules les listes sont acceptées |
| Serveur de développement (Bandit B104, Semgrep `avoid_app_run_with_bad_host`), `wsgi.py` | `test_serveur_dev_sans_debug` et `test_serveur_dev_pas_sur_toutes_les_interfaces` : `Flask.run` est remplacé par une fonction qui enregistre ses arguments | Écoute sur `127.0.0.1` par défaut (surchargeable avec `FLASK_RUN_HOST`). Le débogueur n'est actif que si `FLASK_DEBUG=1`, jamais par défaut. En recette et en production, c'est gunicorn qui sert l'application |
| Fonctionnalité conservée | `test_recherche_fonctionne_toujours` et `test_import_yaml_valide_fonctionne_toujours` | – |

**Avant correction** (ancien code, Python 3.12) : **6 tests échouent**. Les 2 qui passent sont les tests de fonctionnalité, ce qui est attendu.

```
PASSED tests/test_security.py::test_recherche_fonctionne_toujours
PASSED tests/test_security.py::test_import_yaml_valide_fonctionne_toujours
FAILED tests/test_security.py::test_recherche_injection_sql_ne_renvoie_rien
FAILED tests/test_security.py::test_recherche_jokers_sql_traites_comme_du_texte
FAILED tests/test_security.py::test_import_yaml_objet_python_refuse - assert ...
FAILED tests/test_security.py::test_import_yaml_qui_n_est_pas_une_liste_refuse
FAILED tests/test_security.py::test_serveur_dev_sans_debug - assert True is n...
FAILED tests/test_security.py::test_serveur_dev_pas_sur_toutes_les_interfaces
6 failed, 2 passed
```

Sur l'ancien code, la charge `' OR '1'='1` produit la requête `... LIKE '%' OR '1'='1%'`. Le `LIKE '%'` correspond à tous les titres, donc **toutes les tâches** sont renvoyées. Quant à la charge YAML, elle **exécute réellement** `os.system` puis renvoie 201.

**Après correction** : **17 tests sur 17 passent**, dont les 9 tests fonctionnels existants.

```
PASSED tests/test_security.py::test_recherche_injection_sql_ne_renvoie_rien
PASSED tests/test_security.py::test_recherche_fonctionne_toujours
PASSED tests/test_security.py::test_recherche_jokers_sql_traites_comme_du_texte
PASSED tests/test_security.py::test_import_yaml_objet_python_refuse
PASSED tests/test_security.py::test_import_yaml_qui_n_est_pas_une_liste_refuse
PASSED tests/test_security.py::test_import_yaml_valide_fonctionne_toujours
PASSED tests/test_security.py::test_serveur_dev_sans_debug
PASSED tests/test_security.py::test_serveur_dev_pas_sur_toutes_les_interfaces
17 passed
```

Contrôles après correction :
- Bandit (`--severity-level medium`) : aucune alerte.
- Semgrep : **0 résultat**. Les 3 alertes `dependabot-missing-cooldown` ont aussi été traitées en ajoutant `cooldown: default-days: 7` dans `dependabot.yml`. Dependabot attend désormais 7 jours avant de proposer une nouvelle version, ce qui limite le risque d'adopter une version compromise juste après sa publication.

#### Mise à jour des dépendances (étape 10)

| Paquet | Avant | Après | Origine |
|---|---|---|---|
| Flask | 3.0.3 | **3.1.3** | pip-audit (PYSEC-2026-2151) |
| Werkzeug | 3.0.3 | **3.1.9** | pip-audit (6 vulnérabilités) |
| Jinja2 | 3.1.4 | **3.1.6** | pip-audit, et PR Dependabot (jinja2 3.1.6) |
| PyYAML | 6.0.2 | **6.0.4** | PR Dependabot |
| requests | 2.31.0 | **2.34.2** | pip-audit, et PR Dependabot (requests 2.34.2) |
| gunicorn | 22.0.0 | 22.0.0 (inchangé) | Aucune vulnérabilité connue. La dernière version est la 27, une montée majeure : elle est reportée à une PR dédiée, plutôt que de mélanger correctif de sécurité et changement de comportement |

Les versions retenues sont celles des PR Dependabot quand elles existaient. Ces PR pourront donc être fermées : leur contenu est intégré. `pytest` et `ruff` (dépendances de développement) ne sont pas livrés en production, donc ne relèvent pas de R3, et n'ont pas été modifiés. Leur montée majeure pourrait introduire de nouvelles règles de lint.

Résultats :
- `pip-audit -r requirements.txt` : **No known vulnerabilities found**.
- Trivy `fs` : 0 vulnérabilité, toutes sévérités confondues.
- Tests : 17 sur 17.

`requests` n'est importé nulle part dans le code. Le supprimer réduirait la surface d'attaque, et cela vaut une PR à part.

**Image.** La CVE-2026-124851 (`libzstd1`, haute) venait des paquets Debian de l'image de base. On l'a corrigée en ajoutant `apt-get upgrade` dans l'étape finale du `Dockerfile`, ce qui applique les correctifs publiés depuis la construction de `python:3.12-slim`. Après reconstruction :
- Trivy image : **0 vulnérabilité haute ou critique** ;
- l'image démarre, `/health` répond ;
- l'injection renvoie `[]` ;
- le processus tourne toujours en UID 10001.

#### Exception documentée (étape 11)

Aucune vulnérabilité haute ou critique sans correctif applicable ne subsiste. Le fichier `.trivyignore` contient donc une **exception fictive** (`CVE-2099-0001`), qui sert à montrer le format :

```
# Identifiant   : CVE-2099-0001 (fictif)
# Composant     : libexemple1 (paquet Debian de l'image de base python:3.12-slim)
# Justification : correctif non publié par Debian ; la bibliothèque n'est pas utilisée
#                 par l'application, le conteneur tourne sans root (UID 10001).
# Validé par    : RSSI VinciTasks (fictif), le 2026-12-02
# Expiration    : 2027-01-01 (30 jours)
CVE-2099-0001 exp:2027-01-01
```

Le suffixe `exp:` fait expirer l'exception **automatiquement**. Après le 2027-01-01, Trivy remonte de nouveau la vulnérabilité et le job repasse au rouge, sans qu'il faille penser à retirer la ligne. La limite de 30 jours de R8 est donc appliquée par l'outil lui-même, et pas seulement par la procédure.

#### Matrice de conformité PSSI (étape 12)

| Règle | Contrôle automatisé | Où dans le pipeline | Preuve produite | Limite ou risque résiduel |
|---|---|---|---|---|
| **R1** Aucun secret, révocation sous 24 h | gitleaks sur **tout l'historique**, plus le hook pre-commit gitleaks et la push protection GitHub | `security.yml` › `secrets` (push, PR, lundi), poste du développeur, côté serveur GitHub | Statut du check requis, résumé « No leaks detected », `.gitleaksignore` daté | Le hook pre-commit se contourne (`--no-verify`) et doit être installé par chacun. La **révocation** reste manuelle. Les images publiées avant la partie A (`1.0.0`, `1.1.0`) contiennent encore les secrets révoqués. `.gitleaksignore` n'a pas de date d'expiration, à la différence de `.trivyignore` |
| **R2** Revue distincte, approbation tracée | Ruleset `protection-main` (PR obligatoire, 7 checks requis), CODEOWNERS, environnement `production` avec *Required reviewers* | GitHub (avant merge), `cd.yml` › `deploy-production` (avant déploiement) | Historique des reviews de PR, journal des déploiements avec l'approbateur | La personne qui approuve le déploiement peut être l'auteur du code, rien ne l'interdit encore (option *Prevent self-review* à cocher). Un administrateur peut modifier le ruleset : on l'a fait pour merger la PR #26, ce qui devrait être tracé comme une dérogation (R8) |
| **R3** Pas de vulnérabilité haute ou critique corrigeable en production | pip-audit (bloque sur toute vulnérabilité connue), Trivy `fs` et Trivy `image` (`HIGH,CRITICAL`, `ignore-unfixed`) | `security.yml` › `sca` et `image`, checks requis sur `main` | Journaux des jobs, statut des checks, PR Dependabot | Le scan porte sur le **code** au moment de la PR, pas sur l'image **déjà déployée** : une CVE publiée après la mise en production n'est vue qu'au scan du lundi, et seulement sur `main`. `cd.yml` ne dépend pas de `security.yml` : sur un push direct (bypass), on pourrait publier sans scan. Proposition : `needs:` sur le scan dans le CD, ou rescan quotidien du digest déployé |
| **R4** Analyse à chaque modification, moyenne ou plus bloquante | Bandit `--severity-level medium` (bloquant), Semgrep `p/python` et `p/owasp-top-ten` (rapport SARIF) | `security.yml` › `bandit` et `sast` sur chaque push et PR | Check requis Bandit, alertes dans **Security › Code scanning** | Semgrep **n'est pas bloquant** (choix de l'énoncé) : une alerte de sévérité moyenne ou plus vue seulement par Semgrep ne bloque pas, ce qui est un écart avec R4. Proposition : `semgrep --error --severity ERROR --severity WARNING` comme check requis. L'analyse statique ne voit pas les failles de logique ni de configuration à l'exécution |
| **R5** Image minimale maintenue, non root, analysée avant publication | Trivy image ; Dockerfile `python:3.12-slim` multi-étapes, `USER 10001`, `apt-get upgrade` | `security.yml` › `image` (sur la PR, donc avant le merge qui publie) | Check requis Image, journal Trivy | Le scan porte sur une image reconstruite dans le job de sécurité, **pas sur l'artefact exact** publié par `cd.yml`, puisque le digest diffère. Le caractère non root n'est pas vérifié automatiquement. Proposition : scanner le digest dans `cd.yml` avant le push, et tester `USER` avec un test de structure (container-structure-test) |
| **R6** SBOM produit et conservé pour chaque version | SBOM CycloneDX généré par Trivy | `security.yml` › `image`, artefact `sbom-cyclonedx` | Artefact téléchargeable depuis le run | Le SBOM est lié au **run**, pas à la **version** : il n'est pas joint à la release `vX.Y.Z` et disparaît au bout de 90 jours, alors qu'une version peut rester en production plus longtemps. Proposition : générer le SBOM dans `cd.yml`, le joindre à la release GitHub et l'attacher à l'image (`cosign attest`) |
| **R7** Moindre privilège, secrets en coffre | `permissions: {}` puis droits par job, `persist-credentials: false`, actions épinglées par SHA, secrets d'environnement GitHub | Tous les workflows | Fichiers YAML relus en PR (revue des diffs de permissions) | Aucun outil ne **bloque** un ajout de permission excessive : seule la revue le détecte. Proposition : `zizmor` ou `actionlint` en CI. Les secrets GitHub sont chiffrés et limités par environnement, mais il ne s'agit pas d'un coffre dédié (pas de rotation automatique ni de secrets dynamiques). Proposition : Vault ou un gestionnaire cloud via OIDC |
| **R8** Dérogation justifiée, validée par le RSSI, 30 jours max | `.trivyignore` avec `exp:` : l'expiration est appliquée par Trivy | `security.yml` › `sca` et `image` | Fichier versionné, commentaires (justification, validant, date) | La validation par le RSSI est **déclarative** : n'importe quel contributeur peut modifier `.trivyignore` ou `.gitleaksignore`. Proposition : ajouter ces fichiers au CODEOWNERS avec l'équipe sécurité comme propriétaire obligatoire. Les dérogations au ruleset (désactivation temporaire d'un check) ne sont pas encadrées |
| **R9** Tests dynamiques (DAST) en recette avant la production | **Non couverte.** Seul le smoke test (santé et version) tourne en recette | – | – | Aucun test de sécurité dynamique. **Proposition** : ajouter un job OWASP ZAP *baseline* (`zaproxy/action-baseline`) après `deploy-recette`, dont `deploy-production` dépend (`needs:`), et qui bloque sur les alertes de niveau moyen ou plus. Prévu au Jour 4 |
| **R10** Journaux et preuves conservés 90 jours ou plus | Rétention des artefacts `retention-days: 90` (SBOM). Journaux Actions : 90 jours par défaut | Paramètres du dépôt › Actions, `upload-artifact` | Artefacts et journaux de runs, alertes Code scanning (conservées sans limite) | Aucune marge : 90 jours, c'est exactement le minimum exigé, et un administrateur peut réduire la durée ou supprimer des runs. Les preuves restent sur GitHub et ne sont pas archivées ailleurs. Proposition : export périodique des journaux et des SBOM vers un stockage immuable (bucket en mode WORM) |

**Bilan.** Sept règles sont couvertes par un contrôle automatisé (R1, R3, R4, R5, R6, R7, R10). Deux reposent en partie sur la procédure (R2 pour l'auto-approbation, R8 pour la validation par le RSSI). Une n'est **pas couverte** (R9, DAST). Les principales limites tiennent au décalage entre ce qui est **analysé** (le code et une image reconstruite au moment de la PR) et ce qui est **réellement déployé** (un digest publié par `cd.yml`). Lier le scan, le SBOM et la signature au digest publié rendrait la chaîne de preuve complète.

## Jour 4 – DAST, non-régression, performance du pipeline

> **Note pour le correcteur :** le TP du Jour 4 a été réalisé en binôme sur le dépôt de Lucas C. Merci de consulter ce dépôt pour le Jour 4 : https://github.com/lucascoulombel95100-hue/Codeowners
