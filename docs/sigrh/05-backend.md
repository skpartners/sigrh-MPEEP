# Backend — SIGRH

Statut : draft
Version : 0.1
Date : 2026-12-07

## 1. Organisation
`api/personnel/` : environ 32 000 lignes, 111 modèles dans `models.py`, 295 routes, 185 migrations (jusqu'à 0183), 30 fichiers de tests.

## 2. Modules clés

| Fichier | Rôle |
| --- | --- |
| `utilisateurs.py` | Comptes, rôles, périmètre (`perimetre_ids`, `perimetre_matricules`, `perimetre_tableau_de_bord`, `structures_tableau_de_bord`) |
| `dossiers_en_cours.py` | Courrier et tâches, visibilité, confidentialité |
| `dossiers_perimetre.py` | Collaborateurs et services imputables (supervision seule) |
| `dossiers_fiche.py` | Fiche PDF |
| `fin_carriere.py` | Prévision sur 5 ans, indicateurs, distinctions |
| `retraite.py` | Règle d'âge |
| `seed_demo.py` | Données de démonstration (refuse si `donnees_reelles`) |

## 3. Données notables
- `Profil.acces_personnel` : `structure` (défaut) ou `tous`.
- `DossierEnCours.confidentiel`.
- `DossierRetraite.Statut.FONCTION_PUBLIQUE`.
- `DistinctionCarriere.agent`, `annee`.
- Journaux : `JournalDossier`, `JournalEffectif`, `VisaDossier`. Aucun journal global.

## 4. Périmètre
`perimetre_matricules` renvoie `None` (tout) pour « tous » ou administrateur ; pour « structure », les matricules de la structure et de ses descendants, supervisés (`_matricules_supervises`).

## 5. API
Authentification : jeton. Pagination et filtres : à documenter (à confirmer). Exports longs : `@en_arriere_plan`.

## 6. Tâches
Voir [02](02-TRD.md) §5.

## 7. Migrations récentes

| N° | Objet |
| --- | --- |
| 0179 | `Profil.acces_personnel` |
| 0180 | `DossierEnCours.confidentiel` |
| 0181 | statut « Fonction publique » |
| 0182 | distinction rattachée à un agent |
| 0183 | année de la distinction |

Aucune appliquée en production à la date du document (migrations 0167 à 0183 en attente).

## 8. Import
`docs/IMPORT_PERSONNEL.md` : fichier `Base_personnel_MPEEP.xlsx`, mot de passe initial `matricule@2026`.

## 9. Tests
`make tests`. Fichiers récents : `test_acces_personnel.py`, `test_dossiers_en_cours.py`, `test_grh.py`, `test_ecrans.py`.

## 10. Points à confirmer
Liste complète des routes, schéma des erreurs, versionnement de l'API.
