# Sécurité — SIGRH

Statut : draft
Version : 0.2
Date : 2026-12-10

Ce document sépare **ce qui est en place** de **ce qui manque**.

## 1. Données sensibles
Dossiers du personnel (état civil, carrière, discipline, santé et social), courriers confidentiels.

## 2. Authentification
- **Mot de passe** : au moins 10 caractères avec majuscule, minuscule et chiffre, sans le matricule, ni courant ni proche du nom.
- **Changement obligatoire** à la connexion si le mot de passe est celui d'origine (`matricule@2026`), trop faible, ou choisi par un administrateur. Le serveur refuse toute autre action tant qu'il n'est pas changé.
- **Essais limités** : 5 échecs par compte ou 50 par adresse bloquent 15 minutes (écran d'administration compris).
- **Jeton** : valable 12 heures (`SIGRH_JETON_HEURES`), renouvelé au changement de mot de passe, supprimé à la déconnexion.
- Déconnexion sur inactivité, plus courte hors ligne.

## 3. Réserves

| Constat | Risque | Proposition |
| --- | --- | --- |
| `matricule@2026` reste devinable jusqu'à la première connexion | Compte pris avant son titulaire | Mot de passe initial aléatoire remis en main propre |
| Le blocage après échecs peut être provoqué par un tiers | Titulaire gêné 15 minutes | Surveiller ; alerte à l'administrateur |
| Pas de second facteur | Mot de passe volé suffisant | Code à usage unique pour les comptes RH et administrateur |
| Le journal couvre les dossiers individuels, pas les listes, exports ni copies relues hors ligne | Lecture non tracée | Étendre aux exports |
| Un lien de fichier reste valable jusqu'à 13 heures | Lien transféré à un tiers | Raccourcir `HEURES` (`personnel/fichiers.py`) |

## 4. Autorisations
Rôle + habilitation par module (refus, lecture, saisie, validation) + **portée sur les données du personnel** (`structure` ou `tous`). Le calcul se fait côté serveur. L'imputation est limitée aux personnes supervisées, sans exception pour l'administrateur. Les dossiers confidentiels ne sont visibles que des personnes concernées.

## 5. Fichiers
10 Mo maximum, extensions pdf/doc/docx/odt/png/jpg/jpeg/webp, analyse ClamAV de tout envoi : 422 si menace, 503 si le démon est arrêté.
Lecture : l'adresse d'un fichier porte une autorisation signée et limitée dans le temps, distribuée par l'API ; sans elle, 404. Seul `ministere/` (logo, photo du ministre) est public.

## 6. Transport
HTTPS via le tunnel. Si `SIGRH_HTTPS` : HSTS, cookies sécurisés, en-tête de proxy SSL. WebSocket : authentification par premier message, fermeture 4401 sinon.

## 7. Poste de l'utilisateur
Mode hors ligne : données chiffrées en AES-GCM, clés non exportables. Le chiffrement protège un disque volé, pas une session ouverte.

## 8. Public
Tickets DSI : limitation par adresse et par heure, honeypot.

## 9. Conformité
Responsable de traitement et déclaration à l'autorité de protection des données : **à désigner et à faire** (D-04).

Durées de conservation — **propositions à faire valider**, aucune suppression automatique n'est en place :

| Donnée | Proposition |
| --- | --- |
| Dossier d'un agent | Carrière, puis durée fixée par les règles d'archivage publiques |
| Journal des consultations | 1 an |
| Échecs de connexion | 1 jour (appliqué) |
| Messagerie, notifications | 2 ans |

Journal des consultations : Paramètres, réservé aux comptes qui peuvent modifier les paramètres.

## 10. Secrets
`DJANGO_SECRET_KEY`, identifiants PostgreSQL et `SIGRH_ADMIN_*` vivent dans `api/.env` (hors dépôt). Ne jamais les copier dans un document.

## 11. Incidents
Procédure **proposée**, à valider ; les noms et numéros restent à inscrire.

1. **Signaler** au responsable désigné et à la DSI, avec l'heure et ce qui a été observé.
2. **Contenir** : suspendre le compte (Utilisateurs) ; au besoin supprimer tous les jetons (`python manage.py shell -c "from rest_framework.authtoken.models import Token; Token.objects.all().delete()"`) ou arrêter le tunnel.
3. **Conserver les preuves** : copie de la base et des journaux avant toute correction.
4. **Mesurer** : journal des consultations, comptes et dossiers touchés.
5. **Corriger et rétablir** : changer les mots de passe et secrets exposés (`DJANGO_SECRET_KEY` invalide aussi les liens de fichiers).
6. **Informer** les personnes concernées et l'autorité de protection des données selon les délais légaux (à confirmer par le juriste).
7. **Tirer les leçons** : compte rendu daté.

## 12. Priorités restantes
1. Mettre en service les sauvegardes ([10-sauvegarde.md](10-sauvegarde.md)). 2. Second facteur pour RH et administrateur. 3. Mot de passe initial aléatoire. 4. Validation des durées de conservation et déclaration.
