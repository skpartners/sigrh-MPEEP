# Recette — SIGRH

Ce document dit comment vérifier le produit avant de le remettre : l'environnement de recette, les contrôles automatiques et le scénario à dérouler sur appareils réels.

## 1. Environnement de recette

Développement et production partagent aujourd'hui la même machine. Pour qu'un essai ne touche jamais les vraies données, la recette se fait sur une copie séparée :

1. **Une base à part** : une base PostgreSQL `sigrh_recette` (rôle dédié), jamais celle de production.
2. **Un fichier d'environnement à part** : `api/.env.recette`, copié de `api/.env.example`, avec `SIGRH_DB_NAME=sigrh_recette`, une `DJANGO_SECRET_KEY` différente et `DJANGO_ALLOWED_HOSTS` du nom de recette.
3. **Un port à part** et, si le tunnel Cloudflare le publie, un nom d'hôte distinct (jamais `/sigrh` de production).
4. Données : `seed_demo` charge les agents fictifs. La commande refuse d'écraser une base qui contient l'effectif réel (`--forcer` n'est à utiliser que sur la base de recette).

**Garde en place.** Les tests automatiques (`make tests`) refusent de démarrer dans une session qui vise la production (`SIGRH_ENV_FILE` défini). Pour les lancer contre la recette, définir en plus `SIGRH_TESTS_SUR_RECETTE=1`.

## 2. Contrôles automatiques

| Contrôle | Commande | Ce qu'il prouve |
|---|---|---|
| Tests de l'API | `make tests` | Les règles métier et les droits, domaine par domaine |
| Cloisonnement | `personnel/tests/test_cloisonnement.py` | Un simple agent n'atteint le dossier d'aucun tiers, et aucune route d'administration ne lui répond |
| Contrat API / front | `personnel/tests/test_contrat_front.py` | Les types du front correspondent aux réponses réelles |
| Front | `npm --prefix client run lint`, `npm --prefix client test`, `make verifier` | Code, tests et types du front |

## 3. Scénario sur appareils (mode installable et hors ligne)

À dérouler sur **au moins un Android (Chrome) et un iPhone ou iPad (Safari)**, avec un compte de recette. Noter pour chaque ligne : appareil, système, navigateur, résultat (OK / écart), capture en cas d'écart.

| N° | Étape | Résultat attendu |
|---|---|---|
| 1 | Ouvrir l'adresse de recette, se connecter | Page de connexion lisible, saisie sans zoom intempestif, connexion réussie |
| 2 | Installer l'application (Android : « Installer » ; iPhone : « Sur l'écran d'accueil ») | Une icône SIGRH apparaît, l'application s'ouvre en plein écran |
| 3 | Parcourir Accueil, une rubrique, Mon espace | Barre du bas visible (téléphone), onglets débordants derrière « … », aucun texte coupé |
| 4 | Couper le réseau (mode avion), rouvrir l'application | L'indicateur passe à « Hors ligne », les écrans déjà visités restent lisibles |
| 5 | Hors ligne, saisir une demande (congé, par exemple) | La saisie est acceptée et comptée dans l'indicateur « Hors ligne · n » |
| 6 | Rétablir le réseau | La synchronisation envoie la demande, l'indicateur redevient « En ligne », la demande apparaît côté serveur |
| 7 | Couper le réseau **pendant** l'envoi d'un formulaire | Aucune perte : la saisie est reprise au retour du réseau, sans doublon |
| 8 | Publier une nouvelle version (déploiement), garder l'application ouverte | L'application propose d'actualiser, sans rien interrompre ; après actualisation, la nouvelle version est servie |
| 9 | Fermer complètement l'application, la rouvrir | Retour à la session, ou à la connexion si le délai d'inactivité est dépassé |
| 10 | Tourner l'appareil (portrait / paysage), tablette comprise | La mise en page suit, sans chevauchement (barre du haut, cartes, tableaux) |
| 11 | Déposer une photo ou un fichier depuis l'appareil | Le fichier est accepté ; l'antivirus répond |
| 12 | Se déconnecter | Retour à la connexion, les écrans gardés pour le hors ligne ne sont plus lisibles |

Un écart bloquant (perte de saisie, doublon, écran inutilisable) empêche la remise ; les écarts d'affichage se corrigent par lot.

## 4. Ce que la recette ne couvre pas

- **Test d'intrusion externe** (audit S6, suite) : à confier à un prestataire indépendant, sur l'environnement de recette.
- **Double authentification** des comptes à privilèges (audit S10) : non en place ; à décider avec le client.
- **Essai de restauration** des sauvegardes (audit E5/E-sauvegarde) : à jouer sur la base de recette, voir `10-sauvegarde.md`.
