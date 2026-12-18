# Backend — SIGRH

Statut : draft
Version : 0.2
Date : 2026-12-16

## 1. Organisation
`api/personnel/` : 112 modèles dans `models.py`, environ 304 routes, 191 migrations (jusqu'à 0191), 35 fichiers de tests (à recompter avant diffusion).

## 2. Modules clés

| Fichier | Rôle |
| --- | --- |
| `utilisateurs.py` | Comptes, rôles, périmètre (`perimetre_ids`, `perimetre_matricules`, `perimetre_tableau_de_bord`, `structures_tableau_de_bord`) |
| `dossiers_en_cours.py` | Courrier et tâches, visibilité, confidentialité |
| `dossiers_perimetre.py` | Collaborateurs et services imputables (supervision seule) |
| `dossiers_fiche.py` | Fiche PDF |
| `fin_carriere.py` | Prévision sur 5 ans, indicateurs, distinctions |
| `retraite.py` | Règle d'âge |
| `cartographie.py` | Postes de travail par structure : liste, saisie, modèle et versement Excel (`PosteTravail`) |
| `situation_optimale.py` | Écarts postes / agents en place, par structure et emploi (`calculer`) |
| `mobilite_interne.py` | Candidats pour les déficits, mutations, positions administratives ; s'appuie sur `mutations.py` et `positions.py` |
| `besoins_fichier.py` | Besoins en personnel chargés par fichier Excel, sans appel (exercice de l'année ouvert automatiquement pour la DRH) |
| `seed_demo.py` | Données de démonstration (refuse si `donnees_reelles`) |

## 3. Données notables
- `Profil.acces_personnel` : `structure` (défaut) ou `tous`.
- `DossierEnCours.confidentiel`.
- `DossierRetraite.Statut.FONCTION_PUBLIQUE`.
- `DistinctionCarriere.agent`, `annee`.
- `PosteTravail` : `structure`, `intitule`, `emploi` (nomenclature), `titulaire` (agent, vide si vacant).
- Journaux : `JournalDossier`, `JournalEffectif`, `VisaDossier`. Aucun journal global.

## 4. Périmètre
`perimetre_matricules` renvoie `None` (tout) pour « tous » ou administrateur ; pour « structure », les matricules de la structure et de ses descendants, supervisés (`_matricules_supervises`).

## 5. API
Nouvelles routes GPEC : `cartographie/` (+ `postes/`, `postes/<id>/`, `modele/`, `fichier/`), `gpeec/situation-optimale/`, `gpeec/mobilite-interne/`. Authentification : jeton. Pagination et filtres : à documenter (à confirmer). Exports longs : `@en_arriere_plan`.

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
| 0184 à 0190 | congés sans campagne, palier sous-directeur, service courrier, accès GRH, inactivité hors ligne, sécurité des comptes, index des listes |
| 0191 | `PosteTravail` (cartographie des postes) |

Application en production : à vérifier avec `SIGRH_ENV_FILE=api\.env` ; la 0191 n'était pas appliquée au 16 décembre 2026 (état de 0184 à 0190 à confirmer).

## 8. Import
`docs/IMPORT_PERSONNEL.md` : fichier `Base_personnel_MPEEP.xlsx`, mot de passe initial `matricule@2026`.

## 9. Tests
`make tests`. Fichiers récents : `test_acces_personnel.py`, `test_dossiers_en_cours.py`, `test_grh.py`, `test_ecrans.py`.

## 10. Points à confirmer
Liste complète des routes, schéma des erreurs, versionnement de l'API.
