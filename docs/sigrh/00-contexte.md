# Contexte — SIGRH

Statut : draft
Version : 0.2
Date : 2026-12-16
Produit : SIGRH (dépôt `SIGRH-MPEEP`)

> Ce dossier de cadrage décrit le produit **tel que le code le fait aujourd'hui** (état du dépôt au 16 décembre 2026), puis fixe ce qui reste à décider. Là où le code ne tranche pas, le document le dit et renvoie à une décision ouverte.

## 1. Le ministère et le produit

SIGRH est le **Système intégré de gestion des ressources humaines** du Ministère du Portefeuille de l'État et des Entreprises Publiques (MPEEP) de Côte d'Ivoire. Il remplace les dossiers papier, les classeurs Excel et les circuits de visas oraux par un portail unique, accessible depuis un navigateur, qui tient le dossier de chaque agent et fait circuler les demandes jusqu'à la décision.

Le produit vit dans le dépôt `SIGRH-MPEEP`. Il se compose de **deux serveurs** : une API Django (`api/`, port 8101 en développement) et un front React (`client/`, port 9100). En production, un seul service Windows (`SIGRH`) sert l'API et le front compilé, derrière un tunnel qui le publie sous `/sigrh`.

L'identité du ministère (nom de la ministre, logo, délais, couleurs) n'est pas écrite dans le code : elle se règle dans *Paramètres*, et se lit dans la table `ParametresMinistere`, ligne unique.

Le même code alimente d'autres applications de ministères. Ce dossier ne décrit que SIGRH.

## 2. Le problème de départ

- le dossier de l'agent est dispersé : arrêtés papier, scans, classeurs, et personne n'a la même version ;
- les demandes de congé, d'absence et d'acte circulent sans trace : on ne sait pas qui a visé quoi, ni où le dossier est bloqué ;
- les besoins en personnel, les postes réellement tenus, la mobilité, la formation et la dotation se règlent dans des fichiers séparés, sans vue d'ensemble ;
- les départs à la retraite, les distinctions et la formation se préparent trop tard, faute de vue d'ensemble ;
- les états statistiques du personnel se refont à la main à chaque demande.

## 3. Ce que le produit rassemble

Le menu principal tient en deux cartes : **GRH** et **Mon espace**. *Paramètres* a sa carte sur l'accueil GRH (21/12/2026), grisée pour qui n'y est pas habilité ; il n'est plus dans le menu de l'utilisateur.

