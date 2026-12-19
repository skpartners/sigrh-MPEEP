"""Journal d'audit : qui a fait quoi, quand, d'où, avec quel résultat.

Une ligne par action sensible, dans le journal dédié `sigrh.audit` (fichier `audit.log`, conservé `SIGRH_AUDIT_JOURS` jours) :
- toute écriture (POST, PUT, PATCH, DELETE) sur les comptes, les habilitations, les paramètres, les mots de passe, les imports ;
- toute connexion, déconnexion et tentative de connexion ;
- tout export ou téléchargement de masse (classeurs, PDF de pilotage, dossiers).
La ligne ne contient jamais le corps de la requête (mots de passe, pièces) : seulement l'auteur, l'action, le chemin et le statut.
Les consultations ordinaires d'un dossier restent dans le journal des consultations de l'application.
"""

import logging
import re

from personnel.authentification import adresse_appelant

journal = logging.getLogger("sigrh.audit")

ECRITURES = {"POST", "PUT", "PATCH", "DELETE"}
# Écritures à tracer. Le reste des écritures (saisie courante) est déjà historisé par les journaux métier.
ECRITURE_SENSIBLE = re.compile(
    r"/api/v1/(auth/|me/mot-de-passe|me/signature|utilisateurs/|circuits/habilitations/|parametres/|.*/import/|"
    r"agents/[^/]+/(photo|piece|profil)|dotation/.*/supprimer)"
)
# Lectures à tracer : exports et téléchargements de masse.
LECTURE_SENSIBLE = re.compile(r"/api/v1/(.*/export(/|$)|.*/rapport/|.*/dossier/$|.*/pdf/$|statistiques/export/)")


class JournalAudit:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        reponse = self.get_response(request)
        chemin = request.path
        if "/api/v1/" not in chemin:
            return reponse
        chemin = chemin[chemin.index("/api/v1/"):]
        ecriture = request.method in ECRITURES and ECRITURE_SENSIBLE.search(chemin)
        lecture = request.method == "GET" and reponse.status_code < 400 and LECTURE_SENSIBLE.search(chemin)
        if ecriture or lecture:
            utilisateur = getattr(request, "user", None)
            auteur = utilisateur.get_username() if utilisateur is not None and utilisateur.is_authenticated else "-"
            journal.info("%s %s %s -> %s | auteur=%s ip=%s", "ECRITURE" if ecriture else "EXPORT", request.method, chemin, reponse.status_code, auteur, adresse_appelant(request))
        return reponse
