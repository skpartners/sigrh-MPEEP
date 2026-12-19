# SIGRH — Portefeuille de l'État

Système intégré de gestion des ressources humaines du Ministère du Portefeuille de l'État et des Entreprises Publiques.

Deux parties, dans ce dépôt :

| Partie | Dossier | Technique |
|---|---|---|
| API | `api/` | Django, Django REST, Channels (temps réel), Celery |
| Interface | `client/` | React, TypeScript, Vite (application installable, utilisable hors ligne) |

L'authentification est un jeton `Authorization: Token …`, pas un cookie : l'interface et l'API peuvent vivre sur des hôtes différents.

## En production

Un service Windows (NSSM) sert l'API et l'interface compilée sur `127.0.0.1:8081` ; un tunnel Cloudflare les publie sous `/sigrh`. La base est **PostgreSQL**, les tâches de fond passent par **Celery** et **Redis**, les fichiers déposés sont analysés par **ClamAV**.

| Service | Rôle |
|---|---|
| `SIGRH` | API et interface (uvicorn, 6 processus) |
| `SIGRH-Celery`, `SIGRH-Celery-Beat` | Tâches de fond et tâches planifiées |
| `SIGRH-Redis` | Temps réel, cache, file des tâches |
| `ClamAV-Daemon`, `ClamAV-Freshclam` | Antivirus et sa mise à jour |

Mise à jour (console PowerShell **administrateur**, à la racine du dépôt) :

```powershell
make deploiement
```

Installation d'un serveur, variables de `api/.env`, sauvegarde et restauration : voir [`docs/sigrh/13-installation.md`](docs/sigrh/13-installation.md) et [`docs/sigrh/10-sauvegarde.md`](docs/sigrh/10-sauvegarde.md). Les scripts sont dans `api/deploiement/`. Chaque variable de `api/.env` est commentée dans `api/.env.example`. `make aide` liste toutes les commandes.

Une migration de la base de production se lance par `make migrer-production` (qui lit `api/.env`) ; `make migrer`, lui, vise la base de développement.

## En développement

La base de développement est un fichier SQLite (`api/db.sqlite3`). Premier lancement, une fois :

```powershell
make installer
make migrer
uv --directory api run python manage.py seed_demo
```

Puis, à chaque fois :

```powershell
make dev
```

L'API écoute sur http://127.0.0.1:8101 et l'interface sur http://127.0.0.1:9100/sigrh/. `make tests` lance les tests de l'API, `make verifier` contrôle Django et compile le front sans rien produire. Pour la qualité du front : `npm --prefix client run lint` et `npm --prefix client test`.

Les comptes de démonstration viennent de `seed_demo` (`api/personnel/management/commands/seed_demo.py`). Ils n'existent que sur un poste de développement : ne jamais lancer cette commande sur la base de production.

## Comment ça fonctionne

**Variables d'environnement.** L'API lit `api/.env` (hors dépôt). Les origines autorisées à appeler l'API sont dans `SIGRH_SPA_ORIGINS`. Sans `SIGRH_DB_ENGINE`, SQLite est utilisée ; avec `SIGRH_DB_ENGINE=postgres`, les paramètres `SIGRH_DB_*` s'appliquent (au plus `SIGRH_DB_POOL_MAX` connexions par processus, 8 par défaut, le serveur PostgreSQL étant partagé).

**Redis et Celery.** Les rappels d'échéances de la campagne de congés, la veille des retours, la sauvegarde et le nettoyage des fichiers tournent avec Celery sur le Redis du poste (bases 2 à 4, hors de celles des autres projets) : `CELERY_BROKER_URL`, `CHANNEL_LAYERS_REDIS_URL`, `CACHE_REDIS_URL`. Sans `CELERY_BROKER_URL`, le serveur garde sa boucle interne et les traitements longs se font dans la requête. En développement : `make celery-worker` et `make celery-beat`.

**Traitements longs.** Les imports et exports lourds (PDF, classeurs, archives) sont confiés à un worker : la vue répond 202, l'interface attend la fin toute seule et affiche l'avancement dans l'en-tête, visible seulement de celui qui l'a lancé. Pour confier une vue à Celery : décorateur `@en_arriere_plan("Libellé")` (`api/personnel/taches.py`), avec `progresser(pourcentage, message)` pour annoncer l'avancement. Les résultats se gardent 24 h.

**Temps réel.** Un WebSocket (`/ws/`) pousse les messages, les lectures et les notifications. Le client envoie son jeton dans le premier message, jamais dans l'adresse ; sans authentification valide sous 10 s, la connexion est fermée. Seules les origines de `SIGRH_SPA_ORIGINS` peuvent l'ouvrir. Sans lui, l'interface se rafraîchit périodiquement.

**Nouvelle version.** L'interface compare le build qu'elle a chargé à celui du serveur (au retour sur l'onglet, au retour du réseau, toutes les cinq minutes) et propose d'actualiser sans rien interrompre.

**Messagerie.** Photos, documents, notes vocales et vidéos se joignent aux messages (15 Mo et 5 fichiers au plus). Le fichier n'est gardé que 48 h ; le texte reste.

**Passer de SQLite à PostgreSQL.** Créer le rôle et la base (`CREATE ROLE sigrh LOGIN PASSWORD '…'; CREATE DATABASE sigrh OWNER sigrh ENCODING 'UTF8';`), sauvegarder `api/db.sqlite3` avec ses fichiers `-wal` et `-shm`, exporter (`manage.py dumpdata --natural-foreign --natural-primary -e contenttypes -e auth.permission -e sessions --indent 1 -o donnees.json`), renseigner `SIGRH_DB_*` dans `api/.env`, lancer `migrate` puis `loaddata donnees.json`, et redémarrer les trois services.

## Documentation

Le dossier [`docs/sigrh/`](docs/sigrh/README.md) décrit le produit (contexte, exigences, architecture, parcours, sécurité, guides d'utilisation, sauvegarde, statistiques, installation). Les documents Word se génèrent depuis ces fichiers : voir [`docs/sigrh/word/README.md`](docs/sigrh/word/README.md). L'import du fichier du personnel est expliqué dans [`docs/IMPORT_PERSONNEL.md`](docs/IMPORT_PERSONNEL.md). Le journal des changements est dans [`CHANGELOG.md`](CHANGELOG.md).
