# Dossier de cadrage — SIGRH

Statut : draft · Version 0.2 · 16 décembre 2026

Ce dossier décrit **le produit tel que le code le fait aujourd'hui** (dépôt `SIGRH-MPEEP`, branche `feature/mon-espace-tableaux-de-bord`), puis fixe ce qui reste à décider. Il suit la même ossature que le dossier de cadrage d'e-MINADERPV.

| N° | Document | Contenu |
| --- | --- | --- |
| 00 | [Contexte](00-contexte.md) | Le ministère, le produit, les acteurs, les circuits, décisions D-01 à D-14 |
| 01 | [PRD](01-PRD.md) | Exigences fonctionnelles par module, règles métier, critères de succès |
| 02 | [TRD](02-TRD.md) | Décisions d'architecture, pile, vues, exigences non fonctionnelles |
| 03 | [AppFlow](03-AppFlow.md) | Les parcours, droits, états, notifications, erreurs |
| 04 | [UI/UX](04-UI-UX.md) | Principes, navigation, inventaire des écrans, direction visuelle |
| 05 | [Backend](05-backend.md) | Modules, modèle de données, API, tâches, migrations |
| 06 | [Sécurité](06-securite.md) | Exigences, état constaté, réserves |
| 07 | [Conventions](07-conventions.md) | Langue, git, structure, nommage, qualité, règles pour les agents, glossaire |
| 08 | [Guide d'utilisation](08-guide-utilisation.md) | Ce que fait chaque écran, par profil |
| 09 | [Guide de la sécurité](09-guide-securite.md) | Ce qui protège la plateforme, sans jargon |
| 10 | [Sauvegarde](10-sauvegarde.md) | Quoi, où, restauration, et ce qui n'est pas encore en place |
| 11 | [Statistiques et tableau croisé](11-statistiques.md) | Le cube, le tableau croisé dynamique, les états composés |
| 12 | [Cas d'usage](12-cas-d-usage.md) | De l'ouverture de la connexion à la fin de carrière : l'histoire complète, cas fictif |
| 13 | [Installation](13-installation.md) | Poste de développement et serveur de production |
| 14 | [Recette](14-recette.md) | Environnement de recette, contrôles automatiques, scénario sur appareils |

Les Word se génèrent depuis ces fichiers : voir [word/README.md](word/README.md).

## Documents du dépôt que ce dossier complète

`README.md` (démarrage local, base, tâches de fond), `docs/IMPORT_PERSONNEL.md` (import du fichier du personnel),
`api/deploiement/` (installation des services). Quand un chiffre ou un comportement y est
décrit, ce dossier le reprend sans le remplacer : en cas d'écart, le code fait foi.

## Ce que ce dossier ne dit pas

Il n'existe pas, dans le dépôt, de politique de sauvegarde mise en œuvre, de journal d'audit global ni de registre des traitements.
Les documents 06 et 10 le disent sans détour et listent les décisions à prendre.

## Décisions ouvertes à arbitrer en priorité

D-02 (limite de connexion et durée des jetons), D-03 (sauvegardes de la base PostgreSQL et des fichiers),
D-04 (responsable de traitement, déclaration à l'autorité de protection des données), D-06 (déploiement des
migrations en production). Détail dans [00-contexte.md](00-contexte.md) §10.
