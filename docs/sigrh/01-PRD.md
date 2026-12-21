# PRD — SIGRH

Statut : draft
Version : 0.2
Date : 2026-12-16

Ce document dit **ce que le produit doit faire**, module par module, tel que le code le fait aujourd'hui. Ce qui n'est pas vérifié est marqué « à confirmer ».

## 1. Objectifs

1. Un dossier numérique unique par agent, consultable selon les droits du compte.
2. Des demandes (congé, absence, acte, mutation) tracées de bout en bout, avec visas ordonnés.
3. Une GPEC qui va de la cartographie des postes au bilan de satisfaction du recrutement, en passant par les écarts, la mobilité interne et la formation.
4. Une anticipation des départs à la retraite (5 ans) et des distinctions.
5. Des statistiques du personnel produites sans ressaisie.
6. Un fonctionnement tolérant aux coupures de réseau (mode hors ligne).

## 2. Hors périmètre

Paie et solde, signature électronique, interconnexion avec la Fonction publique ou la CGRAE, recrutement par concours (seule la dotation après concours est suivie).

## 3. Exigences par module

### 3.1 Dossier de l'agent (Mon espace → Profil agent)
- F-01 Fiche d'état civil, situation administrative, affectations, grades, pièces jointes.
- F-02 Pièces limitées à 10 Mo ; extensions pdf, doc, docx, odt, png, jpg, jpeg, webp ; analyse antivirale de chaque fichier.
- F-03 Un agent ne voit que son dossier, sauf droit contraire (§3.10).

### 3.2 Demandes de l'agent
- F-10 Types : congé, absence, acte, mutation.
- F-11 Circuit : N+1, puis circuit attribué (par défaut chef de service → sous-direction éventuelle → DRH).
- F-12 Chaque visa est horodaté et attribué à une personne ; un rejet est motivé.
- F-13 Planning des congés : paliers agent → hiérarchie → RH → DRH → publié.
- F-14 Après le dernier visa : impression, signature physique et versement de l'original par le secrétariat.

### 3.3 Dossiers en cours (courrier et tâches)
- F-20 Enregistrement d'un courrier (bordereau d'imputation) ou création d'une tâche.
- F-21 Imputation limitée aux personnes **sous la supervision** de l'imputeur (pas à sa hiérarchie).
- F-22 Responsable de l'exécution = responsable du suivi par défaut ; onglets « Ce qu'il y a à faire » (TAF) et « Historique ».
- F-23 Case **Confidentiel** : le dossier n'est visible que des personnes concernées.
- F-24 Les agents de la DRH et de la sous-direction du personnel (DAAF) voient tous les suivis **non confidentiels**.
- F-25 Tri des listes : urgence signalée, puis statut (en cours), puis délai.
- F-26 Fiche PDF du bordereau, avec encadré CONFIDENTIEL le cas échéant.

### 3.4 Gestion administrative
- F-30 Situation administrative, procédures disciplinaires, suivi des congés et des absences, fins de carrière (§3.5), bilan de la gestion de carrière.

