"""Mise à jour du profil par l'agent : elle attend la validation d'un agent RH.

Un responsable qui corrige le dossier d'un autre agent l'enregistre directement.
"""

import re
from datetime import date

from django.contrib.auth.models import User
from django.utils import timezone

from .models import Agent, MajProfil, Notification
from .planification import _est_drh, _est_rh

CHAMPS_DATE = {"date_naissance", "date_mariage"}
LIBELLES = {
    "nom": "Nom",
    "prenoms": "Prénoms",
    "nom_jeune_fille": "Nom de jeune fille",
    "sexe": "Sexe",
    "date_naissance": "Date de naissance",
    "lieu_naissance": "Lieu de naissance",
    "statut_matrimonial": "Statut matrimonial",
    "date_mariage": "Date du mariage",
    "adresse_residence": "Adresse de résidence",
    "ville": "Ville / commune",
    "telephone": "Téléphone principal",
    "telephone_secondaire": "Téléphone secondaire",
    "courriel": "Adresse e-mail",
    "contact_urgence_nom": "Personne à contacter",
    "contact_urgence_telephone": "Téléphone de la personne à contacter",
    "conjoint_nom": "Nom du conjoint",
    "conjoint_prenoms": "Prénoms du conjoint",
    "conjoint_telephone": "Téléphone du conjoint",
    "conjoint_courriel": "Adresse e-mail du conjoint",
}


def est_agent_rh(user) -> bool:
    """Personne habilitée à valider les informations qu'un agent saisit dans son espace."""
    profil = getattr(user, "profil", None)
    if profil is None:
        return False
    if profil.administrateur or profil.role in {"DRH", "Gestionnaire RH"} or _est_drh(user) or _est_rh(user):
        return True
    texte = f"{profil.role} {profil.fonction}".lower()
    return "ressource" in texte or re.search(r"\brh\b", texte) is not None


def soumission_agent(user, agent: Agent) -> bool:
    """L'agent met à jour son propre espace, et ce n'est pas lui qui valide les dossiers."""
    return user.username == agent.matricule and not est_agent_rh(user)


def peut_decider(user, agent: Agent) -> bool:
    from .views import _peut_gerer_dossier

    return user.username != agent.matricule and est_agent_rh(user) and _peut_gerer_dossier(user, agent)


def aiguiller(user, agent: Agent, modifies: dict):
    """Enregistre tout de suite, ou dépose la mise à jour pour validation. Retourne (appliqué, message)."""
    if soumission_agent(user, agent):
        _retenir_jeune_fille(agent, modifies)
        return False, deposer(agent, modifies)
    appliquer(agent, modifies)
    return True, ""


def deposer(agent: Agent, modifies: dict) -> str:
    """Remplace la demande en attente par ces écarts. Message d'erreur, ou vide."""
    serie = _serialiser(modifies)
    ecarts = {champ: valeur for champ, valeur in serie.items() if valeur != _actuel(agent, champ)}
    if not ecarts:
        return "Aucune modification à soumettre."
    maintenant = timezone.now()
    en_attente = agent.maj_profil.filter(statut=MajProfil.Statut.EN_ATTENTE).first()
    if en_attente is None:
        MajProfil.objects.create(agent=agent, valeurs=ecarts, depose_le=maintenant)
    else:
        en_attente.valeurs = ecarts
        en_attente.depose_le = maintenant
        en_attente.save(update_fields=["valeurs", "depose_le"])
    _prevenir_rh(agent)
    return ""


def decider(user, agent: Agent, sens: str, motif: str) -> str:
    """Valide ou refuse la mise à jour en attente. Message d'erreur, ou vide."""
    if not peut_decider(user, agent):
        return "Cette mise à jour n'attend pas votre validation."
    maj = agent.maj_profil.filter(statut=MajProfil.Statut.EN_ATTENTE).first()
    if maj is None:
        return "Aucune mise à jour n'est en attente."
    sens = sens.strip().lower()
    if sens not in {"valider", "refuser"}:
        return "Indiquez si vous validez ou si vous refusez."
    motif = " ".join(motif.split())
    if sens == "refuser" and not motif:
        return "Précisez le motif du refus."
    if len(motif) > 600:
        return "Le motif est trop long (600 caractères au plus)."
    if sens == "valider":
        appliquer(agent, _restaurer(maj.valeurs))
        maj.statut = MajProfil.Statut.VALIDEE
    else:
        maj.statut = MajProfil.Statut.REFUSEE
        maj.motif = motif
    maj.decide_le = timezone.now()
    maj.decide_par = user.get_full_name() or user.username
    maj.save(update_fields=["statut", "motif", "decide_le", "decide_par"])
    _prevenir_agent(agent, acceptee=sens == "valider", motif=motif)
    return ""


