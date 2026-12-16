# Conventions — SIGRH

Statut : draft
Version : 0.1
Date : 2026-12-07

## 1. Langue
Interface, messages, commentaires métier et noms de modèles en français. Noms techniques courants en anglais acceptés.

## 2. Git
Branche courante : `feature/mon-espace-tableaux-de-bord`. Commits par lots cohérents, chaque commit doit compiler. Hooks respectés, jamais contournés. Push seulement sur demande.

## 3. Structure
`api/` (Django), `client/` (React), `docs/`, `Templates/`, `scripts/import_personnel/`, `api/deploiement/`.

## 4. Nommage
Modèles et fonctions métier en français, sans accents dans les identifiants. Écrans : `NomScreen.tsx`.

## 5. Qualité
`make tests` et `make verifier` avant tout commit ; le front passe `tsc` (pas d'imports inutilisés).

## 6. Migrations
Une migration par changement de modèle, jamais modifiée après application. Appliquer en production par `make migrer-production`, après sauvegarde.

## 7. Règles pour les agents (IA)
- Lire ce dossier avant de modifier.
- Ne rien appliquer en production.
- Tester en SQLite ; ne pas supposer que le terminal pointe sur la production.
- Marquer « à confirmer » ce qui n'est pas vérifié.

## 8. Règles métier à ne pas contredire
Retraite 60/65 ans au 31 décembre ; imputation aux supervisés ; confidentialité ; contractuels hors programmation ; présentation des structures (DG sur une ligne, Cabinet par directions).

## 9. Glossaire

| Terme | Sens |
| --- | --- |
| DRH | Direction des ressources humaines |
| DAAF | Direction des affaires administratives et financières |
| DSI | Direction des systèmes d'information |
| TAF | « Ce qu'il y a à faire » |
| TCD | Tableau croisé dynamique |
| GPEC | Gestion prévisionnelle des emplois et compétences |
| CGRAE | Caisse générale de retraite des agents de l'État |
| N+1 | Supérieur hiérarchique direct |
| Dotation | Affectation des effectifs après décision |
