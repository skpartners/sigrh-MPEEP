# Guide d'utilisation — SIGRH, module par module

Statut : draft
Version : 1.1
Date : 2026-12-16
Liés : [01-PRD.md](01-PRD.md), [03-AppFlow.md](03-AppFlow.md), [04-UI-UX.md](04-UI-UX.md), [11-statistiques.md](11-statistiques.md), [12-cas-d-usage.md](12-cas-d-usage.md)

> Ce guide décrit **chaque module et chaque sous-module** de SIGRH : à quoi il sert, qui y accède, ce qu'on voit à l'écran, comment on s'en sert pas à pas, ce que la plateforme refuse. Les captures d'écran ont été prises sur la **version de démonstration** : toutes les personnes, structures et dossiers qu'elles montrent sont **fictifs**.
>
> Les libellés de boutons et de messages sont ceux de l'écran. Ce qui n'a pas été vu à l'écran est marqué « à confirmer ».
>
> **Mise à jour du 16 décembre 2026.** Le menu GRH a été réorganisé (I. Gestion des Postes, Effectifs et Compétences, II. Gestion administrative, III. Gestion de l'Action Sociale, IV. Gestion des politiques de motivation du personnel…) et les rubriques de formation et de recrutement ont changé de nom. Les **textes sont à jour ; les captures n'ont pas toutes été refaites** : celles qui montrent l'ancien menu, les anciens titres ou les écrans d'appel aux besoins sont à remplacer. Les trois rubriques GPEC nouvelles (Cartographie, Situation optimale, Mobilité interne) n'ont pas encore de capture.

---

## Sommaire

0. Lire ce guide
1. Module 1 — Accès et espace commun (connexion, menu, notifications, messagerie, aide, sondage, tickets DSI)
2. Module 2 — Mon espace (profil agent, dossiers en cours, validations, Ma team, tableau de bord)
3. Module 3 — Gestion administrative (situation, absences, congés, discipline, bilan) et dossier de l'agent
4. Module 4 — Fins de carrière et politiques de motivation (fins de carrière, distinctions)
5 bis. Module 5 bis — GPEC : cartographie, situation optimale, mobilité interne
5. Module 5 — Formation continue (plan, mise en œuvre, bilan)
6. Module 6 — Recrutement (besoins en personnel, Conférence interne, Catalogue, dotation, satisfaction)
7. Module 7 — Documents publics et communication
8. Module 8 — Projets et études RH
9. Module 9 — Statistiques et tableau de bord GRH
10. Module 10 — Secrétariat
11. Module 11 — Administration (utilisateurs, habilitations, circuits, structures, paramètres, tickets DSI)
12. Les règles qui valent partout
13. Messages de refus fréquents
14. Ce que la plateforme ne fait pas (encore)
15. Glossaire

---

## 0. Lire ce guide

### 0.1 À qui il s'adresse

| Lecteur | Modules qui le concernent |
| --- | --- |
| Agent | 1, 2 (profil agent), 5 (candidatures), 7 (lecture) |
| Chef de service, sous-directeur, directeur | 1, 2 (validations, dossiers, Ma team, tableau de bord), 6 (besoins) |
| Secrétaire | 1, 2, 10 |
| Gestionnaire RH (point focal) | 1, 2, 6 (expression des besoins), 3 et 4 selon habilitation |
| DRH et sous-directions de la DRH | tous les modules métier (3 à 9), 10 en lecture, 11 en partie |
| Ministre, directeur général | 1, 2, 9 |
| Administrateur | 11 |

### 0.2 Le cas qui fait le fil

Pour illustrer, le guide suit des personnages inventés, toujours les mêmes :

| Personne | Rôle | Matricule de démonstration |
| --- | --- | --- |
| Amadou Bakary KONÉ | Agent, administrateur civil | 318490K |
| Yao Christian KOFFI | Chef de service (premier supérieur de Koné) | 349812K |
| Karidja SORO | Sous-directrice | 476112P |
| Kouamé N'DRI | Directeur des ressources humaines (DRH) | DRH-2018-044 |
| Awa TRA | Secrétaire du DRH | SEC-2020-007 |
| Lucas ZOH | Gestionnaire RH (point focal) | GRH-2021-012 |

Koné dépose une permission, une attestation de travail et un congé ; son chef les vise, la DRH les vise à son tour, puis la secrétaire imprime, fait signer et verse l'original. Le DRH impute un courrier urgent au service de Koffi. Ces enchaînements sont repris dans les modules concernés.

### 0.3 Comment lire une fiche d'écran

Chaque sous-module suit le même plan : **À quoi ça sert**, **Qui y accède**, **Où le trouver**, **Ce que l'écran montre**, **Comment faire**, **Refus et cas particuliers**.

### 0.4 Ce que voit chaque compte

Les écrans proposés dépendent du **rôle** et des **habilitations** (voir module 11). Un écran absent du menu n'est pas en panne : il n'est pas à la portée du compte. Un lien direct vers un écran interdit affiche « Cette action est hors de votre habilitation. »

Chaque compte porte aussi un réglage **Données du personnel** : *Sa structure uniquement* (par défaut) ou *Tout le personnel du ministère*. Il règle les agents que le compte peut consulter, donc les chiffres, les listes et les dossiers qu'il voit.

---

## Module 1 — Accès et espace commun

### 1.1 Connexion

**À quoi ça sert.** Ouvrir une session avec son matricule.

**Qui y accède.** Tout le monde.

**Où.** Page de connexion.

![Figure 1 — La page de connexion : matricule, mot de passe, session maintenue sur ce poste, liens légaux.](captures/01-connexion.jpg)

**Ce que l'écran montre.** Les armoiries, le nom du ministère, le formulaire (« Votre matricule », « Mot de passe », bouton œil pour afficher ou masquer), la case **Se souvenir de moi pendant 3 jours**, le bouton **Accéder à mon espace SIGRH**, le lien « Mot de passe oublié » et les liens vers les conditions générales, la confidentialité et la protection des données.

**Comment faire.**
1. Saisir le matricule et le mot de passe.
2. Valider avec le bouton ou la touche Entrée.
3. Messages d'attente : « Vérification des habilitations… » puis « Connexion sécurisée au SIGRH en cours. »

**Refus et cas particuliers.**
- « Connexion impossible. » : le matricule ou le mot de passe est faux (le message ne dit pas lequel).
- Après un import du personnel, le premier mot de passe est construit sur le matricule : **le changer sans attendre**.
- « Mot de passe oublié » : la réinitialisation en ligne n'est pas disponible ; le message invite à contacter l'administrateur.
- Il n'y a pas de blocage après des essais ratés (décision D-02).
- Une session inactive se ferme après le délai réglé dans Paramètres (15 minutes par défaut).

### 1.2 Première connexion : lire et accepter les trois documents

**À quoi ça sert.** Recueillir l'accord de chaque utilisateur sur les conditions d'usage.

**Qui y accède.** Tout compte, la première fois, puis chaque fois qu'un document change.

![Figure 2 — Première connexion : trois documents, chacun à lire jusqu'à la fin.](captures/02-premiere-connexion.jpg)

**Ce que l'écran montre.** Trois étapes : **Conditions générales d'utilisation**, **Politique de confidentialité**, **Protection des données personnelles**. Chaque document a son sommaire.

**Comment faire.**
1. Faire défiler le document **jusqu'à la fin** : tant que ce n'est pas fait, le message « Faites défiler le document jusqu'à la fin pour pouvoir l'accepter. » reste affiché et la case est grisée.
2. Cocher « J'ai lu et j'accepte : … ».
3. Cliquer **Accepter et continuer** ; recommencer pour les deux autres ; le dernier bouton est **Accepter et accéder à mon espace**.

**Refus et cas particuliers.**
- **Refuser et me déconnecter** ferme la session : sans accord, pas d'accès.
- L'accord est enregistré avec sa date ; il est redemandé si un document change.

### 1.3 Menu principal

**À quoi ça sert.** Point d'entrée vers tous les modules.

**Où.** `Accueil`, juste après la connexion.

![Figure 3 — Le menu principal : deux grandes entrées, GRH et Mon espace.](captures/03-menu-principal.jpg)

**Ce que l'écran montre.**
- Deux cartes : **GRH** (20 sous-menus) et **Mon espace** (6 sous-menus). Chaque carte affiche les premiers raccourcis et un « +n » pour les autres ; **Ouvrir** entre dans la carte.
- Un champ **Rechercher un module…** (raccourci **Ctrl+K**) pour aller directement à un écran.
- Un agent simple ne voit que Mon espace.

**Comment faire.** Ouvrir une carte, ou taper quelques lettres dans la recherche puis choisir l'écran.

### 1.4 Les pages GRH et Mon espace

![Figure 4 — La page GRH : huit rubriques.](captures/04-menu-grh.jpg)

La page **GRH** regroupe :

| Rubrique | Ce qu'elle ouvre |
| --- | --- |
| Tableau de bord | Effectifs, absences, formation, visas en attente et états de tout le personnel |
| I. Gestion des Postes, Effectifs et Compétences | Cartographie des postes de travail, situation optimale, mobilité interne, formation (élaboration du plan, mise en œuvre, bilan) et recrutement (besoins en personnel exprimés par les structures, Conférence interne, Catalogue des mesures nouvelles, dotation, bilan de satisfaction) |
| II. Gestion administrative | Situation administrative, procédures disciplinaires, suivi des congés, suivi des absences, gestion des fins de carrière, bilan de la gestion de carrière |
| III. Gestion de l'Action Sociale | Pas encore de contenu : carte grisée, « Bientôt disponible » |
| IV. Gestion des politiques de motivation du personnel | Distinctions |
| V. Gestion des documents publics et communication | Notes, circulaires, annonces |
| VI. Gestion des projets et études RH | Projets et études menés en ressources humaines |
| VII. Statistiques | Tableaux croisés dynamiques, graphiques, classeurs Excel |

Le **tableau de bord du personnel** n'a plus de carte sur cette page : il reste dans la barre latérale du menu GRH. Dans la barre latérale, la carte **GPEC** range ses entrées sous des titres dépliables : Cartographie, Situation optimale, Mobilité interne, Formation, Recrutement ; la rubrique de la page ouverte est dépliée, les autres repliées.

![Figure 5 — La page Mon espace : profil, dossiers en cours, équipe.](captures/05-menu-mon-espace.jpg)

La page **Mon espace** regroupe : **Profil agent**, **Dossiers en cours** (avec un résumé, par exemple « 1 dossier en cours, dont 0 à traiter par vous ») et **Mon équipe** (Tableau de bord, Demandes en attente de validation, Ma team).

### 1.5 La barre du haut : réseau, messagerie, notifications, profil

La barre du haut reste affichée sur tous les écrans :
- l'indicateur **En ligne** / hors ligne ;
- l'icône de **messagerie** avec la pastille des messages non lus ;
- la **cloche** des notifications ;
- l'icône **i** (aide) ;
- le menu du **compte** (nom, fonction), pour atteindre Secrétariat, Paramètres et se déconnecter.

#### 1.5.1 Notifications

![Figure 6 — Le panneau des notifications.](captures/06-notifications.jpg)

La cloche ouvre le panneau : filtres **Toutes** et **Non lues**, bouton **Tout marquer comme lu**. Une notification annonce par exemple une demande à viser, un complément requis, une nomination signée ou l'ouverture d'une campagne. Cliquer une notification mène au dossier concerné. Les notifications arrivent en temps réel.

#### 1.5.2 Messagerie

![Figure 7 — La messagerie : conversations, recherche et nouveau message.](captures/07-messagerie.jpg)

L'icône de messagerie ouvre un panneau latéral : liste des conversations (individuelles ou de groupe), champ **Filtrer les conversations…**, bouton **Nouveau**, **Fermer la messagerie**. On y envoie du texte et des médias ; les médias sont conservés **48 heures**. Un bouton rond flottant, en bas à droite, ouvre aussi la messagerie.

### 1.6 Aide et documentation

![Figure 8 — L'écran d'aide.](captures/08-aide.jpg)

**Où.** Icône **i**, ou lien **Aide** en bas de page.

L'écran « Aide & documentation » répond à « Comment utiliser le SIGRH » : règles communes, périmètre du compte, habilitations, signature et PDF, rôle de la barre du haut, des notifications et de la messagerie, du profil et du tableau de bord, avec pour chaque écran la rubrique « Fait quoi ? ».

### 1.7 Sondage de satisfaction

![Figure 9 — Le sondage.](captures/09-sondage.jpg)

**Où.** `/app/sondage` (proposé aux agents concernés).

Le sondage évalue les sessions de formation continue et la digitalisation des demandes de congés. Répondre aux questions puis valider. Les résultats se lisent dans Communication (module 7, « Sondage »).

### 1.8 Tickets DSI : signaler un problème

![Figure 10 — Les tickets DSI.](captures/10-tickets-dsi.jpg)

**À quoi ça sert.** Faire remonter une panne ou une question à la direction des systèmes d'information.

**Où.** Depuis la page de connexion (sans compte, avec limitation par adresse et par heure) ou depuis l'application (**Tickets DSI**).

**Comment faire.** Décrire le problème, joindre une capture si besoin, valider. La DSI suit le ticket dans le même écran. Le numéro d'astreinte DSI, s'il est configuré, s'affiche sur la page de connexion.

---

## Module 2 — Mon espace

Mon espace est le poste de travail quotidien : son propre dossier, les demandes, le courrier à traiter, l'équipe.

### 2.1 Profil agent

**À quoi ça sert.** Consulter et tenir à jour son dossier, déposer ses demandes (congé, permission, acte, mutation), suivre sa formation, lire ses événements.

**Qui y accède.** Tout agent, pour son propre dossier. Un responsable ou la DRH consulte le dossier d'un agent par l'écran « Dossier de l'agent » (module 3, §3.6).

**Où.** `Mon espace` → `Profil agent`.

L'écran comporte un bandeau (photo, nom, matricule, emploi, fonction, position) et **huit onglets**. Le chiffre rouge sur un onglet compte les éléments à lire ou à compléter.

#### 2.1.1 Onglet « Mon profil »

![Figure 11 — Mon profil : état civil, pièce d'identité, coordonnées, personne à prévenir.](captures/11-profil-identite.jpg)

**Ce que l'écran montre.** Les rubriques **État civil** (identification, naissance), **Situation matrimoniale**, **Pièce d'identité**, **Coordonnées**, **Personne à contacter en cas d'urgence**, puis la **Situation administrative** (identification administrative, affectation, emploi, fonction et grade, prises de service). Les champs obligatoires portent une étoile ; ceux qui ne sont pas renseignés s'affichent « Non renseigné » en rouge.

**Comment faire.**
1. **Imprimer l'état (PDF)** produit l'état de l'agent.
2. **Mettre à jour mes informations** ouvre la modification.

![Figure 12 — La mise à jour : champs modifiables, pièces et ajout d'enfants ou de diplômes.](captures/12-profil-mise-a-jour.jpg)

3. Corriger les champs : nom, prénoms, sexe, date et lieu de naissance, statut matrimonial (non renseigné, célibataire, marié(e), veuf/veuve, divorcé(e)) et date du mariage, type et numéro de la pièce d'identité (CNI, passeport, attestation d'identité, permis de conduire, carte consulaire), adresse de résidence, ville ou commune, téléphones, adresse e-mail, personne à prévenir.
4. Joindre les pièces : **Enregistrer la pièce** (document PDF, PNG, JPG ou WEBP, **5 Mo maximum**) ; **Verser l'acte de mariage** ; **Ajouter l'enfant** (garçon ou fille) ; **Ajouter le diplôme** (CEPE, BEPC, BAC, Licence, Master…).
5. **Soumettre à validation** : la mise à jour est examinée par la DRH avant d'entrer au dossier. **Annuler** abandonne.

**Refus et cas particuliers.**
- Une pièce obligatoire manquante est signalée en rouge (par exemple « Pièce d'identité obligatoire : non versée. »).
- Le fichier est analysé par l'antivirus ; une menace est refusée.

#### 2.1.2 Onglet « Mes documents »

![Figure 13 — Dossier personnel numérique.](captures/13-profil-documents.jpg)

Le **dossier personnel numérique** classe les pièces en trois familles : **Actes d'état civil**, **Diplômes & Certifications**, **Actes administratifs**. L'agent y retrouve les actes qui lui ont été délivrés (par exemple une attestation signée) et peut les télécharger.

#### 2.1.3 Onglet « Demande de congé »

![Figure 14 — Le formulaire de demande de congé.](captures/14-conge-formulaire.jpg)

**Ce que l'écran montre.** En tête, les droits de l'exercice (**Droits annuels acquis**, **Jours consommés**, **Reliquat** des exercices antérieurs) ; puis **Demandes en cours** et **Demandes traitées**. Le bouton **Nouvelle demande** ouvre le formulaire.

**Comment faire.**
1. **Nature de la demande** : taper pour filtrer (Congé annuel, maternité, paternité, parental, maladie courte ou longue durée, autorisations d'absence pour événement familial ou convenance personnelle, absence pour mission, pour formation…).
2. **Date de début (incluse)** et **Date de reprise effective**.
3. **Observations ou adresse de séjour** durant le congé.
4. Choisir un **remplaçant** (facultatif).
5. **Enregistrer en brouillon** (reprise possible) ou **Transmettre pour visa**.

![Figure 15 — Une demande de congé transmise et son circuit.](captures/15-conge-suivi.jpg)

**Ce qui se passe.** La demande suit le circuit du congé : supérieur hiérarchique, visa de la sous-direction, visa DRH ; puis le secrétariat édite le **certificat de cessation de service** (module 10).

**Refus et cas particuliers.**
- Pendant une campagne de planification, les dates se déposent au titre de la campagne (« Campagne de congés en cours : dates à déposer ») : voir §3.3.
- Un nombre de jours supérieur au solde est refusé.

#### 2.1.4 Onglet « Demande de permission »

![Figure 16 — La demande de permission : le type, les dates, le motif.](captures/16-permission-formulaire.jpg)

**Comment faire.**
1. **Nouvelle demande**.
2. **Permission demandée** : Autorisation spéciale d'absence, Permission spéciale d'absence, Permission (général), Autorisation d'horaire pour allaitement…
3. **Date de début** et **Date de fin**.
4. **Motif / précisions**. **Justificatif** (facultatif ou obligatoire selon la permission ; 5 Mo maximum).
5. Relire le document qui s'affiche en dessous, puis **Transmettre la demande**.

**Refus et cas particuliers.**
- Si le modèle de document de l'acte n'existe pas encore, un message rouge l'indique : « Le modèle de document de cet acte n'est pas encore disponible… » ; la demande suit tout de même son circuit.
- « Aucun supérieur hiérarchique (N+1) n'est rattaché… » : le compte n'a pas de supérieur ; l'administrateur doit le renseigner (module 11).

![Figure 17 — La permission transmise : les quatre étapes (Requête déposée, Supérieur hiérarchique, Visa DRH, Acte délivré).](captures/17-permission-suivi.jpg)

**Le suivi.** Chaque demande affiche une barre d'avancement et ses étapes : **Requête déposée**, **Supérieur hiérarchique** (« À valider »), **Visa DRH**, **Acte délivré**. Une notification confirme la transmission. À la fin, l'étape devient « En cours de signature », puis « Clôturée : acte délivré ».

#### 2.1.5 Onglet « Demande d'actes »

![Figure 18 — La demande d'acte : l'aperçu du document s'affiche avant l'envoi.](captures/18-acte-formulaire.jpg)

**Comment faire.**
1. **Nouvelle demande**, puis **Acte demandé** : Attestation de travail, Attestation de présence au poste, Autre (à préciser).
2. **Motif / précisions** : obligatoire (« Précisez le motif de votre demande. » tant qu'il est vide, le bouton reste grisé).
3. Joindre le justificatif si l'acte l'exige.
4. L'**aperçu** du document (en-tête du ministère, numéro, date) s'affiche ; relire, puis **Transmettre la demande**.

![Figure 19 — La demande d'acte suivie jusqu'à la signature.](captures/19-acte-suivi.jpg)

**Le suivi.** « DM-2026-0916 · déposée le … », barre d'avancement, étapes ; **En cours de signature** quand tous les visas sont obtenus. Le document signé, versé par le secrétariat, se télécharge depuis la demande.

#### 2.1.6 Onglet « Formation »

![Figure 20 — La formation de l'agent : candidatures, modules ouverts, parcours.](captures/20-profil-formation.jpg)

**Ce que l'écran montre.** **Mes candidatures** (avec leur circuit de validation), **Modules ouverts aux inscriptions**, **Parcours de formation** (modules suivis).

**Comment faire.** **S'inscrire à un module** ou **Postuler** ouvre le « Dépôt de candidature à un module agréé » : **Agent bénéficiaire**, **Module** (liste des cycles de préparation aux concours professionnels, cycles de perfectionnement…). **Transmettre ma candidature**. Le suivi est repris dans le module 5.

#### 2.1.7 Onglet « Demande de mutation »

![Figure 21 — La demande de mutation.](captures/21-profil-mutation.jpg)

**Comment faire.** **Demander ma mutation** : **Structure demandée** (obligatoire), **Date souhaitée**, **Motif** (obligatoire, par exemple « rapprochement familial, besoin du service, adéquation du poste avec mon profil »). **Enregistrer**. La demande remonte la hiérarchie ; elle apparaît chez le responsable dans « Mutations à viser ».

#### 2.1.8 Onglet « Événements »

![Figure 22 — Événements, communiqués et notifications.](captures/22-profil-evenements.jpg)

Trois sous-rubriques : **Événements**, **Communiqués** (les publications officielles du module 7 qui concernent l'agent) et **Notifications**. Les accusés de lecture se donnent ici.

---

### 2.2 Dossiers en cours (le courrier et les tâches)

**À quoi ça sert.** Enregistrer un courrier, l'imputer (le confier) à des collaborateurs ou à des services, suivre son traitement jusqu'au bout. Une **tâche** suit le même chemin sans courrier.

**Qui y accède.** Tout responsable et toute secrétaire. Un agent y voit ce qui lui est confié.

**Où.** `Mon espace` → `Dossiers en cours`.

![Figure 23 — Dossiers en cours : cinq compteurs et la liste.](captures/23-dossiers-liste.jpg)

**Ce que l'écran montre.**
- Dans l'en-tête de page : les boutons **Imputer un courrier** et **Confier une tâche**.
- Cinq compteurs cliquables : **À traiter par vous**, **En retard**, **À relancer**, **Suivis**, **Traités**.
- Une zone de recherche (**Rechercher un dossier** : objet, référence, agent) et un tableau : **Référence**, **Objet**, **Imputé à**, **Statut**, **Délai**, **Ouvert depuis**, bouton **Ouvrir**.
- Les badges **Urgent** (rouge) et **Confidentiel** (rouge avec coche).
- Un tri automatique : **d'abord l'urgence signalée, puis les dossiers en cours, puis le délai le plus proche.**

#### 2.2.1 Imputer un courrier

**Comment faire.**

![Figure 24 — Le bordereau d'imputation : case Confidentiel, expéditeur, références et dates.](captures/24-bordereau-haut.jpg)

1. Cliquer **Imputer un courrier**. Le **bordereau d'imputation du courrier** (en-tête de la DRH) s'ouvre : « la fiche, comme sur le papier ».
2. **Confidentiel** : cocher la case rouge si le dossier ne doit être vu que des personnes concernées.
3. **Expéditeur** (qui a adressé le courrier), **Référence : N°** (modèle « 2026/0456/DGBF »), **Date d'arrivée** (par défaut aujourd'hui), **Date du courrier**, **Objet**, **Délai de traitement** ; le numéro d'**enregistrement** est « attribué à l'enregistrement » (DOS-2026-0001, etc.).
4. **Imputation décidée par** (facultatif) : par défaut la personne qui saisit ; la secrétaire peut désigner le responsable **au nom duquel** elle impute.

![Figure 25 — Imputation : services et collaborateurs, puis les instructions à cocher.](captures/25-bordereau-imputation.jpg)

5. **I. Imputation du courrier / DRH** : cocher les **services** (sous-directions, services : « Reçu par … ») et les **collaborateurs**. Un champ **Chercher un collaborateur** aide. **La liste ne propose que les personnes et les services placés sous votre supervision, jamais votre hiérarchie.** Elle montre le nom et le matricule, sans la fonction.
6. **II. Instructions** : cocher **Urgence signalée**, puis les instructions : Attribution, Classement, Information, Étude, Examen et projet de réponse, Vérification, Nécessaire à faire, Réponse, M'en parler / Me voir, Affichage, Suivi ; compléter **Observations**.

![Figure 26 — Suivi du dossier : traitement à faire, relance, responsables, pièce jointe, clôture automatique.](captures/26-bordereau-suivi.jpg)

7. **Suivi du dossier** (ces réglages ne figurent pas sur le bordereau : ils servent au rappel automatique, à la clôture et au suivi) : **Traitement à faire**, **Prochaine relance** (facultatif), **Responsable du suivi** et **Responsable de l'exécution** (par défaut, la même personne ; « Sans imputation sur le bordereau, il reçoit le dossier »), **Pièce jointe** (le courrier numérisé), **Clôture automatique** (« le dossier est traité définitivement dès que chacun a rendu sa part »).
8. **Enregistrer**. Le message « Dossier imputé » confirme.

**Refus et cas particuliers.**
- « Cochez au moins un collaborateur ou un service. »
- « Aucun collaborateur ni service à qui imputer… » : personne n'est sous votre supervision.
- « Ce champ est obligatoire. »
- Qui voit le dossier : un dossier ordinaire est vu de l'imputeur, des personnes imputées, et **des agents de la DRH et de la sous-direction du personnel de la DAAF** (suivi général). Un dossier **confidentiel** n'est vu **que des personnes concernées** ; la fiche PDF porte l'encadré **CONFIDENTIEL**.

#### 2.2.2 Confier une tâche

**Comment faire.** **Confier une tâche** ouvre la fiche « I. Tâche confiée à » : **Décrivez la tâche attendue**, **Confiée à** (au moins un collaborateur ou un service : « Choisissez à qui confier la tâche : cochez au moins un collaborateur ou un service. »), **Demandé par** (facultatif), délai, urgence, confidentiel, relance. **Confier la tâche** enregistre.

#### 2.2.3 Traiter un dossier

![Figure 27 — Un dossier imputé : parcours Enregistré, Imputé, En cours, Traité.](captures/27-dossier-detail.jpg)

**Ce que l'écran montre.** Le parcours à quatre jalons (**Enregistré → Imputé → En cours → Traité**), les badges (Courrier, Urgent, statut, jours restants), le traitement à faire, la provenance, les dates, les responsables, la clôture automatique.

![Figure 28 — Les actions du destinataire, les imputations et l'historique.](captures/28-dossier-actions.jpg)

**Comment faire.**
1. **Prendre en charge** : le dossier passe « En cours de traitement » ; l'historique le note.
2. **Imputer** : confier à son tour le dossier à ses propres collaborateurs.
3. **Noter l'avancement** (« Où en est le dossier ? ») : texte libre pour tous ceux qui suivent.

![Figure 29 — Noter l'avancement.](captures/29-dossier-avancement.jpg)

4. **J'ai terminé ma part** : chaque destinataire clôt sa part ; avec la clôture automatique, le dossier est **traité** quand tous ont terminé.
5. **Traité, suite attendue** : clôt sans attendre les autres (« Sans effet s'il est traité, suite attendue »). **Clore le dossier** clôt le dossier avec une conclusion (facultative).
6. **Ouvrir le PDF** du bordereau.
7. La colonne **Historique** garde chaque geste : enregistrement, imputation (avec les cases cochées), prise en charge, avancement, clôture.

![Figure 30 — Après « J'ai terminé ma part ».](captures/30-dossier-part-terminee.jpg)

**Refus et cas particuliers.**
- « Action impossible » : vous n'êtes pas concerné par le dossier ou il est déjà clos.
- Les relances automatiques et les dossiers en retard se retrouvent dans les compteurs **À relancer** et **En retard**.

---

### 2.3 Demandes en attente de validation

**À quoi ça sert.** Viser ou refuser les demandes des agents de son équipe arrivées à son niveau.

**Qui y accède.** Tout responsable (chef de service, sous-directeur, directeur…).

**Où.** `Mon espace` → `Mon équipe` → `Demandes en attente de validation`.

![Figure 31 — Les demandes à viser : permissions, actes, congés, mutations.](captures/31-validations.jpg)

**Ce que l'écran montre.** Un compteur et des listes par nature : **Permissions à viser**, **Actes à viser**, **Congés à viser**, **Mutations à viser**. Chaque ligne donne l'agent, la référence (DM-2026-0915), l'**étape** du circuit (« Étape 2 : Supérieur hiérarchique ») et le motif.

**Comment faire.**
- **Viser** : la demande passe au niveau suivant du circuit ; le visa est horodaté.
- **Refuser** : saisir le **motif du refus** (obligatoire) puis **Refuser la demande** ; « L'agent en est informé avec ce motif. »

**Refus et cas particuliers.**
- « La décision n'a pas pu être enregistrée. » : réessayer.
- Un refus sans motif est impossible.
- Un responsable ne voit que les demandes qui l'attendent : la liste se vide à mesure qu'il vise.

---

### 2.4 Ma team

**À quoi ça sert.** Voir et composer son équipe, régler le taux de présence de sa structure, demander la mutation d'un agent.

**Qui y accède.** Les responsables.

**Où.** `Mon espace` → `Mon équipe` → `Ma team`.

![Figure 32 — Ma team : composition, taux de présence, liste des collaborateurs.](captures/32-ma-team.jpg)

**Ce que l'écran montre.**
- **Composition de l'équipe** : « Vous pouvez ajouter un collaborateur à votre équipe ; l'ajout prend effet quand votre supérieur l'a confirmé. »
- **Configuration du taux de présence de votre structure** : la part minimale d'agents présents pour assurer la continuité du service ; « sans taux défini, la structure reprend celui de la structure qui la contient, puis celui du ministère (65 %) ». Le taux s'affiche « hérité » tant qu'on ne l'a pas fixé.
- **Ma team** : la liste des collaborateurs, filtrable **Tous**, **Rattaché à vous**, **Même service**, avec recherche (nom, matricule, fonction).
- **Mutations de mon équipe**.

**Comment faire.**

![Figure 33 — Ajouter un collaborateur.](captures/33-ma-team-ajout.jpg)

1. **Ajouter un collaborateur** : chercher l'agent (nom, prénoms ou matricule), **Ajouter**. L'ajout est confirmé par le supérieur.
2. **Taux de présence** : saisir le pourcentage, **Enregistrer**. Un congé qui ferait passer la présence sous ce taux est signalé à la planification (§3.3).

![Figure 34 — Demander la mutation d'un agent de son équipe.](captures/34-ma-team-mutation.jpg)

3. **Demander la mutation d'un agent** : choisir l'**agent**, la **structure demandée** (obligatoire), la **date souhaitée**, le **motif** (obligatoire).

---

### 2.5 Tableau de bord de l'équipe

**À quoi ça sert.** Piloter son équipe au quotidien.

**Où.** `Mon espace` → `Mon équipe` → `Tableau de bord`.

![Figure 35 — Le tableau de bord d'un chef de service.](captures/35-tableau-de-bord-chef.jpg)

**Ce que l'écran montre.** Un message d'accueil, puis quatre ensembles :
- **I. L'équipe au quotidien** : « Qui est là aujourd'hui » (agents absents, retour prévu, nature), bouton **Absents (n)** / **Toute l'équipe**, congés et permissions des 30 prochains jours.
- **II. Congés** : soldes de congés (jours restants, dont reliquats, par exercice), plan de congés.
- **III. Carrière** : échéances de position des 90 prochains jours ; **départs à la retraite dans les 3 ans** (limite d'âge, date de départ, dossier de retraite).
- **IV. Formation** : suivi de la formation de l'équipe.

Le tableau de bord ne montre que les agents du périmètre du compte.

![Figure 36 — Le même tableau de bord vu par le DRH : toute la direction.](captures/36-tableau-de-bord-drh.jpg)

---

## Module 3 — Gestion administrative

Ce module (carte **II. Gestion administrative**) regroupe, sous la sous-direction de la gestion des carrières, six écrans : situation administrative, procédures disciplinaires, suivi des congés, suivi des absences, gestion des fins de carrière (§4.1), bilan de la gestion de carrière. S'y ajoute le **dossier de l'agent** (vue des responsables).

**Qui y accède.** La DRH et les gestionnaires RH habilités, avec leur périmètre (« Données du personnel »).

### 3.1 Situation administrative

**À quoi ça sert.** Tenir le registre des positions des agents (activité, détachement, disponibilité…) et leur parcours dans la fonction publique.

**Où.** `GRH` → `II. Gestion administrative` → `Situation administrative`.

![Figure 40 — Le registre des positions.](captures/40-situation.jpg)

**Ce que l'écran montre.**
- Trois compteurs : **Effectif du personnel**, **En activité**, **En détachement**, **En disponibilité**, chacun avec sa part du registre et les échéances proches.
- Le **registre des positions** : une ligne par agent (Agent, Position, Actions), recherche (**Rechercher un agent**), pagination, bouton **Exporter (Excel)**.

**Comment faire.** Sur une ligne : **Positions administratives de …** (historique des positions), **Parcours fonction publique de …**, **Modifier la situation de …** (nouvelle position, dates, référence de l'acte).

### 3.2 Suivi des absences

**À quoi ça sert.** Suivre les permissions et les absences que les agents demandent depuis leur profil.

**Où.** `GRH` → `II. Gestion administrative` → `Suivi des absences`.

![Figure 41 — Suivi des absences : indicateurs et demandes de permission.](captures/41-absences.jpg)

**Ce que l'écran montre.** Quatre indicateurs (**Demandes accordées** : actes délivrés ; **Demandes en traitement** : dans le circuit ; **Demandes validées** : en signature ; **Taux de présence** avec le quorum minimal), le bouton **Rapport d'assiduité mensuel (PDF)**, puis la liste « Demandes de permission » avec l'avancement de chaque circuit, les filtres (agent, structure, type de permission, état : En traitement, Validée, Accordée, Refusée) et la pagination.

**Comment faire.** **Détail** ouvre le circuit d'une demande ; **Valider** ou **Invalider** enregistre la décision quand c'est à la DRH de la rendre.

### 3.3 Suivi des congés et planification annuelle

**À quoi ça sert.** Planifier les congés de l'année pour tout le ministère en respectant la continuité du service, et suivre les demandes.

**Où.** `GRH` → `II. Gestion administrative` → `Suivi des congés`.

![Figure 42 — Supervision et planification des congés annuels.](captures/42-conges.jpg)

**Ce que l'écran montre.** Le titre « Supervision & planification des congés annuels » (exercice actif), puis :
- **Exporter l'état des congés** ;
- **Campagnes de planification des congés** : **Ouvrir une campagne** ;
- le bandeau de la campagne (« Aucune campagne de planification ouverte ») et le **quorum global** ;
- quatre indicateurs : volume global acquis, jours consommés, **reliquats N-1 à apurer**, taux de présence de service ;
- **Quorum mensuel de présence** (présence minimale en %) ;
- **Radar annuel des congés et périodes critiques** ;
- le **registre des demandes de congé**, avec recherche et filtres **Nature du dépôt** (Demandes de congé, Dates de la campagne, Arbitrages RH) et **Avancement** (En cours, Accordés, Refusés).

**Comment faire : ouvrir la campagne.**

![Figure 43 — Ouvrir une campagne de planification.](captures/43-campagne.jpg)

1. **Ouvrir une campagne**. Renseigner : **Exercice**, **Choix des agents jusqu'au**, **Responsables jusqu'au**, **Équipe RH jusqu'au**, **DRH jusqu'au**, **Délai de la campagne**, et le **Communiqué aux agents**. Chaque champ a une icône « Explication ».
2. **Ouvrir la campagne** : le communiqué est publié, les agents voient « Campagne de congés en cours : dates à déposer ».

**Le déroulé de la planification** (le N+1 valide seul : agent → N+1 → calendrier validé) :
1. **Les agents choisissent leurs dates** depuis leur profil (premier jour puis dernier jour ; deux temps possibles), puis **Valider mes congés** : « Dates transmises à votre supérieur ».
2. **Le N+1** voit les calendriers de son équipe et leurs chevauchements, **fixe** les dates qui manquent (« Agents sans dates », **Fixer ces congés**), modifie avec un motif, puis **valide** : le calendrier est **validé** et l'agent est notifié (« Calendrier validé »).
3. **L'équipe RH** ne valide que les calendriers des agents qui n'ont pas de N+1. **Le DRH** n'a aucun visa à donner : il voit la **situation centralisée** des congés.
4. **Demander une modification** après validation : le N+1 accepte ou refuse seul ; l'équipe RH la voit.
5. **La demande de congé annuel exige un calendrier validé** : l'agent choisit l'une de ses périodes. En cas de force majeure, il coche **Hors planification**, indique ses dates et un motif ; son N+1 juge la demande et l'équipe RH la voit.

Le mot « arrêté » ne désigne plus que l'acte de congé signé.
**Refus et cas particuliers.**
- « Connexion impossible. » : le matricule ou le mot de passe est faux (le message ne dit pas lequel).
- Après un import du personnel, le premier mot de passe est construit sur le matricule : **le changer sans attendre**.
- « Mot de passe oublié » : la réinitialisation en ligne n'est pas disponible ; le message invite à contacter l'administrateur.
- Il n'y a pas de blocage après des essais ratés (décision D-02).
- Une session inactive se ferme après le délai réglé dans Paramètres (15 minutes par défaut).

### 1.2 Première connexion : lire et accepter les trois documents

**À quoi ça sert.** Recueillir l'accord de chaque utilisateur sur les conditions d'usage.

**Qui y accède.** Tout compte, la première fois, puis chaque fois qu'un document change.

![Figure 2 — Première connexion : trois documents, chacun à lire jusqu'à la fin.](captures/02-premiere-connexion.jpg)

**Ce que l'écran montre.** Trois étapes : **Conditions générales d'utilisation**, **Politique de confidentialité**, **Protection des données personnelles**. Chaque document a son sommaire.

**Comment faire.**
1. Faire défiler le document **jusqu'à la fin** : tant que ce n'est pas fait, le message « Faites défiler le document jusqu'à la fin pour pouvoir l'accepter. » reste affiché et la case est grisée.
2. Cocher « J'ai lu et j'accepte : … ».
3. Cliquer **Accepter et continuer** ; recommencer pour les deux autres ; le dernier bouton est **Accepter et accéder à mon espace**.

**Refus et cas particuliers.**
- **Refuser et me déconnecter** ferme la session : sans accord, pas d'accès.
- L'accord est enregistré avec sa date ; il est redemandé si un document change.

### 1.3 Menu principal

**À quoi ça sert.** Point d'entrée vers tous les modules.

**Où.** `Accueil`, juste après la connexion.

![Figure 3 — Le menu principal : deux grandes entrées, GRH et Mon espace.](captures/03-menu-principal.jpg)

**Ce que l'écran montre.**
- Deux cartes : **GRH** (20 sous-menus) et **Mon espace** (6 sous-menus). Chaque carte affiche les premiers raccourcis et un « +n » pour les autres ; **Ouvrir** entre dans la carte.
- Un champ **Rechercher un module…** (raccourci **Ctrl+K**) pour aller directement à un écran.
- Un agent simple ne voit que Mon espace.

**Comment faire.** Ouvrir une carte, ou taper quelques lettres dans la recherche puis choisir l'écran.

### 1.4 Les pages GRH et Mon espace

![Figure 4 — La page GRH : huit rubriques.](captures/04-menu-grh.jpg)

La page **GRH** regroupe :

| Rubrique | Ce qu'elle ouvre |
| --- | --- |
| Tableau de bord | Effectifs, absences, formation, visas en attente et états de tout le personnel |
| I. Gestion des Postes, Effectifs et Compétences | Cartographie des postes de travail, situation optimale, mobilité interne, formation (élaboration du plan, mise en œuvre, bilan) et recrutement (besoins en personnel exprimés par les structures, Conférence interne, Catalogue des mesures nouvelles, dotation, bilan de satisfaction) |
| II. Gestion administrative | Situation administrative, procédures disciplinaires, suivi des congés, suivi des absences, gestion des fins de carrière, bilan de la gestion de carrière |
| III. Gestion de l'Action Sociale | Pas encore de contenu : carte grisée, « Bientôt disponible » |
| IV. Gestion des politiques de motivation du personnel | Distinctions |
| V. Gestion des documents publics et communication | Notes, circulaires, annonces |
| VI. Gestion des projets et études RH | Projets et études menés en ressources humaines |
| VII. Statistiques | Tableaux croisés dynamiques, graphiques, classeurs Excel |

Le **tableau de bord du personnel** n'a plus de carte sur cette page : il reste dans la barre latérale du menu GRH. Dans la barre latérale, la carte **GPEC** range ses entrées sous des titres dépliables : Cartographie, Situation optimale, Mobilité interne, Formation, Recrutement ; la rubrique de la page ouverte est dépliée, les autres repliées.

![Figure 5 — La page Mon espace : profil, dossiers en cours, équipe.](captures/05-menu-mon-espace.jpg)

La page **Mon espace** regroupe : **Profil agent**, **Dossiers en cours** (avec un résumé, par exemple « 1 dossier en cours, dont 0 à traiter par vous ») et **Mon équipe** (Tableau de bord, Demandes en attente de validation, Ma team).

### 1.5 La barre du haut : réseau, messagerie, notifications, profil

La barre du haut reste affichée sur tous les écrans :
- l'indicateur **En ligne** / hors ligne ;
- l'icône de **messagerie** avec la pastille des messages non lus ;
- la **cloche** des notifications ;
- l'icône **i** (aide) ;
- le menu du **compte** (nom, fonction), pour atteindre Secrétariat, Paramètres et se déconnecter.

#### 1.5.1 Notifications

![Figure 6 — Le panneau des notifications.](captures/06-notifications.jpg)

La cloche ouvre le panneau : filtres **Toutes** et **Non lues**, bouton **Tout marquer comme lu**. Une notification annonce par exemple une demande à viser, un complément requis, une nomination signée ou l'ouverture d'une campagne. Cliquer une notification mène au dossier concerné. Les notifications arrivent en temps réel.

#### 1.5.2 Messagerie

![Figure 7 — La messagerie : conversations, recherche et nouveau message.](captures/07-messagerie.jpg)

L'icône de messagerie ouvre un panneau latéral : liste des conversations (individuelles ou de groupe), champ **Filtrer les conversations…**, bouton **Nouveau**, **Fermer la messagerie**. On y envoie du texte et des médias ; les médias sont conservés **48 heures**. Un bouton rond flottant, en bas à droite, ouvre aussi la messagerie.

### 1.6 Aide et documentation

![Figure 8 — L'écran d'aide.](captures/08-aide.jpg)

**Où.** Icône **i**, ou lien **Aide** en bas de page.

L'écran « Aide & documentation » répond à « Comment utiliser le SIGRH » : règles communes, périmètre du compte, habilitations, signature et PDF, rôle de la barre du haut, des notifications et de la messagerie, du profil et du tableau de bord, avec pour chaque écran la rubrique « Fait quoi ? ».

### 1.7 Sondage de satisfaction

![Figure 9 — Le sondage.](captures/09-sondage.jpg)

**Où.** `/app/sondage` (proposé aux agents concernés).

Le sondage évalue les sessions de formation continue et la digitalisation des demandes de congés. Répondre aux questions puis valider. Les résultats se lisent dans Communication (module 7, « Sondage »).

### 1.8 Tickets DSI : signaler un problème

![Figure 10 — Les tickets DSI.](captures/10-tickets-dsi.jpg)

**À quoi ça sert.** Faire remonter une panne ou une question à la direction des systèmes d'information.

**Où.** Depuis la page de connexion (sans compte, avec limitation par adresse et par heure) ou depuis l'application (**Tickets DSI**).

**Comment faire.** Décrire le problème, joindre une capture si besoin, valider. La DSI suit le ticket dans le même écran. Le numéro d'astreinte DSI, s'il est configuré, s'affiche sur la page de connexion.

---

## Module 2 — Mon espace

Mon espace est le poste de travail quotidien : son propre dossier, les demandes, le courrier à traiter, l'équipe.

### 2.1 Profil agent

**À quoi ça sert.** Consulter et tenir à jour son dossier, déposer ses demandes (congé, permission, acte, mutation), suivre sa formation, lire ses événements.

**Qui y accède.** Tout agent, pour son propre dossier. Un responsable ou la DRH consulte le dossier d'un agent par l'écran « Dossier de l'agent » (module 3, §3.6).

**Où.** `Mon espace` → `Profil agent`.

L'écran comporte un bandeau (photo, nom, matricule, emploi, fonction, position) et **huit onglets**. Le chiffre rouge sur un onglet compte les éléments à lire ou à compléter.

#### 2.1.1 Onglet « Mon profil »

![Figure 11 — Mon profil : état civil, pièce d'identité, coordonnées, personne à prévenir.](captures/11-profil-identite.jpg)

**Ce que l'écran montre.** Les rubriques **État civil** (identification, naissance), **Situation matrimoniale**, **Pièce d'identité**, **Coordonnées**, **Personne à contacter en cas d'urgence**, puis la **Situation administrative** (identification administrative, affectation, emploi, fonction et grade, prises de service). Les champs obligatoires portent une étoile ; ceux qui ne sont pas renseignés s'affichent « Non renseigné » en rouge.

**Comment faire.**
1. **Imprimer l'état (PDF)** produit l'état de l'agent.
2. **Mettre à jour mes informations** ouvre la modification.

![Figure 12 — La mise à jour : champs modifiables, pièces et ajout d'enfants ou de diplômes.](captures/12-profil-mise-a-jour.jpg)

3. Corriger les champs : nom, prénoms, sexe, date et lieu de naissance, statut matrimonial (non renseigné, célibataire, marié(e), veuf/veuve, divorcé(e)) et date du mariage, type et numéro de la pièce d'identité (CNI, passeport, attestation d'identité, permis de conduire, carte consulaire), adresse de résidence, ville ou commune, téléphones, adresse e-mail, personne à prévenir.
4. Joindre les pièces : **Enregistrer la pièce** (document PDF, PNG, JPG ou WEBP, **5 Mo maximum**) ; **Verser l'acte de mariage** ; **Ajouter l'enfant** (garçon ou fille) ; **Ajouter le diplôme** (CEPE, BEPC, BAC, Licence, Master…).
5. **Soumettre à validation** : la mise à jour est examinée par la DRH avant d'entrer au dossier. **Annuler** abandonne.

**Refus et cas particuliers.**
- Une pièce obligatoire manquante est signalée en rouge (par exemple « Pièce d'identité obligatoire : non versée. »).
- Le fichier est analysé par l'antivirus ; une menace est refusée.

#### 2.1.2 Onglet « Mes documents »

![Figure 13 — Dossier personnel numérique.](captures/13-profil-documents.jpg)

Le **dossier personnel numérique** classe les pièces en trois familles : **Actes d'état civil**, **Diplômes & Certifications**, **Actes administratifs**. L'agent y retrouve les actes qui lui ont été délivrés (par exemple une attestation signée) et peut les télécharger.

#### 2.1.3 Onglet « Demande de congé »

![Figure 14 — Le formulaire de demande de congé.](captures/14-conge-formulaire.jpg)

**Ce que l'écran montre.** En tête, les droits de l'exercice (**Droits annuels acquis**, **Jours consommés**, **Reliquat** des exercices antérieurs) ; puis **Demandes en cours** et **Demandes traitées**. Le bouton **Nouvelle demande** ouvre le formulaire.

**Comment faire.**
1. **Nature de la demande** : taper pour filtrer (Congé annuel, maternité, paternité, parental, maladie courte ou longue durée, autorisations d'absence pour événement familial ou convenance personnelle, absence pour mission, pour formation…).
2. **Date de début (incluse)** et **Date de reprise effective**.
3. **Observations ou adresse de séjour** durant le congé.
4. Choisir un **remplaçant** (facultatif).
5. **Enregistrer en brouillon** (reprise possible) ou **Transmettre pour visa**.

![Figure 15 — Une demande de congé transmise et son circuit.](captures/15-conge-suivi.jpg)

**Ce qui se passe.** La demande suit le circuit du congé : supérieur hiérarchique, visa de la sous-direction, visa DRH ; puis le secrétariat édite le **certificat de cessation de service** (module 10).

**Refus et cas particuliers.**
- Pendant une campagne de planification, les dates se déposent au titre de la campagne (« Campagne de congés en cours : dates à déposer ») : voir §3.3.
- Un nombre de jours supérieur au solde est refusé.

#### 2.1.4 Onglet « Demande de permission »

![Figure 16 — La demande de permission : le type, les dates, le motif.](captures/16-permission-formulaire.jpg)

**Comment faire.**
1. **Nouvelle demande**.
2. **Permission demandée** : Autorisation spéciale d'absence, Permission spéciale d'absence, Permission (général), Autorisation d'horaire pour allaitement…
3. **Date de début** et **Date de fin**.
4. **Motif / précisions**. **Justificatif** (facultatif ou obligatoire selon la permission ; 5 Mo maximum).
5. Relire le document qui s'affiche en dessous, puis **Transmettre la demande**.

**Refus et cas particuliers.**
- Si le modèle de document de l'acte n'existe pas encore, un message rouge l'indique : « Le modèle de document de cet acte n'est pas encore disponible… » ; la demande suit tout de même son circuit.
- « Aucun supérieur hiérarchique (N+1) n'est rattaché… » : le compte n'a pas de supérieur ; l'administrateur doit le renseigner (module 11).

![Figure 17 — La permission transmise : les quatre étapes (Requête déposée, Supérieur hiérarchique, Visa DRH, Acte délivré).](captures/17-permission-suivi.jpg)

**Le suivi.** Chaque demande affiche une barre d'avancement et ses étapes : **Requête déposée**, **Supérieur hiérarchique** (« À valider »), **Visa DRH**, **Acte délivré**. Une notification confirme la transmission. À la fin, l'étape devient « En cours de signature », puis « Clôturée : acte délivré ».

#### 2.1.5 Onglet « Demande d'actes »

![Figure 18 — La demande d'acte : l'aperçu du document s'affiche avant l'envoi.](captures/18-acte-formulaire.jpg)

**Comment faire.**
1. **Nouvelle demande**, puis **Acte demandé** : Attestation de travail, Attestation de présence au poste, Autre (à préciser).
2. **Motif / précisions** : obligatoire (« Précisez le motif de votre demande. » tant qu'il est vide, le bouton reste grisé).
3. Joindre le justificatif si l'acte l'exige.
4. L'**aperçu** du document (en-tête du ministère, numéro, date) s'affiche ; relire, puis **Transmettre la demande**.

![Figure 19 — La demande d'acte suivie jusqu'à la signature.](captures/19-acte-suivi.jpg)

**Le suivi.** « DM-2026-0916 · déposée le … », barre d'avancement, étapes ; **En cours de signature** quand tous les visas sont obtenus. Le document signé, versé par le secrétariat, se télécharge depuis la demande.

#### 2.1.6 Onglet « Formation »

![Figure 20 — La formation de l'agent : candidatures, modules ouverts, parcours.](captures/20-profil-formation.jpg)

**Ce que l'écran montre.** **Mes candidatures** (avec leur circuit de validation), **Modules ouverts aux inscriptions**, **Parcours de formation** (modules suivis).

**Comment faire.** **S'inscrire à un module** ou **Postuler** ouvre le « Dépôt de candidature à un module agréé » : **Agent bénéficiaire**, **Module** (liste des cycles de préparation aux concours professionnels, cycles de perfectionnement…). **Transmettre ma candidature**. Le suivi est repris dans le module 5.

#### 2.1.7 Onglet « Demande de mutation »

![Figure 21 — La demande de mutation.](captures/21-profil-mutation.jpg)

**Comment faire.** **Demander ma mutation** : **Structure demandée** (obligatoire), **Date souhaitée**, **Motif** (obligatoire, par exemple « rapprochement familial, besoin du service, adéquation du poste avec mon profil »). **Enregistrer**. La demande remonte la hiérarchie ; elle apparaît chez le responsable dans « Mutations à viser ».

#### 2.1.8 Onglet « Événements »

![Figure 22 — Événements, communiqués et notifications.](captures/22-profil-evenements.jpg)

Trois sous-rubriques : **Événements**, **Communiqués** (les publications officielles du module 7 qui concernent l'agent) et **Notifications**. Les accusés de lecture se donnent ici.

---

### 2.2 Dossiers en cours (le courrier et les tâches)

**À quoi ça sert.** Enregistrer un courrier, l'imputer (le confier) à des collaborateurs ou à des services, suivre son traitement jusqu'au bout. Une **tâche** suit le même chemin sans courrier.

**Qui y accède.** Tout responsable et toute secrétaire. Un agent y voit ce qui lui est confié.

**Où.** `Mon espace` → `Dossiers en cours`.

![Figure 23 — Dossiers en cours : cinq compteurs et la liste.](captures/23-dossiers-liste.jpg)

**Ce que l'écran montre.**
- Dans l'en-tête de page : les boutons **Imputer un courrier** et **Confier une tâche**.
- Cinq compteurs cliquables : **À traiter par vous**, **En retard**, **À relancer**, **Suivis**, **Traités**.
- Une zone de recherche (**Rechercher un dossier** : objet, référence, agent) et un tableau : **Référence**, **Objet**, **Imputé à**, **Statut**, **Délai**, **Ouvert depuis**, bouton **Ouvrir**.
- Les badges **Urgent** (rouge) et **Confidentiel** (rouge avec coche).
- Un tri automatique : **d'abord l'urgence signalée, puis les dossiers en cours, puis le délai le plus proche.**

#### 2.2.1 Imputer un courrier

**Comment faire.**

![Figure 24 — Le bordereau d'imputation : case Confidentiel, expéditeur, références et dates.](captures/24-bordereau-haut.jpg)

1. Cliquer **Imputer un courrier**. Le **bordereau d'imputation du courrier** (en-tête de la DRH) s'ouvre : « la fiche, comme sur le papier ».
2. **Confidentiel** : cocher la case rouge si le dossier ne doit être vu que des personnes concernées.
3. **Expéditeur** (qui a adressé le courrier), **Référence : N°** (modèle « 2026/0456/DGBF »), **Date d'arrivée** (par défaut aujourd'hui), **Date du courrier**, **Objet**, **Délai de traitement** ; le numéro d'**enregistrement** est « attribué à l'enregistrement » (DOS-2026-0001, etc.).
4. **Imputation décidée par** (facultatif) : par défaut la personne qui saisit ; la secrétaire peut désigner le responsable **au nom duquel** elle impute.

![Figure 25 — Imputation : services et collaborateurs, puis les instructions à cocher.](captures/25-bordereau-imputation.jpg)

5. **I. Imputation du courrier / DRH** : cocher les **services** (sous-directions, services : « Reçu par … ») et les **collaborateurs**. Un champ **Chercher un collaborateur** aide. **La liste ne propose que les personnes et les services placés sous votre supervision, jamais votre hiérarchie.** Elle montre le nom et le matricule, sans la fonction.
6. **II. Instructions** : cocher **Urgence signalée**, puis les instructions : Attribution, Classement, Information, Étude, Examen et projet de réponse, Vérification, Nécessaire à faire, Réponse, M'en parler / Me voir, Affichage, Suivi ; compléter **Observations**.

![Figure 26 — Suivi du dossier : traitement à faire, relance, responsables, pièce jointe, clôture automatique.](captures/26-bordereau-suivi.jpg)

7. **Suivi du dossier** (ces réglages ne figurent pas sur le bordereau : ils servent au rappel automatique, à la clôture et au suivi) : **Traitement à faire**, **Prochaine relance** (facultatif), **Responsable du suivi** et **Responsable de l'exécution** (par défaut, la même personne ; « Sans imputation sur le bordereau, il reçoit le dossier »), **Pièce jointe** (le courrier numérisé), **Clôture automatique** (« le dossier est traité définitivement dès que chacun a rendu sa part »).
8. **Enregistrer**. Le message « Dossier imputé » confirme.

**Refus et cas particuliers.**
- « Cochez au moins un collaborateur ou un service. »
- « Aucun collaborateur ni service à qui imputer… » : personne n'est sous votre supervision.
- « Ce champ est obligatoire. »
- Qui voit le dossier : un dossier ordinaire est vu de l'imputeur, des personnes imputées, et **des agents de la DRH et de la sous-direction du personnel de la DAAF** (suivi général). Un dossier **confidentiel** n'est vu **que des personnes concernées** ; la fiche PDF porte l'encadré **CONFIDENTIEL**.

#### 2.2.2 Confier une tâche

**Comment faire.** **Confier une tâche** ouvre la fiche « I. Tâche confiée à » : **Décrivez la tâche attendue**, **Confiée à** (au moins un collaborateur ou un service : « Choisissez à qui confier la tâche : cochez au moins un collaborateur ou un service. »), **Demandé par** (facultatif), délai, urgence, confidentiel, relance. **Confier la tâche** enregistre.

#### 2.2.3 Traiter un dossier

![Figure 27 — Un dossier imputé : parcours Enregistré, Imputé, En cours, Traité.](captures/27-dossier-detail.jpg)

**Ce que l'écran montre.** Le parcours à quatre jalons (**Enregistré → Imputé → En cours → Traité**), les badges (Courrier, Urgent, statut, jours restants), le traitement à faire, la provenance, les dates, les responsables, la clôture automatique.

![Figure 28 — Les actions du destinataire, les imputations et l'historique.](captures/28-dossier-actions.jpg)

**Comment faire.**
1. **Prendre en charge** : le dossier passe « En cours de traitement » ; l'historique le note.
2. **Imputer** : confier à son tour le dossier à ses propres collaborateurs.
3. **Noter l'avancement** (« Où en est le dossier ? ») : texte libre pour tous ceux qui suivent.

![Figure 29 — Noter l'avancement.](captures/29-dossier-avancement.jpg)

4. **J'ai terminé ma part** : chaque destinataire clôt sa part ; avec la clôture automatique, le dossier est **traité** quand tous ont terminé.
5. **Traité, suite attendue** : clôt sans attendre les autres (« Sans effet s'il est traité, suite attendue »). **Clore le dossier** clôt le dossier avec une conclusion (facultative).
6. **Ouvrir le PDF** du bordereau.
7. La colonne **Historique** garde chaque geste : enregistrement, imputation (avec les cases cochées), prise en charge, avancement, clôture.

![Figure 30 — Après « J'ai terminé ma part ».](captures/30-dossier-part-terminee.jpg)

**Refus et cas particuliers.**
- « Action impossible » : vous n'êtes pas concerné par le dossier ou il est déjà clos.
- Les relances automatiques et les dossiers en retard se retrouvent dans les compteurs **À relancer** et **En retard**.

---

### 2.3 Demandes en attente de validation

**À quoi ça sert.** Viser ou refuser les demandes des agents de son équipe arrivées à son niveau.

**Qui y accède.** Tout responsable (chef de service, sous-directeur, directeur…).

**Où.** `Mon espace` → `Mon équipe` → `Demandes en attente de validation`.

![Figure 31 — Les demandes à viser : permissions, actes, congés, mutations.](captures/31-validations.jpg)

**Ce que l'écran montre.** Un compteur et des listes par nature : **Permissions à viser**, **Actes à viser**, **Congés à viser**, **Mutations à viser**. Chaque ligne donne l'agent, la référence (DM-2026-0915), l'**étape** du circuit (« Étape 2 : Supérieur hiérarchique ») et le motif.

**Comment faire.**
- **Viser** : la demande passe au niveau suivant du circuit ; le visa est horodaté.
- **Refuser** : saisir le **motif du refus** (obligatoire) puis **Refuser la demande** ; « L'agent en est informé avec ce motif. »

**Refus et cas particuliers.**
- « La décision n'a pas pu être enregistrée. » : réessayer.
- Un refus sans motif est impossible.
- Un responsable ne voit que les demandes qui l'attendent : la liste se vide à mesure qu'il vise.

---

### 2.4 Ma team

**À quoi ça sert.** Voir et composer son équipe, régler le taux de présence de sa structure, demander la mutation d'un agent.

**Qui y accède.** Les responsables.

**Où.** `Mon espace` → `Mon équipe` → `Ma team`.

![Figure 32 — Ma team : composition, taux de présence, liste des collaborateurs.](captures/32-ma-team.jpg)

**Ce que l'écran montre.**
- **Composition de l'équipe** : « Vous pouvez ajouter un collaborateur à votre équipe ; l'ajout prend effet quand votre supérieur l'a confirmé. »
- **Configuration du taux de présence de votre structure** : la part minimale d'agents présents pour assurer la continuité du service ; « sans taux défini, la structure reprend celui de la structure qui la contient, puis celui du ministère (65 %) ». Le taux s'affiche « hérité » tant qu'on ne l'a pas fixé.
- **Ma team** : la liste des collaborateurs, filtrable **Tous**, **Rattaché à vous**, **Même service**, avec recherche (nom, matricule, fonction).
- **Mutations de mon équipe**.

**Comment faire.**

![Figure 33 — Ajouter un collaborateur.](captures/33-ma-team-ajout.jpg)

1. **Ajouter un collaborateur** : chercher l'agent (nom, prénoms ou matricule), **Ajouter**. L'ajout est confirmé par le supérieur.
2. **Taux de présence** : saisir le pourcentage, **Enregistrer**. Un congé qui ferait passer la présence sous ce taux est signalé à la planification (§3.3).

![Figure 34 — Demander la mutation d'un agent de son équipe.](captures/34-ma-team-mutation.jpg)

3. **Demander la mutation d'un agent** : choisir l'**agent**, la **structure demandée** (obligatoire), la **date souhaitée**, le **motif** (obligatoire).

---

### 2.5 Tableau de bord de l'équipe

**À quoi ça sert.** Piloter son équipe au quotidien.

**Où.** `Mon espace` → `Mon équipe` → `Tableau de bord`.

![Figure 35 — Le tableau de bord d'un chef de service.](captures/35-tableau-de-bord-chef.jpg)

**Ce que l'écran montre.** Un message d'accueil, puis quatre ensembles :
- **I. L'équipe au quotidien** : « Qui est là aujourd'hui » (agents absents, retour prévu, nature), bouton **Absents (n)** / **Toute l'équipe**, congés et permissions des 30 prochains jours.
- **II. Congés** : soldes de congés (jours restants, dont reliquats, par exercice), plan de congés.
- **III. Carrière** : échéances de position des 90 prochains jours ; **départs à la retraite dans les 3 ans** (limite d'âge, date de départ, dossier de retraite).
- **IV. Formation** : suivi de la formation de l'équipe.

Le tableau de bord ne montre que les agents du périmètre du compte.

![Figure 36 — Le même tableau de bord vu par le DRH : toute la direction.](captures/36-tableau-de-bord-drh.jpg)

---

## Module 3 — Gestion administrative

Ce module (carte **II. Gestion administrative**) regroupe, sous la sous-direction de la gestion des carrières, six écrans : situation administrative, procédures disciplinaires, suivi des congés, suivi des absences, gestion des fins de carrière (§4.1), bilan de la gestion de carrière. S'y ajoute le **dossier de l'agent** (vue des responsables).

**Qui y accède.** La DRH et les gestionnaires RH habilités, avec leur périmètre (« Données du personnel »).

### 3.1 Situation administrative

**À quoi ça sert.** Tenir le registre des positions des agents (activité, détachement, disponibilité…) et leur parcours dans la fonction publique.

**Où.** `GRH` → `II. Gestion administrative` → `Situation administrative`.

![Figure 40 — Le registre des positions.](captures/40-situation.jpg)

**Ce que l'écran montre.**
- Trois compteurs : **Effectif du personnel**, **En activité**, **En détachement**, **En disponibilité**, chacun avec sa part du registre et les échéances proches.
- Le **registre des positions** : une ligne par agent (Agent, Position, Actions), recherche (**Rechercher un agent**), pagination, bouton **Exporter (Excel)**.

**Comment faire.** Sur une ligne : **Positions administratives de …** (historique des positions), **Parcours fonction publique de …**, **Modifier la situation de …** (nouvelle position, dates, référence de l'acte).

### 3.2 Suivi des absences

**À quoi ça sert.** Suivre les permissions et les absences que les agents demandent depuis leur profil.

**Où.** `GRH` → `II. Gestion administrative` → `Suivi des absences`.

![Figure 41 — Suivi des absences : indicateurs et demandes de permission.](captures/41-absences.jpg)

**Ce que l'écran montre.** Quatre indicateurs (**Demandes accordées** : actes délivrés ; **Demandes en traitement** : dans le circuit ; **Demandes validées** : en signature ; **Taux de présence** avec le quorum minimal), le bouton **Rapport d'assiduité mensuel (PDF)**, puis la liste « Demandes de permission » avec l'avancement de chaque circuit, les filtres (agent, structure, type de permission, état : En traitement, Validée, Accordée, Refusée) et la pagination.

**Comment faire.** **Détail** ouvre le circuit d'une demande ; **Valider** ou **Invalider** enregistre la décision quand c'est à la DRH de la rendre.

### 3.3 Suivi des congés et planification annuelle

**À quoi ça sert.** Planifier les congés de l'année pour tout le ministère en respectant la continuité du service, et suivre les demandes.

**Où.** `GRH` → `II. Gestion administrative` → `Suivi des congés`.

![Figure 42 — Supervision et planification des congés annuels.](captures/42-conges.jpg)

**Ce que l'écran montre.** Le titre « Supervision & planification des congés annuels » (exercice actif), puis :
- **Exporter l'état des congés** ;
- **Campagnes de planification des congés** : **Ouvrir une campagne** ;
- le bandeau de la campagne (« Aucune campagne de planification ouverte ») et le **quorum global** ;
- quatre indicateurs : volume global acquis, jours consommés, **reliquats N-1 à apurer**, taux de présence de service ;
- **Quorum mensuel de présence** (présence minimale en %) ;
- **Radar annuel des congés et périodes critiques** ;
- le **registre des demandes de congé**, avec recherche et filtres **Nature du dépôt** (Demandes de congé, Dates de la campagne, Arbitrages RH) et **Avancement** (En cours, Accordés, Refusés).

**Comment faire : ouvrir la campagne.**

![Figure 43 — Ouvrir une campagne de planification.](captures/43-campagne.jpg)

1. **Ouvrir une campagne**. Renseigner : **Exercice**, **Choix des agents jusqu'au**, **Responsables jusqu'au**, **Équipe RH jusqu'au**, **DRH jusqu'au**, **Délai de la campagne**, et le **Communiqué aux agents**. Chaque champ a une icône « Explication ».
2. **Ouvrir la campagne** : le communiqué est publié, les agents voient « Campagne de congés en cours : dates à déposer ».

**Le déroulé de la campagne** (paliers : agent → hiérarchie → RH → DRH → publié) :
1. **Les agents choisissent leurs dates** depuis leur profil (premier jour puis dernier jour ; deux temps possibles), puis **Valider mes congés** : « Dates transmises à votre supérieur ».
2. **Les responsables** voient « Calendrier de ma structure », visent les dates, **fixent** celles qui manquent (« Agents sans dates », **Fixer ces congés**), **Demandent une modification** ou **Renvoient** le plan, puis **Transmettent au niveau suivant**.
3. **L'équipe RH** consolide : « Ensemble soumis au DRH ».
4. **Le DRH** vise et **publie** (**Viser et publier**) : congés arrêtés et notifiés.

**Refus et cas particuliers.**
- Un avis défavorable est motivé (« Indiquez la période proposée et la raison (quorum, continuité du service…) ») ; l'agent est notifié (« Avis défavorable notifié »).
- **Rejeter** une demande exige un motif (« Le motif est obligatoire. »).
- **Signer** appose le visa de signature sur un arrêté de congé.

### 3.4 Procédures disciplinaires

**À quoi ça sert.** Suivre les dossiers de discipline du premier et du second degré et préparer les convocations.

**Où.** `GRH` → `II. Gestion administrative` → `Procédures disciplinaires`.

![Figure 44 — Conseil de discipline et procédures contentieuses.](captures/44-discipline.jpg)

**Ce que l'écran montre.** Les compteurs « Dossiers en instruction » et « Décisions disciplinaires (2026) » (1er degré, 2nd degré, non-lieu) ; le registre décisionnel avec **Procédure** (DISC-2026-012), **Agent**, **Faute**, **Phase** et quatre actions par ligne : **Consulter le dossier**, **Modifier la procédure**, **Supprimer la procédure**, **Générer la convocation**. Filtres : structure, degré (1er degré, 2nd degré — conseil convoqué).

![Figure 45 — Ouvrir une procédure.](captures/45-discipline-ouverture.jpg)

**Comment faire.** **Ouvrir une procédure** : **Agent mis en cause** (obligatoire), **Nature de la faute statutaire** (liste des fautes déjà enregistrées, qui s'affichent pendant la saisie), **Faits reprochés**, **Personne chargée du suivi** (facultatif). **Ouvrir la procédure** enregistre. Le degré encouru est rappelé : « Ministre de tutelle (1er degré encouru) » ou « Ministère fonction publique (2ème degré encouru) ».

**Refus et cas particuliers.** Une suppression demande confirmation ; la procédure supprimée n'est plus retrouvée.

### 3.5 Bilan de la gestion de carrière

**Où.** `GRH` → `II. Gestion administrative` → `Bilan de la gestion de carrière`.

![Figure 76 — Bilan de la gestion de carrière.](captures/76-bilan-carriere.jpg)

Tableaux de synthèse de l'année : **effectifs par situation**, **effectifs par catégorie**, **parcours : actes de carrière 2026**, **sanctions disciplinaires prononcées**, **congés**, **absences et permissions**, **sorties par motif**. Lecture seule.

### 3.6 Dossier de l'agent (vue des responsables)

**À quoi ça sert.** Consulter le dossier complet d'un agent du périmètre.

**Où.** `/app/dossiers/<matricule>` ; accessible depuis les listes (clic sur un agent).

![Figure 48 — Le dossier de l'agent : actions administratives, situation, fascicule des actes.](captures/48-dossier-agent.jpg)

**Ce que l'écran montre.** Le bandeau de l'agent (matricule, corps, grade, échelon, indice, ancienneté, date de départ à la retraite) et **six onglets** : **Carrière, Actes & Mutations**, **Notations & Évaluations**, **Congés & Absences**, **Action sociale & Prêts**, **Formation & Parcours**, **Pièces jointes & Actes numérisés**. Un onglet absent ou grisé indique que l'habilitation du compte ne le permet pas.

**Boutons d'en-tête.** **Dossier (PDF)** ; **Transmettre pour mutation** (initier un dossier d'affectation) ; **Réinitialiser l'accès de l'agent** (portail libre-service du fonctionnaire).

**L'onglet « Carrière, Actes & Mutations ».** **Actions administratives** (avancements, arrêtés), **Situation administrative** (identité statutaire, rattachement, emploi et fonction, prises de service), **Fascicule des actes administratifs**, **Projection d'avancement et retraite**.

![Figure 49 — L'onglet Congés & Absences : circuit, planning, registre des actes de congé.](captures/49-dossier-conges.jpg)

**L'onglet « Congés & Absences ».** Circuit de validation, planning de la sous-direction, **registre historique des actes individuels de congé** (référence, période d'effet, durée, remplaçant intérimaire, statut légal, arrêté). Boutons : **Bilan trimestriel**, **Demander un congé** (pour l'agent), **Filtrer**, **Exporter le relevé statutaire 3 ans**.

![Figure 50 — L'onglet Formation & Parcours.](captures/50-dossier-formation.jpg)

**L'onglet « Formation & Parcours ».** Modules agréés (référence, intitulé et organisme, cible statutaire, crédits, statut de la session), parcours professionnel certifié (volume horaire, statut, attestation). Boutons : **Télécharger le bilan (PDF)**, **S'inscrire**, **Générer le passeport certifié**, **Historique des évaluations**.

![Figure 51 — L'onglet Pièces jointes & Actes numérisés : le coffre du dossier.](captures/51-dossier-pieces.jpg)

**L'onglet « Pièces jointes & Actes numérisés ».** Le **coffre du dossier** : pièces vérifiées, pièces en attente de vérification, volume versé, visite médicale ; inventaire, répartition, derniers versements, contact de l'agent. Boutons : **Téléverser une pièce**, **Exporter les pièces**, **Calculer l'empreinte du coffre** (preuve d'intégrité).

---

## Module 4 — Fins de carrière et politiques de motivation

### 4.1 Gestion des fins de carrière

**À quoi ça sert.** Anticiper les départs à la retraite des cinq prochaines années et suivre chaque dossier jusqu'à la CGRAE ; enregistrer les autres cessations (démission, licenciement, révocation, décès).

**Qui y accède.** La DRH et les gestionnaires RH habilités.

**Où.** `GRH` → `II. Gestion administrative` → `Gestion des fins de carrière`.

![Figure 46 — Gestion des fins de carrière.](captures/46-fin-de-carriere.jpg)

**Ce que l'écran montre.**
- Cinq indicateurs : **Départs de l'année en cours**, **Départs dans les 5 prochaines années**, **Réception des dossiers**, **Transmission à la Fonction publique**, **Transmission à la CGRAE**, avec le nombre de dossiers et le pourcentage d'avancement.
- Le tableau **Liste des agents admis à la retraite dans les 5 prochaines années**, **regroupé par année** : **Agent & matricule**, **Société / direction**, **Grade & ancienneté**, **Date limite / âge**, **Statut**, **Actions**.
- Les filtres : recherche (nom, matricule, grade, motif…), **Toutes les années**, **Toutes les structures**, **Statut : tout afficher**.

**La règle d'âge.** Un agent part le **31 décembre de l'année** où il atteint **60 ans** (grades jusqu'à A3) ou **65 ans** (de A4 à A7). Un **report** se fait par **décret présidentiel** (colonne « Nouvel âge (report) » et « Date du décret »).

**Le suivi d'un dossier de retraite.** Le crayon d'une ligne ouvre le dossier : cocher la **réception des dossiers** (pièces reçues), la **transmission à la Fonction publique**, la **transmission à la CGRAE**, puis l'**instruction achevée**. Le statut affiché passe de « Agent notifié » à « Réception des dossiers », « Transmission à la CGRAE », jusqu'à « Instruction achevée ».

![Figure 47 — Enregistrer une cessation.](captures/47-cessation.jpg)

**Enregistrer une cessation.** Bouton **Enregistrer une cessation** : **Motif** (Démission, Licenciement, Révocation, Décès), **Agent**, **Date d'effet**, **Précision** ; **Enregistrer**.

**Refus et cas particuliers.**
- « Âge inconnu » : la date de naissance manque dans le profil.
- Le dossier de retraite d'un agent sans grade suit la limite des 60 ans.

### 4.2 Distinctions

**À quoi ça sert.** Tenir le registre des agents distingués : **ordre du mérite de la fonction publique** (Chevalier, Officier, Commandeur — décerné par le ministère de la Fonction publique) et **prix d'excellence** (remis par la Primature).

**Où.** `GRH` → `IV. Gestion des politiques de motivation du personnel` → `Distinctions`.

![Figure 74 — Les agents distingués : une seule table, avec ses filtres.](captures/74-distinctions.jpg)

**Ce que l'écran montre.** Une table unique : **Année**, **Matricule**, **Agent**, **Sexe**, **Emploi**, **Structure**, **Type**, **Actions** (modifier, retirer). Filtres en en-tête : recherche, type, année, structure, sexe.

![Figure 75 — Nouvelle distinction.](captures/75-distinction-nouvelle.jpg)

**Comment faire.** **Nouvelle distinction** : choisir la **distinction** (Ordre du mérite de la fonction publique, Prix d'excellence), l'**agent** (obligatoire), le **grade** (Chevalier, Officier, Commandeur — pour l'ordre du mérite), l'**année**, un **détail** (référence du décret). **Enregistrer** : « Distinction ajoutée ». Le titre se compose automatiquement.

**Refus et cas particuliers.** Une distinction exige un agent visible dans le périmètre du compte.

---

---

## Module 5 bis — GPEC : cartographie, situation optimale, mobilité interne

La gestion prévisionnelle des emplois et des compétences suit un ordre : on **cartographie** les postes de chaque structure ; on rapproche cette cartographie de la **situation actuelle** ; chaque écart se règle par la **mobilité interne** (un agent déjà en place ailleurs) ou par la **formation** (remise à niveau du personnel présent) ; ce n'est qu'ensuite qu'on passe au **recrutement** (module 6).

**Qui y accède.** La DRH et l'administrateur voient toutes les structures ; un gestionnaire RH ne voit que la sienne.

### 5 bis.1 Cartographie des postes de travail

**À quoi ça sert.** Dresser, structure par structure, la liste des postes de travail, l'emploi attendu sur chacun et, s'il est occupé, l'agent qui le tient.

**Où.** `GRH` → `I. Gestion des Postes, Effectifs et Compétences` → `Cartographie` → `Cartographie des postes de travail`.

**Ce que l'écran montre.**
- Quatre chiffres : **Structures**, **Postes de travail**, **Postes occupés**, **Postes vacants**.
- Deux vues, au choix : **Tableau** (un bloc dépliable par structure : poste, emploi attendu, titulaire ou « Vacant ») et **Organigramme** (les structures rangées selon leur rattachement, leurs postes en pastilles : pleines si le poste est occupé, en pointillés s'il est vacant ; un clic sur une pastille ouvre le poste).
- Une recherche (structure, poste, emploi, agent).

**Comment faire.**
- **Ajouter un poste** : structure, intitulé (obligatoire), emploi attendu (nomenclature, facultatif), **matricule du titulaire** (vide si le poste est vacant). Le crayon modifie, la corbeille retire (confirmation).
- **Charger un fichier Excel** : télécharger d'abord le **Modèle Excel** (colonnes **Structure**, **Poste**, **Emploi**, **Matricule du titulaire** ; une ligne par poste, répétée pour plusieurs postes identiques), le renseigner, puis le charger. Le chargement est **tout ou rien** : une ligne incorrecte, et rien n'est enregistré, les lignes à corriger sont listées. Chargé de nouveau, le même fichier **met à jour** les postes au lieu de les dupliquer.

**Refus et cas particuliers.** Matricule inconnu ; emploi absent de la nomenclature (feuille *Emplois* du modèle) ; structure qui n'est pas la vôtre ; intitulé manquant. Un poste est « occupé » parce qu'un matricule y est déclaré : le système ne le déduit pas du dossier de l'agent.

### 5 bis.2 Situation optimale

**À quoi ça sert.** Montrer, par structure et par emploi, l'écart entre les postes prévus et les agents réellement en place, pour orienter la réponse du gestionnaire.

**Où.** `GRH` → `I. Gestion des Postes, Effectifs et Compétences` → `Situation optimale` → `Écarts avec la situation actuelle`.

**Ce que l'écran montre.**
- Cinq chiffres : structures cartographiées (sur le total), postes prévus, agents en place, agents manquants, agents en surplus.
- Des filtres : **Toutes**, **En déficit**, **En surplus**, **Conformes**, **Non cartographiées**, et une recherche par structure.
- Un bloc par structure : le tableau **Emploi / Postes prévus / En place / Écart / Piste**, la liste des **postes vacants** et celle des **agents sans poste cartographié**.

**La règle.** Un agent en activité est rattaché à la structure la plus précise de son dossier (service, sinon sous-direction, sinon direction). L'**écart** est le nombre d'agents en place moins le nombre de postes prévus : négatif, il manque des agents ; positif, il y en a trop. La **piste** dit : « Mobilité interne possible : N en surplus ailleurs » quand une autre structure a trop d'agents sur le même emploi, « Formation, puis recrutement » sinon, « Mobilité vers une autre structure » pour un surplus. Une structure sans poste cartographié est signalée « Non cartographiée » : aucun écart n'est calculé.

**Limite.** L'écart compare l'emploi du dossier de l'agent à l'emploi attendu du poste : il vaut ce que valent ces deux informations.

### 5 bis.3 Mobilité interne

**À quoi ça sert.** Combler un déficit par un agent déjà en place ailleurs, demander une mutation sans lien avec un écart, et suivre les mutations et les positions administratives.

**Où.** `GRH` → `I. Gestion des Postes, Effectifs et Compétences` → `Gestion des effectifs` → `Mobilité interne`.

**Ce que l'écran montre.**
- **Déficits à combler en interne** : pour chaque emploi en déficit, le nombre qui manque et les **candidats** (agents sans poste, dans une structure où cet emploi est en surplus). Bouton **Demander la mutation** (DRH) : motif prérempli, date souhaitée facultative.
- **Mutations** : référence, agent, origine, destination, date de dépôt, statut (en cours, accordée, refusée) et étape. Bouton **Nouvelle mutation** (DRH) : n'importe quel agent en activité vers n'importe quelle structure, sans lien avec un écart. La demande suit le circuit de validation des mutations (§2.1.7).
- **Positions administratives** : détachement, mise à disposition, disponibilité, hors-cadre, avec dates et état (en cours, à venir, terminée). Bouton **Mettre un agent en position** (DRH) : choisir l'agent, puis renseigner la position dans la fenêtre du dossier (type, structure d'accueil, dates, motif, référence et **acte joint**, obligatoire). Un clic sur une ligne rouvre la position.

**Qui peut quoi.** Seules la DRH et l'administrateur demandent une mutation ou mettent un agent en position (décision D-12) ; un gestionnaire RH consulte les déficits de sa structure, les candidats et les tableaux.

**Refus et cas particuliers.** L'agent est déjà dans la structure demandée ; une mutation est déjà en cours pour lui ; son supérieur hiérarchique est introuvable ; deux positions ne peuvent pas se chevaucher.

## Module 5 — Formation continue

Ce module réunit trois écrans : l'**élaboration du plan de formation**, sa **mise en œuvre** et le **bilan** de la formation (carte **I. Gestion des Postes, Effectifs et Compétences**, rubrique *Formation*).

### 5.1 Élaboration du plan de formation

**À quoi ça sert.** Construire le plan de l'année : recueillir les besoins des agents, les regrouper en modules, ouvrir les inscriptions, instruire les candidatures et choisir qui forme.

**Qui y accède.** La sous-direction Formation continue de la DRH et les comptes habilités sur le module « Formation continue ». Les agents, eux, répondent à la collecte et candidatent depuis leur propre profil (§2.1, onglet *Formation*).

**Où.** `GRH` → `I. Gestion des Postes, Effectifs et Compétences` → `Gestion des effectifs` → `Formation` (au survol) → `Élaboration du plan de formation`.

L'écran porte en haut le bouton **Exporter le plan (XLSX)** et cinq onglets, chacun avec son compteur : **Besoins**, **Modules**, **Candidatures**, **Prestataires**, **Dossier de formation**.

#### 5.1.1 Besoins : la collecte des besoins des agents

![Figure 52 — Collecte des besoins des agents.](captures/52-formation-besoins.jpg)

**Ce que l'écran montre.** Le tableau **Collecte des besoins des agents** : **Besoin**, **Agent**, **Agents** (nombre d'agents concernés), **Priorité**, **Statut**, avec les boutons **Précédent** / **Suivant**. Un besoin passe de **Exprimé** à **Formulé au plan** lorsqu'il est rattaché à un module.

![Figure 57 — Lancer la collecte des besoins.](captures/57-formation-collecte.jpg)

**Comment faire.**
1. Cliquer **Lancer la collecte**.
2. Renseigner **Répondre avant le** (date limite, obligatoire) et le **Message aux agents**.
3. **Envoyer aux agents** : chaque agent reçoit une notification et un onglet *Besoins de formation* à remplir dans son profil.

**Refus et cas particuliers.** Sans date limite, l'envoi est refusé. Un agent hors du périmètre du compte n'apparaît pas dans la liste.

#### 5.1.2 Modules : l'offre de formation

![Figure 53 — Modules et sessions.](captures/53-formation-modules.jpg)

**Ce que l'écran montre.**
- À gauche, la liste **Modules et sessions** : intitulé, organisation (formation de courte durée, de longue durée, formations dispensées par le ministère, après concours professionnel, par des partenaires techniques), période, état et effectifs. Filtres : **Rechercher un module**, **État** (Tous les états, Inscriptions ouvertes, En cours, Planifiées, À planifier, Terminées, Annulées) et organisation.
- À droite, **Besoins à formuler** : les besoins exprimés qui n'ont pas encore de module (ex. « Audit des marchés de travaux — 5 agents — Exprimé »).

**Comment faire.**
- **Monter un module** à partir d'un besoin : bouton **Formuler** ; **Fusionner** regroupe plusieurs besoins voisins en un seul module. *(Le formulaire de création d'un module n'a pas été ouvert pendant la préparation des captures : ses champs sont à confirmer.)*
- **Ouvrir les inscriptions** / **Fermer les inscriptions** : contrôle le moment où les agents peuvent candidater.
- **Participants** : liste des inscrits ; **Clôturer** : termine la session.
- **Modifier** / **Annuler** : change ou annule un module.

**Refus et cas particuliers.** Un module annulé reste visible dans l'état « Annulées » (à confirmer : il ne reçoit plus de candidature).

#### 5.1.3 Candidatures : le circuit de sélection

![Figure 54 — Candidatures à instruire.](captures/54-formation-candidatures.jpg)

**Ce que l'écran montre.** Un tableau **Agent**, **Module demandé**, **Déposée le**, **Étape**, **Décision**, filtré par pastilles : **À contrôler (SD)**, **Chez le chef de service**, **Au visa DRH**, **Retenues**, **Refusées**, **Toutes**. Un champ de recherche et un filtre par module complètent l'écran.

**Comment faire.** Une candidature suit : agent → chef de service → **sous-direction Formation (contrôle)** → **visa DRH**. Sur la file « À contrôler (SD) », le contrôleur peut **Transmettre au DRH** ou **Refuser** (motif demandé — à confirmer). Le DRH vise ensuite dans sa file « Au visa DRH ». Une candidature retenue inscrit l'agent au module.

#### 5.1.4 Prestataires : qui forme

![Figure 55 — Formateurs et structures formatrices.](captures/55-formation-prestataires.jpg)

**Ce que l'écran montre.** La liste des formateurs et structures formatrices (école publique de formation, institut ou université, cabinet privé agréé, formateurs internes). Case **Afficher les inactifs**.

**Comment faire.** **Nouveau formateur** : **Nom** (obligatoire), type, **Ville**, **Spécialités**, **Contact**, **Téléphone**, **Courriel**, **Début de convention**, **Fin de convention** ; **Enregistrer**. Le crayon **Modifier** change la fiche ; un prestataire peut être rendu inactif.

#### 5.1.5 Dossier de formation : l'historique d'un agent

![Figure 56 — Dossier de formation d'un agent.](captures/56-formation-dossier.jpg)

**Ce que l'écran montre.** À gauche, la liste des agents avec une zone **Rechercher un agent** ; à droite, le dossier de l'agent choisi : formations suivies, en cours et demandées. C'est la même matière que l'onglet *Formation & Parcours* du dossier de l'agent (§3.6).

### 5.2 Mise en œuvre du plan de formation

**À quoi ça sert.** Suivre, session par session, qui est inscrit, où en est la formation et ce qui reste à faire.

**Où.** `GRH` → `I. Gestion des Postes, Effectifs et Compétences` → `Gestion des effectifs` → `Formation` (au survol) → `Mise en œuvre du plan de formation`.

![Figure 58 — Mise en œuvre du plan de formation.](captures/58-formation-suivi.jpg)

**Ce que l'écran montre.**
- Deux regroupements : **Formation hors Côte d'Ivoire** (courte durée, longue durée) et **Formation en Côte d'Ivoire** (dispensées par le ministère, après concours professionnel, par des partenaires techniques), avec un compteur par ligne.
- Le tableau : **Agent**, **Formation**, **Dispensateur**, **Lieu**, **Période**, **État**, **Actions**, et le détail par module : **Module**, **Position**, **Suivi**.

**Comment faire.** **Inscrire un agent** (ou **Ajouter**) dans un module ; **Retirer … du module** pour désinscrire. Le suivi se met à jour au fil de la session.

### 5.3 Bilan de la formation

**À quoi ça sert.** Mesurer ce que le plan a produit sur l'année.

**Où.** `GRH` → `I. Gestion des Postes, Effectifs et Compétences` → `Gestion des effectifs` → `Formation` (au survol) → `Bilan de la formation`.

![Figure 59 — Bilan de la formation.](captures/59-formation-bilan.jpg)

**Ce que l'écran montre.** **Résultats par nature de formation** : **Nature**, **Modules**, **Terminés**, **Agents formés**, **Satisfaction**. Le bilan ne porte ni budget ni montants (décision D-13). Les chiffres se remplissent à mesure que les modules se terminent ; avant cela, le tableau peut être vide.

---

## Module 6 — Recrutement

*(Ce module s'appelait « Programmation des effectifs ».)* Il vient **après** la cartographie, la mobilité interne et la formation (module 5 bis). Les besoins en agents remontent des structures, sont arbitrés en **Conférence interne**, inscrits au **Catalogue des mesures nouvelles**, puis servis par la **Dotation** ; le **Bilan de satisfaction** mesure l'écart. *Les contractuels sont hors de ce module (décision D-05).*

### 6.1 Besoins en personnel exprimés par les structures

**À quoi ça sert.** Centraliser les besoins en fonctionnaires déclarés par chaque structure pour l'exercice, **à partir de fichiers Excel chargés**. Il n'y a plus d'appel aux structures ni de notion de « réponse » (décision D-10).

**Qui y accède.** La DRH et l'administrateur chargent les fichiers de toutes les structures ; un gestionnaire RH charge celui de sa structure tant que l'exercice est ouvert (à confirmer à l'écran).

**Où.** `GRH` → `I. Gestion des Postes, Effectifs et Compétences` → `Gestion des effectifs` → `Recrutement` (au survol) → `Besoins en personnel exprimés par les structures`.

![Figure 60 — Centralisation des besoins.](captures/60-besoins.jpg)

**Ce que l'écran montre.** Un tableau par **emploi** (avec son grade, ex. « Professeur d'université A7 · 1 structure »), dépliable par structure (Cabinet, Direction générale, programme…), avec le **Total**. Boutons : **Charger un fichier Excel**, **Modèle Excel**, **Exporter le plan**.

**Comment faire.**
1. **Modèle Excel** : télécharger le modèle (colonnes **Structure**, **Emploi**, **Fonctionnaires**, **Motif** ; l'emploi se choisit dans la feuille *Emplois*).
2. Le renseigner, puis **Charger un fichier Excel**. Le chargement est **tout ou rien** : une ligne incorrecte, et rien n'est enregistré, les lignes à corriger sont listées. Chargé de nouveau, le fichier **corrige** les besoins déjà enregistrés pour le même emploi et la même structure. L'exercice est celui de l'année en cours, ouvert automatiquement.
3. **Cliquer sur un nombre** du tableau pour modifier ou supprimer un besoin ; le survoler affiche son motif.

**Refus et cas particuliers.** Emploi hors nomenclature ; structure qui n'est pas la vôtre (pour un gestionnaire RH) ; au moins un fonctionnaire demandé par ligne ; même emploi deux fois pour la même structure dans un fichier. Les besoins d'une structure hors du périmètre du compte ne sont pas visibles.

### 6.2 Conférence interne

**À quoi ça sert.** Arbitrer, emploi par emploi, les besoins exprimés (décision D-07 : l'étape s'appelle « Conférence interne », le droit d'accès garde le nom « Conférence de programmation »).

**Où.** `GRH` → `I. Gestion des Postes, Effectifs et Compétences` → `Gestion des effectifs` → `Recrutement` (au survol) → `Conférence interne`.

![Figure 62 — Besoins retenus en Conférence interne.](captures/62-conference.jpg)

**Ce que l'écran montre.** **Emplois à examiner** : **Emploi**, **Fonctionnaires demandés**, **Décision de la Conférence interne**, **Actions**. Filtre : Toutes les décisions, À examiner, Maintenus, Modifiés. Le lien **Détail des structures pour …** déploie qui a demandé quoi.

**Comment faire.** **Maintenir** retient le nombre demandé ; **Modifier** fixe un nombre différent (la saisie d'un motif est à confirmer). La décision alimente le Catalogue.

### 6.3 Catalogue des mesures nouvelles

**Où.** `GRH` → `I. Gestion des Postes, Effectifs et Compétences` → `Gestion des effectifs` → `Recrutement` (au survol) → `Catalogue des mesures nouvelles`.

![Figure 63 — Catalogue des mesures nouvelles.](captures/63-catalogue.jpg)

**Ce que l'écran montre.** Pour chaque emploi : **Fonctionnaires demandés**, **Retenu en Conférence interne**, **Retenu au Catalogue des mesures nouvelles**, **Actions**. Mêmes filtres de décision qu'en 6.2. **Maintenir** ou **Modifier** fixe le nombre retenu au catalogue.

### 6.4 Dotation

**À quoi ça sert.** Suivre la mise en œuvre : qui est affecté où, qui est mis à disposition, qui est redéployé. Trois onglets avec compteur.

**Où.** `GRH` → `I. Gestion des Postes, Effectifs et Compétences` → `Gestion des effectifs` → `Recrutement` (au survol) → `Dotation`.

![Figure 64 — Suivi des affectations.](captures/64-dotation-affectations.jpg)

**Suivi des affectations.** Tableau **Agent**, **Structure d'affectation**, **Emploi**, **Date d'effet**, **Acte**, **Actions**.

![Figure 67 — Affecter un agent.](captures/67-dotation-affecter.jpg)

**Comment faire.** **Affecter un agent** : **Agent** (obligatoire), **Structure d'affectation** (obligatoire), **Emploi**, **Date d'effet** (obligatoire), **Référence de l'acte**, **Acte** (PDF ou image, 5 Mo), **Observation** ; **Enregistrer**. L'affectation est ajoutée au dossier de l'agent et compte dans le Bilan de satisfaction.

![Figure 65 — Suivi des mises à disposition.](captures/65-dotation-mises-a-disposition.jpg)

**Suivi des mises à disposition.** **Agent**, **Structure d'accueil**, **Période**, **Avis d'accueil**, **Décision de la hiérarchie**, **Suivi DRH**, **Actions**. Filtre d'état : En attente de la hiérarchie, À constater, Constatées, Rejetées. Ces demandes naissent de l'onglet *Mutation* du profil (§2.1) et de *Ma team* (§2.4).

![Figure 66 — Suivi des redéploiements.](captures/66-dotation-redeploiements.jpg)

**Suivi des redéploiements.** **Agent**, **Origine → Destination**, **Motif**, **Déclenché par**, **Suivi**, **Actions**.

### 6.5 Bilan de satisfaction des besoins

**Où.** `GRH` → `I. Gestion des Postes, Effectifs et Compétences` → `Gestion des effectifs` → `Recrutement` (au survol) → `Bilan de satisfaction`.

![Figure 68 — Bilan de satisfaction des besoins.](captures/68-bilan-satisfaction.jpg)

**Ce que l'écran montre.** **Satisfaction par emploi** : **Emploi**, **Demandé**, **Conférence interne**, **Catalogue**, **Affecté**, **Écart**, **Satisfaction** (rapport entre l'affecté et le demandé — formule à confirmer).

---

## Module 7 — Documents publics et communication

### 7.1 Espace communication

**À quoi ça sert.** Publier les notes, circulaires, communiqués et décisions officielles, les relayer dans les structures et savoir qui les a lues.

**Qui y accède.** Tout agent **lit** les publications en vigueur ; la DRH et les comptes habilités sur « Communication » **rédigent**, soumettent au visa et diffusent.

**Où.** `GRH` → `V. Gestion des documents publics et communication`.

![Figure 70 — Espace communication et publications officielles.](captures/70-communication.jpg)

**Ce que l'écran montre.** Le titre « Espace communication et publications officielles », le nombre de publications en vigueur, la liste des publications (titre, nature, urgence, date), puis des files : **Brouillons**, **Visa du DRH**, **Sondage** et **Traçabilité**. Filtres : **Toutes les natures** (Circulaire ministérielle, Note de service, Communiqué général, Décision, Alerte flash) et **Tous les destinataires** (ensemble des agents du portefeuille, cadres dirigeants et hors catégorie, gestionnaires RH des entreprises publiques, une structure du ministère, responsables choisis qui relaient).

![Figure 71 — Rédiger une communication.](captures/71-communication-redaction.jpg)

**Comment faire.**
1. **Rédiger une communication** : **Nature** (Circulaire ministérielle, Note de service, Communiqué général, Décision, Alerte flash, Événement), **Urgence** (Standard, Important, Urgent), **Référence**, **Intitulé**, **Corps du texte**, **Pièce jointe**, **Échéance**.
2. Choisir les **destinataires** : tout le personnel du ministère, *Personnaliser* (des responsables qui relaient), une structure (programme, direction, sous-direction, service), cadres dirigeants et hors catégorie, gestionnaires RH des entreprises publiques.
3. Cocher au besoin **Compter les vues et les lectures des destinataires** (accusés de lecture) ou **Document officiel public, accessible à tous sans restriction**.
4. **Enregistrer en brouillon**, puis **Soumettre au visa du DRH**. Le DRH ouvre la file **Visa du DRH** et fait **Viser et diffuser**.
5. Après diffusion : **Détails** (lecteurs), **Relancer** (les destinataires qui n'ont pas lu — le bouton indique leur nombre), **Rendre public**, **Acte PDF**, **Exporter le rapport**.
6. **Importer** : **Télécharger le modèle** puis **Importer un classeur** pour charger des publications en lot.

**Sondage.** L'onglet **Sondage** et le bouton **Nouveau sondage** permettent de lancer une consultation auprès des agents (contenu détaillé à confirmer).

**Refus et cas particuliers.** Seule la DRH diffuse (à confirmer pour les autres rôles habilités). Une alerte flash est mise en avant sur l'accueil des agents (à confirmer).

---

## Module 8 — Projets et études RH

**À quoi ça sert.** Suivre les projets et études menés par la DRH (ex. recensement des emplois).

**Où.** `GRH` → `VI. Gestion des projets et études RH`.

![Figure 72 — Projets et études RH.](captures/72-projets.jpg)

**Ce que l'écran montre.** La liste des projets et études enregistrés ; elle est vide tant qu'aucun n'a été créé.

![Figure 73 — Nouveau projet ou étude.](captures/73-projet-nouveau.jpg)

**Comment faire.** **Nouveau projet ou étude** : **Intitulé** (ex. « Recensement des emplois »), **Nature** (Projet ou Étude), **Début**, **Échéance**, **Description** ; **Créer**.

**Limite.** La fiche détaillée d'un projet (organes, membres, communications de projet) n'a pas été parcourue : son fonctionnement est **à confirmer**.

---

## Module 9 — Statistiques et tableau de bord du personnel

### 9.1 Tableau de bord du personnel (GRH)

**À quoi ça sert.** Donner à la DRH la vue d'ensemble : actes à viser, sorties de carrière, postes de responsabilité, effectifs par famille d'emploi.

**Où.** `GRH` → `Tableau de bord du personnel`.

![Figure 77 — Tableau de bord du personnel.](captures/77-tableau-de-bord-grh.jpg)

**Ce que l'écran montre.**
- **Actes en attente de votre visa** (tableau avec **Complément** et **Apposer le visa**, export Excel).
- **I. État des sorties de carrière** : projection par année (hommes, femmes, total, dont catégorie A), liste des départs (agent, grade, structure, limite d'âge, date de départ, dossier), filtre de période **Du / Au**.
- **II. Autres états** : agents ayant des postes de responsabilité par structure ; agents du ministère par famille d'emploi, emploi, grade, genre et structure.
- Bouton **Rapport 360**.

### 9.2 Statistiques : états composés

**Où.** `GRH` → `VII. Statistiques`, onglet **États composés**.

![Figure 78 — États composés : l'état du personnel.](captures/78-statistiques-etats.jpg)

**Ce que l'écran montre.** Un **état** (modèle « État du personnel ») : les **indicateurs clés** en haut, puis une suite de **blocs**. Chaque bloc a son titre, un **tableau** à gauche (par exemple **Homme / Femme / Total / Part** pour les effectifs par structure : directions générales sur une ligne, Cabinet détaillé par ses directions, décision D-08), un **graphique** à droite et un « **À retenir** » rédigé automatiquement. L'état modèle compte **18 blocs** : le personnel (structures, programmes, types d'agents, catégories et grades, pyramide des âges, départs à la retraite, familles d'emploi, emplois, statut), la retraite (projection de sortie de carrière pour motif de limite d'âge ; agents admis à faire valoir leur droit à la retraite sur la période) et la vie de carrière (absences et permissions, formations suivies, notations, procédures et sanctions disciplinaires, prestations sociales, dossiers de retraite).

**Comment faire.**
- **Survoler** un chiffre d'un tableau : une bulle liste les **agents concernés** (nom, matricule, grade, direction). **Cliquer** sur le chiffre exporte ces agents, avec leurs informations, dans un classeur Excel.
- **Exporter** (en-tête d'un bloc) : le classeur du bloc, avec une feuille « Agents concernés ».
- **Modifier** un bloc ; **Monter le bloc** / **Descendre le bloc** ; **Dupliquer le bloc** ; **Retirer le bloc** ; **Ajouter un bloc** ; **Rétablir le modèle** (rend aussi les blocs ajoutés depuis l'enregistrement d'un état).
- **Enregistrer** l'état sous un nom ; **Exporter (Excel)** pour tout l'état.

**Cas particuliers.** Les blocs de vie de carrière comptent des **enregistrements** (une absence, une sanction), pas des personnes ; ils ne sont pas filtrés par un clic sur un bloc du personnel. Le titre, la source et le chapeau de l'état ne sont plus affichés.

### 9.3 Statistiques : tableaux croisés dynamiques

**Où.** Onglet **Tableaux croisés**.

![Figure 79 — Tableau croisé dynamique.](captures/79-statistiques-tableau-croise.jpg)

**Comment faire.**
1. **Nouveau tableau** : donner un **Nom du tableau**, choisir la **Source de données** (ex. « Nombre de dossiers agents »).
2. Glisser les **champs** (sexe, type d'agent, grade, catégorie, situation, mode de recrutement, programme, direction générale, direction centrale, direction (Cabinet détaillé), sous-direction, service, famille d'emploi, tranche d'âge, emploi…) dans **Filtres**, **Colonnes**, **Lignes** et **Valeurs**.
3. **Disposition**, **Actualiser**, **Enregistrer**, **Dupliquer**, **Supprimer**, **Exporter (Excel)** ; **Exporter le classeur** pour tous les tableaux.
4. Le **graphique croisé** accompagne le tableau : **Type de graphique** (Barres…), **Couleurs**, **Étiquettes de données**, **Légende**, **Intervertir lignes et colonnes**, **Masquer le graphique**.

**Limites.** Au plus 8 champs et 6 valeurs par tableau ; 20 000 groupes.

![Figure 80 — Tableaux modèles.](captures/80-statistiques-tableaux.jpg)

**Modèles proposés.** Effectif par type d'agent et par sexe ; Pyramide des âges ; Âge moyen par catégorie ; Jours d'absence par nature et par année ; Actes par domaine et par statut. Détail technique : [11-statistiques.md](11-statistiques.md).

---

## Module 10 — Secrétariat

**À quoi ça sert.** Après le dernier visa, imprimer le document, le faire signer, puis verser l'original signé : l'agent est prévenu.

**Qui y accède.** Le compte **Secrétaire** (et tout compte habilité sur « Secrétariat » : la DRH n'a pas ce droit par défaut). **Où.** Menu de l'utilisateur → `Secrétariat`.

![Figure 81 — Secrétariat : demandes validées.](captures/81-secretariat.jpg)

**Ce que l'écran montre.** Cinq rubriques avec compteur : **À imprimer et à signer**, **En circuit**, **Signés**, **Refusées**, **Toutes**, et un champ de recherche (agent, matricule, référence).

![Figure 82 — Imprimer le document.](captures/82-secretariat-impression.jpg)

**Comment faire.**
1. Dans **À imprimer et à signer**, ouvrir la demande, **Imprimer (PDF)**.
2. Faire signer le papier.

![Figure 83 — Joindre le document signé.](captures/83-secretariat-signe.jpg)

3. **Joindre le document signé** : la demande passe dans **Signés** ; l'agent reçoit « Document signé versé… il peut passer prendre l'original ».

**Refus et cas particuliers.** Sans l'habilitation, l'écran affiche « Cette action est hors de votre habilitation ». Le périmètre des demandes visibles dépend du réglage « Données du personnel » du compte.

---

## Module 11 — Administration

Réservé à l'**Administrateur** et aux comptes habilités sur « Paramètres », « Gouvernance » ou les comptes. Accès par la carte « Paramètres » de l'accueil GRH.

### 11.1 Utilisateurs

**Où.** `Paramètres` → `Utilisateurs`.

![Figure 84 — Gestion des utilisateurs.](captures/84-utilisateurs.jpg)

**Ce que l'écran montre.** Les comptes groupés par structure : **Matricule**, **Nom**, **Structure**, **Supérieur**, **Rôle**, **Statut**, **Actions** (Modifier, Supprimer). Filtres : recherche, **Tous les rôles**, **Toutes les structures**, programme.

![Figure 85 — Créer un compte.](captures/85-utilisateur-creation.jpg)

**Comment faire.** **Créer un compte** : **Matricule**, **Courriel**, **Nom**, **Prénoms**, **Structure**, **Rôle** (Premier responsable, Agent, Secrétaire, Gestionnaire RH — point focal), **Données du personnel** (*Sa structure uniquement* / *Tout le personnel du ministère*), **Mot de passe** et confirmation (œil : **Afficher le mot de passe**) ; **Créer le compte**. Le supérieur se déduit de la structure.

### 11.2 Habilitations

**Où.** `Paramètres` → `Habilitations`.

![Figure 86 — Matrice des rôles.](captures/86-habilitations.jpg)

**Ce que l'écran montre.** La matrice **rôle × module** (Pilotage central, Carrières & actes, Action sociale, Formation continue, GPEC, Métier, Gouvernance, Paramètres, Tableau de bord, Mon profil, Accueil, Situation administrative, Absences…). Chaque case vaut **—** (refus), **Lecture**, **Saisie** ou **Validation**.

**Comment faire.** Cliquer une case pour changer le niveau ; **Ajouter un module** (nom) ; **Ajouter un rôle** (nom, description).

![Figure 87 — Audit des habilitations.](captures/87-habilitations-audit.jpg)

**Audit des habilitations.** Propose le **Registre des habilitations** (export légal pour l'inspection générale des services, certificat **PDF**) et un **Verrouillage conservatoire** (gel de toute modification de rôle non validée par double visa DRH / DSI).

### 11.3 Circuits de validation

**Où.** `Paramètres` → `Circuits`.

![Figure 88 — Circuits de validation.](captures/88-circuits.jpg)

**Ce que l'écran montre.** Le **parcours par défaut** (Dépôt de la requête → Avis du chef de service → Contrôle de légalité → Visa DRH → Scan du papier à en-tête), puis trois listes : **Congés**, **Absences**, **Actes demandables**, chacune avec son circuit, ses précisions demandées et les actions **Modifier** / **Retirer**.

**Comment faire.**
- **Nouveau circuit** : **Nom du circuit** puis **Ajouter une étape** (rôle : Chef de service, Sous directeur, Directeur, Directeur général, Ministre) ; flèches **Monter / Descendre l'étape** ; **Enregistrer**.
- **Nouveau congé** / **Nouvelle absence** : **Nom**, rubrique de premier niveau ou sous-rubrique, circuit associé.

![Figure 89 — Nouvel acte demandable.](captures/89-circuit-acte.jpg)

- **Nouvel acte** : **Nom de l'acte**, **Destinataire de l'acte** (l'agent précise à qui l'attestation est destinée), **Conseil pour le justificatif**.

### 11.4 Structures, grades, emplois

**Où.** `Paramètres` → `Structures` (trois onglets).

![Figure 90 — Structures du ministère.](captures/90-structures.jpg)

**Structures.** Arbre **Ministère › direction générale › direction centrale › sous-direction › service**, avec **Quorum**. **Ajouter un programme**, **Ajouter une structure** (**Nom**, **Programme**, **Niveau**, **Rattachement**), **Modifier**, **Supprimer**, **Tout réduire / développer**, **Télécharger le modèle** + **Importer un classeur**.

![Figure 91 — Grades.](captures/91-grades.jpg)

**Grades.** **Code**, **Catégorie** (A conception et direction, B application, C et D exécution), **Définition**, **Grille en vigueur** ; **Ajouter un grade**, import par classeur.

![Figure 92 — Emplois.](captures/92-emplois.jpg)

**Emplois.** **Nom**, **Famille** (Éducation et formation, Scientifique et technique, Administratif et juridique, Gestion économique et financière, Affaires sociales, Production littéraire et artistique), **Grade** ; **Ajouter un emploi**, import par classeur.

### 11.5 Paramètres du ministère

**Où.** `Paramètres`.

![Figure 93 — Paramètres.](captures/93-parametres.jpg)

**Sections.**
- **La ministre** : civilité, nom, matricule, photo (**Enregistrer l'identité**, **Choisir une photo**, **Enregistrer la photo**).
- **Effectif du ministère** : **Télécharger le modèle**, **Importer un classeur**, **Charger l'effectif**.
- **Emplois reconnus par la Fonction publique**.
- **Délais** : **Inactivité avant déconnexion** (15 minutes), **Visa d'un acte (jours)**, **Validation par la hiérarchie (jours)**, **Quorum de présence par défaut (%)** (65 %).
- **Signataire des documents finaux** (matricule du signataire).
- **Couleurs de l'application** (orange, vert).
- **Travail hors ligne** : installation de l'application sur le poste et actions saisies sans réseau, rejouées au retour de la connexion.

### 11.6 Tickets DSI (côté administration)

La liste des tickets déposés par les agents (§1.8) est consultée par la DSI depuis `Tickets DSI`. Le traitement détaillé est **à confirmer**.

---

## 12. Règles à retenir

- **Retraite** : 60 ans jusqu'à A3, 65 ans à partir de A4, départ le 31 décembre.
- **Circuit par défaut** : agent → N+1 → chef de service → visa DRH → secrétariat (impression, signature, versement).
- **Périmètre** : « Sa structure uniquement » ou « Tout le personnel » ; sans droit sur l'agent, la fiche est invisible.
- **Niveaux d'habilitation** : refus < lecture < saisie < validation.
- **Contractuels** hors recrutement programmé.
- **Déconnexion** automatique après 15 minutes d'inactivité (réglable).

## 13. Messages de refus courants

| Message | Cause | Que faire |
| --- | --- | --- |
| « Cette action est hors de votre habilitation. » | Le rôle n'a pas le niveau requis sur le module | Demander l'habilitation à l'administrateur |
| « Hors de votre habilitation » (sur une carte du menu) | Module masqué pour ce rôle | Idem |
| « Âge inconnu » | Date de naissance absente du profil | Compléter le profil |
| Liste vide au Secrétariat | Compte limité à sa structure | Régler « Données du personnel » |

## 14. Limites connues

Pas de paie, pas de signature électronique, pas de dialogue avec la Fonction publique ni la CGRAE (suivi seulement). Pas de verrouillage après échecs de connexion ni de journal d'audit global ([06-securite.md](06-securite.md)). Les points signalés « à confirmer » n'ont pas été vérifiés sur des données réelles.

## 15. Glossaire

- **DRH** : Direction des Ressources Humaines. **DSI** : Direction des Systèmes d'Information. **SD** : sous-direction.
- **N+1** : supérieur hiérarchique direct. **Imputation** : attribution d'un courrier à un ou plusieurs agents ou services.
- **Habilitation** : droit d'un rôle sur un module (refus, lecture, saisie, validation).
- **GPEC** : gestion prévisionnelle des emplois et des compétences ; carte du menu GRH qui va de la cartographie au recrutement. **Cartographie** : liste des postes de travail de chaque structure. **Situation optimale** : écart entre les postes prévus et les agents en place. **Mobilité interne** : mutation ou position administrative qui déplace un agent déjà en place. **Position administrative** : détachement, mise à disposition, disponibilité ou hors-cadre.
- **Conférence interne** : arbitrage des besoins en effectifs. **Catalogue des mesures nouvelles** : liste des emplois retenus.
- **CGRAE** : caisse de retraite des agents de l'État. **Quorum** : taux de présence minimal d'une structure.
