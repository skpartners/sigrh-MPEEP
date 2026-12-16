# Statistiques et tableau croisé — SIGRH

Statut : draft
Version : 0.1
Date : 2026-12-07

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

## 4. Présentation des structures
Direction générale sur une ligne ; Cabinet détaillé par ses directions ; rien au-dessous.

## 5. Portée
Les chiffres respectent le périmètre du compte (« Données du personnel »). Un compte « structure » ne voit que sa branche. À confirmer : application stricte à tous les états composés.

## 6. Droits
Module « Statistiques & RBAC » : lecture pour consulter, saisie pour enregistrer des états.

## 7. Points ouverts
Définition officielle de chaque indicateur (effectif, ancienneté, âge moyen) à valider avec la DRH.