| Ensemble | Ce qu'il tient |
| --- | --- |
| I. Gestion des Postes, Effectifs et Compétences | **Cartographie** des postes de travail ; **Situation optimale** (écarts entre les postes prévus et les agents en place) ; **Mobilité interne** (mutations, positions administratives) ; **Formation** (élaboration du plan, mise en œuvre, bilan) ; **Recrutement** (besoins en personnel exprimés par les structures, Conférence interne, catalogue des mesures nouvelles, dotation, bilan de satisfaction) |
| II. Gestion administrative | Situation administrative, procédures disciplinaires, suivi des congés et des absences, gestion des fins de carrière (liste des départs sur 5 ans), bilan de la gestion de carrière |
| III. Gestion de l'Action Sociale | Sans contenu pour l'instant : la carte s'affiche grisée (« Bientôt disponible ») |
| IV. Gestion des politiques de motivation du personnel | Distinctions (ordre du mérite, prix d'excellence) |
| V. Gestion des documents publics et communication | Notes, circulaires, communiqués, relais dans les structures, accusés de lecture |
| VI. Gestion des projets et études RH | Projets, organes, membres, communications de projet |
| VII. Statistiques | Tableau croisé dynamique, graphiques, états composés, exports Excel |
| Mon espace | Profil agent, demandes (congé, absence, acte, mutation), dossiers en cours, tableau de bord, validations, ma team |
| Secrétariat | Impression des documents validés, signature physique, versement de l'original |
| Paramètres | Ministre, délais, couleurs, circuits de validation, habilitations, comptes, structures |

Au-delà du menu : un **mode hors ligne** (installation sur le poste, actions saisies sans réseau), le **temps réel** (notifications, messagerie), des **tickets d'assistance** (DSI) déposés depuis la page d'accueil, et un sondage de satisfaction.

## 4. Acteurs

Le produit modélise les rôles suivants (`RoleMatrice`). Chaque compte porte un rôle, une structure, un supérieur hiérarchique et, au besoin, un intérim.

| Rôle | Sens | Rôle dans le produit |
| --- | --- | --- |
| Agent | Tout agent du ministère | Consulte son dossier, dépose ses demandes, répond aux collectes |
| Secrétaire | Secrétaire d'un responsable | Enregistre le courrier, impute pour le compte de son responsable, imprime et fait signer |
| Gestionnaire RH | Point focal RH d'une structure | Exprime les besoins en agents de sa structure |
| Chef de service | Premier responsable d'un service | Vise les demandes de son équipe, encadre |
| Sous directeur | Premier responsable d'une sous-direction | Valide dans son domaine, gère les comptes de sa branche |
| Directeur | Premier responsable d'une direction centrale (dont la DRH) | Visa final, gestion des comptes, circuits |
| Directeur général | Premier responsable d'une direction générale | Validation et lecture |
| Ministre | La ministre | Lecture et validation sur tout le ministère |
| Administrateur | Compte technique | Ouvre la connexion, gère tout, jamais une personne du ministère |

La hiérarchie de rattachement suit l'organigramme : **ministère → direction générale → direction centrale → sous-direction → service**. Un compte a un supérieur, qui est le premier responsable de sa structure ; le premier responsable d'une structure a pour supérieur celui de la structure parente.

Chaque compte porte aussi un réglage **« Données du personnel »** : *sa structure uniquement* (par défaut) ou *tout le personnel*. Il détermine quels agents il peut consulter (voir [06-securite.md](06-securite.md) §4).

## 5. Les circuits métier

Trois circuits structurent le produit.

1. **Demandes de l'agent** (congé, absence, acte, mutation). L'agent dépose ; la demande part d'abord au supérieur hiérarchique (N+1) auquel il est rattaché ; elle suit ensuite le circuit de validation attribué (par défaut : visa du chef de service, puis visa du DRH). Après le dernier visa, le secrétariat imprime le document, le fait signer et verse l'original ; l'agent en est informé.
2. **GPEC et recrutement.** Cartographie des postes par structure → situation optimale (écarts avec les agents en place) → pour chaque écart, **mobilité interne** (mutation, position administrative) ou **formation** → et seulement ensuite **recrutement** : besoins en personnel exprimés par les structures (fichiers Excel chargés, sans appel ni réponse) → besoins retenus en Conférence interne → catalogue des mesures nouvelles → dotation (affectations, mises à disposition, redéploiements) → bilan de satisfaction.
3. **Dossiers en cours (le courrier).** Un courrier est enregistré, imputé à des collaborateurs ou à des services, suivi jusqu'à son traitement définitif. Une tâche suit le même chemin sans courrier. Un dossier peut être déclaré **confidentiel** ; il n'est alors visible que des personnes concernées.

## 6. Le cycle de la carrière

- **Limite d'âge.** Un agent part à la retraite le **31 décembre de l'année** où il atteint son âge limite : 60 ans pour les grades D1 à A3 (et sans grade), 65 ans à partir de A4. Un report se fait par décret présidentiel.
- **Liste des départs.** La page de fin de carrière tient la liste des départs de l'année en cours et des quatre suivantes, regroupée par année, avec l'avancement de chaque dossier (agent notifié, réception des dossiers, transmission à la Fonction publique, transmission à la CGRAE).
- **Distinctions.** L'ordre du mérite de la fonction publique (Chevalier, Officier, Commandeur) est décerné par le ministère de la Fonction publique ; le prix d'excellence est remis par la Primature.

## 7. Portée et limites

SIGRH ne tient pas la paie, ne produit pas les arrêtés signés électroniquement et ne dialogue avec aucun système de l'État (Fonction publique, CGRAE, solde). Les transmissions à la Fonction publique et à la CGRAE sont **suivies**, pas exécutées par le produit.

## 8. Le périmètre de ce dossier

Le dossier couvre l'application web, l'API, les tâches de fond et l'exploitation sur le serveur du ministère. Il ne couvre pas l'infrastructure du tunnel, la messagerie du ministère, ni le poste de l'utilisateur.

## 9. Documents sources

README du dépôt, `docs/IMPORT_PERSONNEL.md`, et les comptes rendus de séances de travail avec le responsable RH (décisions sur le recrutement et les statistiques).

## 10. Décisions

### Prises

| N° | Décision |
| --- | --- |
| D-01 | La retraite suit une règle unique, `retraite.py` : 60 ans jusqu'à A3, 65 ans à partir de A4, départ au 31 décembre. |
| D-05 | Les contractuels sont hors du recrutement programmé. La réaffectation après concours n'est pas une opération de la dotation. |
| D-07 | L'étape de la programmation s'appelle « Conférence interne » ; le droit d'accès garde le nom « Conférence de programmation ». |
| D-08 | Dans les états, les effectifs par structure se limitent aux directions générales (une ligne) et au Cabinet détaillé par ses directions. |
| D-10 | Les besoins en personnel ne passent plus par un appel : la DRH charge des fichiers Excel qui alimentent directement le système. Il n'y a plus de notion de « réponse » d'une structure. |
| D-11 | La GPEC suit un ordre fixe : cartographie, situation optimale, mobilité interne ou formation, puis recrutement. La « programmation des effectifs » s'appelle désormais **Recrutement**. |
| D-12 | Les demandes de mutation et les mises en position faites depuis la Mobilité interne sont réservées à la DRH et à l'administrateur ; un gestionnaire RH consulte. |
| D-13 | Le bilan de la formation ne porte plus de budget ni de montants. Les natures de formation remplacent les « cadres ». |
| D-14 | « Gestion des carrières » devient « Gestion administrative » et reçoit la gestion des fins de carrière ; les distinctions passent sous « Politiques de motivation du personnel » ; « Action sociale » reste une carte vide en attente de son contenu. |
| D-15 | Intitulés des domaines du menu GRH (21/12/2026) : « GPEC » est écrit en toutes lettres (*Gestion des Postes, Effectifs et Compétences*) et « Gestion » précède tous les domaines sauf Statistiques (« Gestion des politiques de motivation du personnel », « Gestion des documents publics et communication », « Gestion des projets et études RH »). Les noms des droits d'accès (module « GPEC » etc.) ne changent pas. |
| D-16 | Le domaine « Gestion des Postes, Effectifs et Compétences » a deux grandes rubriques (21/12/2026) : **Cartographie** (cartographie des postes de travail) et **Gestion des effectifs**, qui regroupe **Mobilité interne** (ex-« Mutations et positions »), **Formation** et **Recrutement**. Dans le menu latéral, Formation et Recrutement s'ouvrent dans une fenêtre au survol (au toucher : un appui ; sur petit écran : liste dépliée sous la ligne). |

### Ouvertes

| N° | Question | Où |
| --- | --- | --- |
| D-02 | Durée de vie des jetons d'API, verrouillage après échecs de connexion, limitation du débit de la connexion | [06](06-securite.md) §3 |
| D-03 | Sauvegarde de la base PostgreSQL et du dossier de fichiers : qui, où, à quelle fréquence | [10](10-sauvegarde.md) |
| D-04 | Responsable de traitement et déclaration auprès de l'autorité de protection des données | [06](06-securite.md) §9 |
| D-06 | Déploiement des migrations en production : la commande doit viser PostgreSQL (`make migrer-production`) | [13](13-installation.md) §5 |
| D-09 | Journal d'audit global (qui a consulté quoi) | [06](06-securite.md) §3 |
