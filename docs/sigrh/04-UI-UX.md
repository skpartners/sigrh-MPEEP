# UI/UX — SIGRH

Statut : draft
Version : 0.1
Date : 2026-12-07

## 1. Principes
1. Français partout, vocabulaire de l'administration ivoirienne.
2. Une page = une tâche ; les tableaux ont une vraie table, avec en-tête de filtres.
3. Les boutons d'action se placent dans l'en-tête de page.
4. L'urgence et la confidentialité se voient : badge « Urgent », badge « Confidentiel » en rouge avec coche.
5. Les listes de personnes montrent le nom et le matricule, sans fonction.

## 2. Navigation
Deux cartes en tête : **GRH** et **Mon espace**. Menu utilisateur : Secrétariat, Paramètres.

- GRH : Carrières & Actes, Formations, GPEC, Communication, Projets et études RH, Statistiques.
- Mon espace : Profil agent, Dossiers en cours, Tableau de bord, Ma team, validations.

## 3. Écrans principaux

| Écran | Fichier |
| --- | --- |
| Dossiers en cours | `client/src/screens/mon-espace/DossiersEnCoursScreen.tsx` |
| Bordereau d'imputation | `mon-espace/BordereauFiche.tsx`, `SelecteurPersonnes.tsx` |
| Fin de carrière | `screens/carrieres/FinCarriereScreen.tsx` |
| Distinctions | `screens/grh/DistinctionsScreen.tsx` |
| Utilisateurs | `screens/UtilisateursScreen.tsx` |

## 4. Direction visuelle
Couleurs et logo réglés dans Paramètres (ministère). Styles dans `client/src/styles/app.css` ; Tailwind 4. Gabarits d'origine dans `Templates/`.

## 5. États
Chargement, vide, erreur : à documenter écran par écran (à confirmer).

## 6. Accessibilité
Pas d'audit réalisé. Décision ouverte : audit WCAG 2.1 AA.

## 7. Hors ligne
Bandeau d'état de connexion et file d'actions (à confirmer l'emplacement exact).