def appliquer(agent: Agent, modifies: dict) -> None:
    for champ, valeur in modifies.items():
        setattr(agent, champ, valeur)
    if "nom" in modifies or "prenoms" in modifies:
        agent.initiales = "".join(mot[:1] for mot in f"{agent.prenoms} {agent.nom}".split())[:4].upper() or agent.matricule[:4].upper()
        modifies["initiales"] = agent.initiales
    if modifies:
        agent.save(update_fields=list(modifies))


def etat(agent: Agent, user) -> dict | None:
    """Dernière mise à jour encore utile : en attente, ou refusée si rien ne l'a suivie."""
    maj = agent.maj_profil.first()
    if maj is None or maj.statut == MajProfil.Statut.VALIDEE:
        return None
    return {
        "statut": maj.statut,
        "depose_le": maj.depose_le.isoformat(),
        "motif": maj.motif,
        "peut_decider": maj.statut == MajProfil.Statut.EN_ATTENTE and peut_decider(user, agent),
        "champs": [_ligne(agent, champ, valeur) for champ, valeur in maj.valeurs.items()],
    }


def _retenir_jeune_fille(agent: Agent, modifies: dict) -> None:
    """Le nom de jeune fille n'existe que pour une femme mariée."""
    sexe = modifies.get("sexe", agent.sexe)
    statut = modifies.get("statut_matrimonial", agent.statut_matrimonial)
    if not (sexe == "F" and statut == "marie"):
        modifies["nom_jeune_fille"] = ""


def _serialiser(modifies: dict) -> dict:
    sortie = {}
    for champ, valeur in modifies.items():
        if isinstance(valeur, date):
            sortie[champ] = valeur.isoformat()
        else:
            sortie[champ] = "" if valeur is None else str(valeur)
    return sortie


def _restaurer(valeurs: dict) -> dict:
    modifies = {}
    for champ, valeur in valeurs.items():
        modifies[champ] = date.fromisoformat(valeur) if champ in CHAMPS_DATE and valeur else (None if champ in CHAMPS_DATE else valeur)
    return modifies


def _actuel(agent: Agent, champ: str):
    valeur = getattr(agent, champ)
    if isinstance(valeur, date):
        return valeur.isoformat()
    return "" if valeur is None else str(valeur)


def _libelle_valeur(champ: str, valeur: str) -> str:
    if not valeur:
        return "Non renseigné"
    if champ == "sexe":
        return dict(Agent._meta.get_field("sexe").choices).get(valeur, valeur)
    if champ == "statut_matrimonial":
        return dict(Agent._meta.get_field("statut_matrimonial").choices).get(valeur, valeur)
    if champ in CHAMPS_DATE:
        try:
            return date.fromisoformat(valeur).strftime("%d/%m/%Y")
        except ValueError:
            return valeur
    return valeur


def _ligne(agent: Agent, champ: str, valeur: str) -> dict:
    return {
        "champ": champ,
        "libelle": LIBELLES.get(champ, champ),
        "avant": _libelle_valeur(champ, _actuel(agent, champ)),
        "apres": _libelle_valeur(champ, valeur),
    }


def _prevenir_rh(agent: Agent) -> None:
    from .views import _peut_gerer_dossier

    message = f"{agent.nom_complet} a soumis une mise à jour de son profil."
    lien = f"/app/dossiers/{agent.matricule}?onglet=profil"
    for user in User.objects.filter(is_active=True).select_related("profil", "profil__structure"):
        if user.username == agent.matricule or not est_agent_rh(user) or not _peut_gerer_dossier(user, agent):
            continue
        Notification.objects.create(
            destinataire=user, categorie=Notification.Categorie.DOSSIER,
            titre="Profil à valider", message=message[:280], lien=lien, creee_le=timezone.now(),
        )


def _prevenir_agent(agent: Agent, *, acceptee: bool, motif: str) -> None:
    user = User.objects.filter(username=agent.matricule).first()
    if user is None:
        return
    if acceptee:
        titre, message = "Profil validé", "Un agent RH a validé les informations que vous avez soumises. Elles figurent à votre dossier."
    else:
        titre, message = "Profil non validé", f"Un agent RH n'a pas validé vos modifications. Motif : {motif}"
    Notification.objects.create(
        destinataire=user, categorie=Notification.Categorie.DOSSIER,
        titre=titre, message=message[:280], lien=f"/app/dossiers/{agent.matricule}?onglet=profil", creee_le=timezone.now(),
    )
