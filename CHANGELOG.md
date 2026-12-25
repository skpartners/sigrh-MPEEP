# Journal des modifications

Format : [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/). Numérotation [SemVer](https://semver.org/lang/fr/) :
`MAJEUR.MINEUR.CORRECTIF`. Le numéro vit dans `api/pyproject.toml` et `client/package.json` (un test vérifie qu'ils concordent) ;
l'API le déclare sur `/api/v1/health/` et le pied de page l'affiche. Chaque livraison est étiquetée `vX.Y.Z` dans Git.

## [Non publié]

### Modifié
- Premier chargement du front : 156 Ko compressés au lieu de 717 Ko (écrans chargés à la demande, graphiques à part).
- Téléphone : barre de modules en bas, pied de page retiré (mentions légales dans le menu du compte), titre compact, filtres sur une rangée.
- Tablette : pied de page sur une seule ligne (libellés courts), filtres sur une rangée qui défile et recherche pleine largeur, bouton rond de messagerie masqué sous 1280 px (il recouvrait les champs), onglets de modules de 44 px, bouton pour déplier la barre latérale au toucher (sans survol, ses libellés restaient invisibles).
- Commande einitialiser_mots_de_passe : remet matricule@2026 à tous les comptes sauf l'administrateur, avec changement exigé à la connexion (aperçu par défaut, `--appliquer` pour écrire).
- Reprise des mouvements d'e-Audit : rideau animé et notes de cloche à la connexion (« Bienvenue, prénom ») et à la déconnexion (`ui/RideauSession.tsx`, `ui/SonSession.ts`, son synthétisé sans fichier) ; tampon de visa à l'encre au centre de l'écran à chaque validation formelle (visa du DRH, acte validé, autorisation d'absence, planification des congés, profil agent ; `ui/Tampon.ts`, option `tampon` de `useAction`) ; signature manuscrite identique à celle d'e-Audit (dessin lissé selon la vitesse, plume et encre au choix, annuler, plein écran pour signer au doigt, photo nettoyée automatiquement, aperçu au bas d'un acte, tracé qui s'écrit à l'enregistrement) avec retrait de la signature (`DELETE /api/v1/me/signature/`).
- Chargement direct de la base du personnel de l'administration (Paramètres › Effectif du ministère, `personnel/import_base.py`) : le classeur tel quel, sans modèle à remplir. Les colonnes sont reconnues (mémoire des chargements précédents, puis ressemblance des en-têtes) et corrigeables par liste déroulante sous chaque en-tête observé ; le choix est mémorisé (`CorrespondanceColonne`). Constat avant chargement : matricules absents ou en double, sexes illisibles, dates illisibles ou invraisemblables, lieux numériques, noms « née », homonymes, structures et emplois absents des paramètres, valeurs de remplissage (NULL, NON DEFINI…), puis aperçu normalisé. Les lignes bloquantes sont écartées et listées, les autres chargées avec leur compte (matricule@2026) ; un agent déjà connu est mis à jour sans qu'une cellule vide n'efface rien. L'ancien modèle reste disponible, replié.
- Normalisation imposée à l'enregistrement (`personnel/normes.py`) : emplois, fonctions, situations et libellés en casse de phrase (sigles conservés), lieux en casse de titre, sexe en H/F, téléphones par paires, courriels en minuscules, codes (grade, catégorie, pièce d'identité) en majuscules, pour l'agent, ses enfants, les prestataires, les référentiels et les comptes. Commande `normaliser_donnees` pour reprendre l'existant (aperçu par défaut, `--appliquer` pour écrire).
- Commande `reinitialiser_mots_de_passe` : remet `matricule@2026` à tous les comptes sauf l'administrateur (ou à un seul avec `--matricule`), changement exigé à la connexion ; aperçu par défaut, `--appliquer` pour écrire.
- Paramètres : retiré du menu du profil, il a sa carte sur l'accueil GRH (8 cartes, nombre pair).
- Menu GRH, domaine « Gestion des Postes, Effectifs et Compétences » : deux rubriques, **Cartographie** et **Gestion des effectifs** (Mobilité interne, Formation, Recrutement). Formation et Recrutement s'ouvrent au survol dans une fenêtre à droite du menu (clavier : Entrée ou flèche droite ; toucher : un appui ; petit écran : liste dépliée). « Mutations et positions » devient « Mobilité interne » dans le menu.
- Menu GRH : « GPEC » est écrit en toutes lettres (« Gestion des Postes, Effectifs et Compétences ») et « Gestion » précède les domaines IV, V et VI (politiques de motivation du personnel, documents publics et communication, projets et études RH) ; Statistiques ne change pas. Les noms des droits d'accès ne changent pas. Guide d'utilisation et contexte mis à jour.
- Les rangées d'onglets qui ne tiennent pas sur une ligne (par exemple les neuf onglets du profil agent) passent désormais derrière un bouton « … » sur ordinateur aussi, au lieu de revenir à la ligne ; le bouton suit la rangée quand la page finit de charger. L'onglet suivant occupe la place restante, tronqué avec un fondu, avant le bouton « … » (sans fond gris).
- Organisation du code : quatre écrans de plus de 1 000 lignes du front (dossiers en cours, aide, profil de l'agent, tableau croisé) découpés en composants voisins, sans changement d'affichage.
- Organisation du code : les doublons stricts `_texte`, `_date` et `_notifier` sont remplacés par `tronquer`, `date_stricte` et `notifier` (`api/personnel/outils.py`).
- Organisation du code : `rapports/documents.py`, `formation.py` et `statistiques_dynamiques.py` deviennent des paquets par domaine, sans changement de comportement.
- Organisation du code : `api/personnel/models.py` devient le paquet `api/personnel/models/` (11 modules par domaine), sans migration ni changement de comportement.
- Organisation du code : `api/personnel/views.py` devient le paquet `api/personnel/views/`, réparti par domaine (aucun changement de comportement ; les noms restent importables depuis `personnel.views`).
- Sécurité : la garde des habilitations visait un ancien chemin (`carrieres/types-fin-carriere/`) : les motifs, distinctions, actions et dossiers de fin de carrière pouvaient être créés, modifiés et supprimés par tout compte connecté. Elle vise maintenant `carrieres/fin-de-carriere/`. La publication en bloc des avis de mutation est réservée à la situation administrative, et l'état PDF des congés du ministère à la DRH et à l'équipe RH. Un test parcourt toutes les routes avec un simple agent pour que cela ne se reproduise pas.
- Les tests refusent de démarrer avec la configuration de production ; procédure de recette et scénario sur appareils dans `docs/sigrh/14-recette.md`.
- Date du jour : le code et les tests lisaient `date.today()` (heure du serveur Windows) alors que l'application travaille en `Africa/Abidjan` ; entre minuit et 1 h, sur un serveur en heure de Paris, les deux n'étaient pas d'accord sur le jour (échéances, congés, campagnes). Tout passe par `timezone.localdate()`. Un test de congé dépendait aussi du jour de la semaine ; il part maintenant d'un lundi.
- Test de contrat entre l'API et le front : les types TypeScript des lectures à adresse fixe sont extraits (`npm run contrats`) et comparés aux réponses réelles de l'API (champs obligatoires et natures). Un champ renommé ou retiré d'un côté fait échouer le test ; le champ mort `indicateur` des piliers de l'accueil est retiré.
- Références séquentielles (tickets, dossiers en cours, communications, discipline, dotation, inscriptions) : numéro suivant calculé sur le plus grand déjà attribué, avec verrou en base ; deux requêtes simultanées ne se heurtent plus, et une ligne supprimée ne fait plus réattribuer un numéro.
- Documentation : README réécrit (production, développement, fonctionnement), sans mot de passe de démonstration ; la clé secrète et son effet sur les QR codes imprimés sont documentés (guide d'installation, `.env.example`).
- Sécurité : l'en-tête Permissions-Policy n'annonce plus `interest-cohort` (fonction abandonnée par les navigateurs, d'où l'erreur dans la console). Le script de mesure d'audience que Cloudflare ajoute de lui-même reste bloqué par la politique de contenu, volontairement : il se désactive dans Cloudflare (Web Analytics).
- Téléphone et tablette : les onglets et filtres qui ne tiennent pas sur une ligne passent derrière un bouton « … » qui ouvre la liste des autres (l'onglet actif reste visible) ; remplace la rangée qui défilait. Écrans tactiles : champs de saisie à 16 px (Safari ne zoome plus la page au toucher), contrôles du survol (messagerie, poignée des champs) visibles sans survol. Les boutons pleine largeur gardent leur libellé.
- Téléphone : la barre ne montre que les modules auxquels le compte a droit ; au-delà de cinq entrées, les derniers passent derrière « Plus » (feuille au-dessus de la barre).
- Téléphone : les boutons d'action (icône + libellé court) ne montrent que l'icône ; le libellé reste leur nom accessible. Tableaux, fenêtres, onglets et validations de formulaire gardent leur texte.
- Icônes : 33 icônes manquaient dans la table (un cercle s'affichait à la place : calendrier, liste, micro, QR code, organigramme, etc.). Un test du front et un test du serveur échouent désormais si un nom d'icône est inconnu ; en développement, un avertissement s'affiche dans la console.
- Page de connexion : défile normalement au lieu de rétrécir sur les petits écrans.
- Lignes et cartes « Modifier … » utilisables au clavier ; garde d'erreurs d'affichage (global et par page).

### Corrigé
- Statistiques : l'état des retraités (source « dossier de retraite ») provoquait une erreur 500 sur le calcul de l'année de départ.

## [0.2.0] - 2026-12-19

Audit du 19 décembre 2026 (`docs/AUDIT-2026-12-19.md`), lots 1 à 5.

### Ajouté
- Logotype officiel du ministère : connexion, barre du haut (armoiries seules sur petit écran), accueil, pages publiques et
  en-tête des exports Excel ; remplaçable dans Paramètres (migration 0204).
- Santé détaillée `/api/v1/health/detail/` (base, cache, antivirus, worker, disque, dernière sauvegarde).
- Journal d'audit `audit.log` (actions sensibles et exports, conservé 365 jours) et configuration `LOGGING` avec rotation.
- L'API répond 503 tant qu'une migration est en attente, au lieu d'erreurs 500 muettes.
- Script de déploiement `make deploiement` : sauvegarde, migrations, build, redémarrage et contrôle des trois services.
- Intégration continue (ruff, tests, pip-audit, tsc, eslint, vitest, build), Dependabot, ruff et eslint configurés.
- Plafonds de débit par utilisateur et par route lourde ; file de tâches bornée côté worker.
- En-têtes de sécurité (CSP, Permissions-Policy, Referrer-Policy).

### Modifié
- « SIGRH-PORTEFEUILLE » devient « SIGRH ». Accueil : fonction de la ministre sous son portrait, mentions fictives retirées.
- Textes de connexion en couleur sombre lisible.
- Dépendances mises à jour (Django 5.2.20, Django REST framework 3.18.3, Pillow 13).
- Python 3.12 au minimum.

### Sécurité
- Refus de démarrer en production avec une clé secrète absente ou publique ; administration Django fermée par défaut.
- Lecture XML des imports protégée contre les entités externes.

### Supprimé
- Code mort (écran Carrières, génération d'actes obsolète, composants inutilisés) ; dossiers d'outils de développement du dépôt.

## [0.1.0]
Version de travail initiale, avant l'audit.
