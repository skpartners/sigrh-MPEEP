# Installation — SIGRH

Statut : draft
Version : 0.1
Date : 2026-12-07

## 1. Poste de développement
Prérequis : Python (via `uv`), Node.js, Make. Copier `api/.env.example` vers `api/.env`.

```powershell
make installer
make migrer
make dev
```

API : port 8101 ; front : port 9100. Base SQLite par défaut. `make tests` lance les tests.

## 2. Variables (`api/.env`)
`DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `SIGRH_SPA_ORIGINS`, `DJANGO_SECRET_KEY`, `SIGRH_HTTPS`, `SIGRH_CLAMAV*`, `CHANNEL_LAYERS_REDIS_URL`, `SIGRH_ADMIN_*`, ainsi que les paramètres PostgreSQL.

### La clé secrète (`DJANGO_SECRET_KEY`)
Elle doit compter 50 caractères au moins et rester propre à ce serveur. Elle signe les **QR codes de vérification** imprimés sur les états de dossier, ainsi que les liens temporaires vers les fichiers. **La changer invalide tous les QR codes déjà imprimés** (la page publique de vérification ne les reconnaît plus) et les liens en cours. Il faut donc la conserver avec les sauvegardes (coffre du client, jamais dans le dépôt) et ne la faire tourner qu'en cas de fuite, en prévenant les services qui ont des états imprimés en circulation. Une clé dédiée aux QR codes est une évolution possible : elle permettrait de faire tourner la clé générale sans toucher aux états imprimés.

## 3. Serveur de production
Services Windows (NSSM) : `SIGRH`, `SIGRH-Celery`, `SIGRH-Celery-Beat`, `SIGRH-Redis` (127.0.0.1:6410), `ClamAV-Daemon` (127.0.0.1:3310), `ClamAV-Freshclam`.

Scripts dans `api/deploiement/` (PowerShell, en administrateur) :
`install-redis-sigrh.ps1`, `install-clamav-nssm.ps1`, `install-service-sigrh.ps1`, `install-services-celery-sigrh.ps1`, `verifier-clamav.ps1`.

Cibles Make : `build`, `service-*`, `redis-installer`, `celery-installer`, `clamav-verifier`, `deploiement`.

## 4. Publication
Le service écoute en `127.0.0.1:8081`. Un tunnel Cloudflare publie `https://sk-partners.consulting/sigrh`. Le front est compilé avec la base `/sigrh/`.

## 5. Migrations en production
Un terminal ordinaire utilise SQLite. Pour la production :

```powershell
make migrer-production
```

(équivaut à définir `SIGRH_ENV_FILE=api\.env`). Faire un dump avant ([10](10-sauvegarde.md)). Migrations en attente : 0167 à 0183.

## 6. Import du personnel
Voir `docs/IMPORT_PERSONNEL.md`. Mot de passe initial `matricule@2026`.

## 7. Redémarrer un service
Console administrateur : redémarrer le service via NSSM. Les fichiers YAML sont relus à chaud, pas le code.

## 8. Vérifications après déploiement
Connexion, ouverture d'un dossier, dépôt d'un fichier (antivirus), notification temps réel, tâche Celery visible.