### 3.5 Fin de carrière
- F-40 Liste des agents admis à la retraite sur l'année en cours et les quatre suivantes, groupée par année, filtrable par année.
- F-41 Règle d'âge : 60 ans jusqu'à A3, 65 ans de A4 à A7 ; départ au 31 décembre.
- F-42 Indicateurs : départs dans les 5 prochaines années, transmissions à la Fonction publique, etc.
- F-43 Statuts du dossier de retraite, dont « transmis à la Fonction publique » (à confirmer : libellé exact à l'écran).
- F-44 Un report se fait par décret présidentiel (saisi, non calculé).

### 3.6 Distinctions (rubrique « Gestion des politiques de motivation du personnel »)
- F-50 Deux familles : ordre du mérite (Chevalier, Officier, Commandeur — décerné par la Fonction publique) et prix d'excellence (Primature).
- F-51 Une distinction est rattachée à un agent visible du saisisseur, avec grade, année, détail.
- F-52 Table unique, avec filtres en en-tête (structure, emploi, sexe, année, matricule, type).

### 3.7 Formation
- F-60 Élaboration du plan, mise en œuvre du plan, bilan de la formation (sans budget ni montants ; résultats par nature de formation).
- F-61 Collecte des besoins des agents.

### 3.8 GPEC : cartographie, écarts, mobilité interne
- F-75 **Cartographie** des postes de travail par structure : intitulé, emploi attendu (nomenclature), titulaire éventuel. Saisie à l'écran et chargement Excel (tout ou rien, sans doublon au rechargement). Vues tableau et organigramme.
- F-76 **Situation optimale** : par structure et par emploi, postes prévus, agents en place et écart ; postes vacants ; agents sans poste cartographié. Piste proposée pour chaque écart.
- F-77 **Mobilité interne** : pour chaque déficit, candidats en surplus ailleurs sur le même emploi ; demande de mutation (DRH) ; mutations en cours ; positions administratives (détachement, mise à disposition, disponibilité, hors-cadre).
- F-78 Portée : la DRH et l'administrateur voient toutes les structures, un gestionnaire RH la sienne. Seule la DRH demande une mutation ou met un agent en position.

### 3.8 bis Recrutement
- F-70 Besoins en personnel exprimés par les structures : fichiers Excel chargés par la DRH (ou le gestionnaire RH pour sa structure), sans appel ni réponse.
- F-71 Besoins retenus en Conférence interne.
- F-72 Catalogue des mesures nouvelles.
- F-73 Dotation : affectations, mises à disposition, redéploiements. Pas de réaffectation post-concours.
- F-74 Bilan de satisfaction. Les contractuels sont exclus de la chaîne.

### 3.9 Communication et projets
- F-80 Documents publics (notes, circulaires, communiqués) avec relais et accusés de lecture.
- F-81 Projets et études RH : organes, membres, communications.
- F-82 Messagerie interne temps réel (médias conservés 48 h).
- F-83 Tickets d'assistance DSI déposés depuis la page de connexion (limités par adresse et par heure).

### 3.10 Comptes, rôles, droits
- F-90 Rôles : voir [00-contexte](00-contexte.md) §4.
- F-91 Niveaux par module : refus, lecture, saisie, validation. Modules : Dossier Agent, Carrières & Actes, Social & Santé, Formations, Statistiques & RBAC, GPEC, Projets et études RH.
- F-92 **Données du personnel** par compte : « sa structure uniquement » (défaut) ou « tout le personnel ». L'administrateur voit tout.
- F-93 Un utilisateur peut avoir un intérim.

### 3.11 Statistiques
- F-100 Tableau croisé dynamique sur un cube de données, graphiques, états enregistrés, exports Excel (voir [11](11-statistiques.md)).
- F-101 États composés : indicateurs en tête, 18 blocs (personnel, retraite, vie de carrière), survol et export Excel des agents concernés par chaque chiffre.
- F-101 Filtrage croisé ; état des retraités.
- F-102 Présentation des structures : direction générale sur une ligne ; Cabinet détaillé par ses directions ; rien en dessous.

### 3.12 Mode hors ligne
- F-110 Installation PWA ; données mises en cache chiffrées (AES-GCM) sur le poste ; HTTPS obligatoire.
- F-111 Les actions saisies sans réseau sont mises en file et rejouées, avec clé d'idempotence et date de saisie.

## 4. Exigences non fonctionnelles
Voir [02-TRD](02-TRD.md) §7.

## 5. Critères de succès (propositions, à confirmer)

| Critère | Cible |
| --- | --- |
| Agents ayant un compte actif | 100 % des agents importés |
| Demandes traitées entièrement dans l'outil | > 90 % |
| Délai moyen de circuit | à fixer avec la DRH |
| Départs de l'année identifiés au 1er janvier | 100 % |

## 6. Questions ouvertes
- Verrouillage de connexion et expiration des jetons (D-02).
- Journal d'audit global (D-09, nouveau) : à décider.
- Sauvegardes (D-03).
