# Statistiques et tableau croisé — SIGRH

Statut : draft
Version : 0.2
Date : 2026-12-16

## 1. Principe
Un **cube de données** dynamique expose les effectifs et leurs attributs ; l'utilisateur compose un **tableau croisé dynamique** (TCD) : champs en lignes, en colonnes, valeurs, filtres.

## 2. Limites

| Limite | Valeur |
| --- | --- |
| Champs d'axe | 8 |
| Valeurs | 6 |
| Groupes | 20 000 |

## 3. Fonctions
- **Filtrage croisé** : filtrer un champ restreint les autres.
- **États enregistrés** : sauvegarder et rappeler une composition.
- **Graphiques** : ECharts, tirés du tableau.
- **Export Excel**, exécuté en arrière-plan si long.
- **État des retraités** : liste des agents partis.

## 4. États composés
Un état est une suite de **blocs** ; chaque bloc a un tableau (à gauche), un graphique (à droite) et un « À retenir » rédigé automatiquement. Les **indicateurs clés** sont tout en haut de l'état. L'état modèle compte **18 blocs** :

| Série | Blocs |
| --- | --- |
| Personnel | structures, programmes, types d'agents, catégories et grades, pyramide des âges, départs à la retraite, familles d'emploi, emplois, statut (blocs 1 à 9) |
| Retraite | projection de sortie de carrière pour motif de limite d'âge ; agents admis à faire valoir leur droit à la retraite sur la période (blocs 10 et 11) |
| Vie de carrière | absences et permissions, formations suivies, notations, procédures disciplinaires, sanctions, prestations sociales (par année), dossiers de retraite (par statut) (blocs 12 à 18) |

Les blocs de vie de carrière lisent leur propre source ; ils ne sont pas filtrés par un clic sur un bloc du personnel, et leurs chiffres comptent des enregistrements (une absence, une sanction), pas des personnes.

- **Survol d'un chiffre** : une bulle liste les agents concernés (nom, matricule, grade, direction).
- **Clic sur un chiffre** : export Excel des agents concernés, avec leurs informations.
- **Exporter** (en-tête de bloc) : classeur du bloc avec une feuille « Agents concernés ».
- Un état déjà enregistré ne contient pas les blocs ajoutés après lui : **Rétablir le modèle** les ajoute.
- Le titre, la source et le chapeau de l'état ne sont plus affichés ni modifiables.

## 5. Présentation des structures
Direction générale sur une ligne ; Cabinet détaillé par ses directions ; rien au-dessous.

## 6. Portée
Les chiffres respectent le périmètre du compte (« Données du personnel »). Un compte « structure » ne voit que sa branche. À confirmer : application stricte à tous les états composés.

## 7. Droits
Module « Statistiques & RBAC » : lecture pour consulter, saisie pour enregistrer des états.

## 8. Points ouverts
Définition officielle de chaque indicateur (effectif, ancienneté, âge moyen) à valider avec la DRH.
