# AppFlow — SIGRH

Statut : draft
Version : 0.2
Date : 2026-12-16

Parcours numérotés AF-xx. Chaque parcours : acteur, déroulé, erreurs.

## AF-01 Connexion
1. L'utilisateur saisit matricule et mot de passe (premier mot de passe : `matricule@2026` après import, à changer).
2. L'API renvoie un jeton ; le front l'envoie dans l'en-tête.
3. Après N minutes d'inactivité (défaut 15, `ParametresMinistere.inactivite_minutes`), déconnexion.
Erreurs : identifiants faux → message générique. **Aucun verrouillage** (D-02).

## AF-02 Demande de congé
1. L'agent dépose (dates, motif).
2. Visa du N+1.
3. Circuit : chef de service → (sous-direction) → DRH.
4. Secrétariat : impression, signature physique, versement.
5. L'agent est notifié (temps réel).
Rejet à tout visa : motivé, la demande revient à l'agent.

## AF-03 Planning des congés
Paliers : agent → hiérarchie → RH → DRH → publié.

## AF-04 Dossier en cours (courrier)
1. Le secrétaire enregistre le courrier.
2. Imputation à des personnes supervisées (responsable de suivi, responsable d'exécution).
3. Suivi : statuts, délais, urgence.
4. Historique tenu par dossier (JournalDossier).
5. Clôture.
Confidentiel : visible des seules personnes concernées ; sinon visible aussi de la DRH et de la sous-direction du personnel.

## AF-05 Fin de carrière
1. La liste des 5 prochaines années se calcule depuis la date de naissance et le grade.
2. Un dossier de retraite est ouvert, avec statuts successifs : agent notifié, dossiers reçus, transmis à la Fonction publique, transmis à la CGRAE.
3. Un report par décret est saisi.

## AF-06 Distinction
1. Choisir le type (ordre du mérite ou prix d'excellence).
2. Choisir l'agent, le grade (pour l'ordre du mérite), l'année, le détail.
3. Le titre est composé automatiquement.

## AF-07 GPEC et recrutement
1. **Cartographie** : le gestionnaire saisit ou charge (Excel) les postes de chaque structure.
2. **Situation optimale** : le système rapproche les postes des agents en place ; les écarts s'affichent par structure et emploi.
3. Pour chaque écart : **mobilité interne** (la DRH demande une mutation ou met un agent en position) ou **formation**.
4. **Recrutement** : besoins en personnel chargés par fichier Excel → Conférence interne → Mesures nouvelles → Dotation → Bilan de satisfaction.
Erreurs : fichier Excel à une ligne incorrecte → rien n'est enregistré, les lignes à corriger sont listées ; matricule ou emploi inconnu ; mutation déjà en cours pour l'agent.

## AF-08 Statistiques
Choisir lignes/colonnes/valeurs → filtrer (filtrage croisé) → enregistrer l'état → exporter. Dans un état composé : survoler un chiffre pour voir les agents concernés, cliquer pour les exporter en Excel.

## AF-09 Hors ligne
1. Pas de réseau : l'action est mise en file.
2. Retour du réseau : rejeu avec `Idempotency-Key` et `X-Saisi-Le`.
Échec définitif : l'action reste visible dans la file.

## AF-10 Ticket DSI
Formulaire public, limité par adresse et par heure, champ piège (honeypot).

## Matrice des droits (extrait)

| Action | Agent | Chef | DRH | Admin |
| --- | --- | --- | --- | --- |
| Voir son dossier | oui | oui | oui | oui |
| Voir le personnel de sa structure | non | oui | oui | oui |
| Voir tout le personnel | non | selon réglage | selon réglage | oui |
| Viser une demande | non | oui | oui | oui |
| Gérer comptes et circuits | non | non | oui | oui |

La valeur exacte dépend de l'habilitation du module et du réglage « Données du personnel » (à confirmer par compte).

## États principaux
- Demande : brouillon → déposée → visée (n fois) → validée | rejetée → imprimée → versée.
- Dossier en cours : en cours → traité → clos.
- Dossier de retraite : prévu → agent notifié → dossiers reçus → fonction publique → CGRAE (à confirmer l'ordre exact).

## Notifications
Temps réel (WebSocket) : nouvelle imputation, visa demandé, décision rendue, message.
