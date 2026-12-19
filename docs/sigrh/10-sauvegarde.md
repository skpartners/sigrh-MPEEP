# Sauvegarde — SIGRH

Statut : draft
Version : 0.3
Date : 2026-12-19

## 1. Constat
Au 7 décembre, aucune sauvegarde automatique n'existait. Depuis le 10 décembre, une commande de sauvegarde chiffrée et
son essai de restauration sont dans le dépôt (§3) ; la mise en service reste à faire.

## 2. Quoi sauvegarder

| Élément | Où | Criticité |
| --- | --- | --- |
| Base PostgreSQL | serveur de production | critique |
| Fichiers déposés (pièces, documents) | dossier média de l'API (à confirmer le chemin) | critique |
| `api/.env` | serveur | critique, stockage chiffré |
| Configuration NSSM des services | serveur | utile |
| Redis | éphémère (files, cache) | non nécessaire |
| Signatures de ClamAV | rechargées par Freshclam | non nécessaire |

## 3. Mise en place

### Ce qui est sauvegardé
La base et le dossier `api/media` (sans les fichiers de travail), dans une archive chiffrée `sigrh-AAAAMMJJ-HHMMSS.sauve`.
**Non compris** : `api/.env` (secrets). En garder une copie à l'écart, avec la clé de sauvegarde.

### Mise en place (une fois)
Dans une console, dossier `api` :

1. `.venv\Scripts\python.exe manage.py sauvegarder --nouvelle-cle`
2. Inscrire la ligne affichée dans `api\.env`, **et la noter hors du serveur** : sans elle, aucune restauration n'est possible.
3. Ajouter dans `api\.env` `SIGRH_SAUVEGARDE_COPIE=<dossier sur un disque externe>`.
4. En console administrateur : `.\deploiement\planifier-sauvegarde.ps1`

L'essai hebdomadaire crée puis supprime une base jetable : le compte PostgreSQL doit avoir le droit `CREATEDB`.

### Fonctionnement
Tous les jours à 13 h (rattrapé au démarrage suivant), et le vendredi à 14 h un essai de restauration. Archives gardées
30 jours (`SIGRH_SAUVEGARDE_JOURS`), jamais moins de sept. Journal : `api/logs/sauvegarde.log`. Un échec de sauvegarde
notifie les administrateurs dans l'application ; un échec de l'essai n'apparaît que dans le journal.

### Restaurer après un sinistre
1. Réinstaller l'application, remettre `api\.env`.
2. Charger les réglages : `$env:SIGRH_ENV_FILE = "$PWD\.env"`
3. Déballer : `.venv\Scripts\python.exe manage.py restaurer <archive> --vers C:\restauration`
4. Arrêter le service SIGRH.
5. Dans une base **vide** : `pg_restore --no-owner -h <hôte> -U <compte> -d <base> C:\restauration\base.dump`
6. Copier `C:\restauration\media` vers `api\media`.
7. Redémarrer, vérifier la connexion et un dossier avec pièce jointe.
8. Supprimer `C:\restauration` : son contenu n'est plus chiffré.

## 4. Objectifs proposés (à valider par le client)

| Objectif | Valeur proposée | Pourquoi |
| --- | --- | --- |
| Fréquence | une sauvegarde par jour (13 h) | les données évoluent en journée, pas à la minute |
| Point de reprise (perte maximale acceptée) | 24 heures | découle de la fréquence ; plus court = base répliquée, hors périmètre |
| Délai de reprise (retour en service) | 4 heures ouvrées | réinstaller, restaurer, vérifier (§3) |
| Conservation | 30 jours, jamais moins de 7 archives | déjà appliqué (`SIGRH_SAUVEGARDE_JOURS`) |
| Conservation longue | 12 sauvegardes mensuelles : **non prévue**, à décider | la commande ne la fait pas |
| Copie hors du serveur | obligatoire (`SIGRH_SAUVEGARDE_COPIE`, disque externe ou partage) | la perte du serveur emporte aussi les archives locales |
| Clé de chiffrement | notée hors du serveur, avec une copie de `api\.env`, chez deux personnes | sans elle, aucune archive n'est lisible |

Suivi automatique : `/api/v1/health/detail/` passe la sauvegarde à « ko » quand la dernière archive a plus de 36 heures.

## 5. Avant une migration
`make deploiement` (script `api\deploiement\deployer.ps1`) fait une sauvegarde complète avant les migrations et s'arrête si elle échoue.

### Essai de restauration sur une machine neuve (à faire une fois, avant la remise)
L'essai hebdomadaire (`restaurer --essai`) prouve que l'archive se relit dans une base jetable ; il ne prouve pas la procédure
complète. À réaliser une fois sur un poste vierge, en suivant §3 « Restaurer après un sinistre » **sans rien d'autre que
l'archive, la clé et la copie de `.env`**, puis noter ici la date, la durée mesurée et les écarts :

| Date | Réalisé par | Durée | Écarts constatés |
| --- | --- | --- | --- |
| à faire | | | |

## 6. Responsabilités
À désigner (DSI ?). Décision ouverte.

## 7. Indicateurs
Date de la dernière sauvegarde réussie, taille, dernier test de restauration : à suivre.

## 8. Risques actuels
Tant que la tâche planifiée n'a pas réussi, la perte du serveur reste la perte des données.

## 9. Prochaines étapes
Désigner le responsable, mettre en service, brancher le disque de copie, faire l'essai sur machine neuve (§5), valider les objectifs (§4).
