# TRD — SIGRH

Statut : draft
Version : 0.1
Date : 2026-12-07

## 1. Vue d'ensemble

Deux applications : API Django/DRF (`api/`) et SPA React (`client/`). En production, le service `SIGRH` (uvicorn, 6 processus, `127.0.0.1:8081`) sert l'API, les WebSockets et le front compilé ; un tunnel Cloudflare publie `https://sk-partners.consulting/sigrh`.

## 2. Pile

| Couche | Choix |
| --- | --- |
| API | Django 5.2, Django REST Framework, jeton `JetonSigrh` |
| Temps réel | Channels, Daphne/uvicorn, un WebSocket par onglet |
| Tâches | Celery + Celery Beat, Redis |
| Fichiers statiques | WhiteNoise |
| PDF | reportlab |
| Base | SQLite en développement, PostgreSQL en production (pool psycopg) |
| Front | React 19, Vite 6, Tailwind 4, TanStack Query, ECharts |
| PWA | vite-plugin-pwa (autoUpdate), base `/sigrh/` |
| Antivirus | ClamAV (démon 127.0.0.1:3310, INSTREAM) |

## 3. Décisions d'architecture

| N° | Décision | Raison |
| --- | --- | --- |
| A-01 | Un seul service sert API et front | Une seule chose à redémarrer |
| A-02 | Jeton d'API dans l'en-tête, pas de session cookie | SPA et mode hors ligne |
| A-03 | Redis séparé du Redis d'autres applications (port 6410, bases 2/3/4) | Isolation |
| A-04 | Périmètre calculé côté serveur (`utilisateurs.py`) | Le front ne décide jamais des droits |
| A-05 | Exports longs par `@en_arriere_plan` | Ne pas bloquer un processus |
| A-06 | Hors ligne : IndexedDB chiffrée, clés AES-GCM non exportables | Données personnelles sur poste partagé |

## 4. Redis

| Base | Usage |
| --- | --- |
| 2 | Broker et résultats Celery |
| 3 | Couches Channels |
| 4 | Cache |

## 5. Tâches planifiées

| Tâche | Fréquence |
| --- | --- |
| `surveiller_echeances` | 6 h |
| `synchroniser_positions` | 30 min |
| `purger_taches` | 1 h |
| `purger_medias` | 30 min (médias de messagerie > 48 h) |

## 6. WebSocket
Le client ouvre la connexion, puis envoie `{"type":"auth","token":…}` en premier message ; sans cela, fermeture code 4401.

## 7. Exigences non fonctionnelles

| Domaine | Exigence | État |
| --- | --- | --- |
| Disponibilité | Services redémarrés automatiquement (NSSM) | en place |
| Performance | Limites du tableau croisé : 8 champs, 6 valeurs, 20 000 groupes | en place |
| Sécurité | voir [06](06-securite.md) | partiel |
| Sauvegarde | voir [10](10-sauvegarde.md) | non en place |
| Accessibilité | à auditer | à confirmer |
| Navigateurs | Chrome/Edge récents (PWA) | à confirmer |

## 8. Environnements

Développement : SQLite, `make dev`. Production : PostgreSQL via `SIGRH_ENV_FILE=api\.env`. Un terminal ordinaire pointe sur SQLite : ne jamais y croire que la migration a touché la production.

## 9. Tests
Environ 30 fichiers de tests, 404 tests passants au dernier passage complet. `make tests`, `make verifier`.

## 10. Risques techniques
- Migrations non appliquées en production : 0191 au moins (0184 à 0190 à confirmer).
- Jetons sans expiration ; pas de verrouillage de connexion.
- Pas d'audit global.
