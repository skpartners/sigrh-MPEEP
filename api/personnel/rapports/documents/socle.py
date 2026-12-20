"""Éléments communs aux documents : services, dates, montants, signataire."""



from ..papier import date_longue



DRH = "Direction des ressources humaines"


CARRIERES = "Sous-direction de la gestion des carrières"


SOCIALE = "Sous-direction de l'action sociale"


def _meta_agent(agent, code, titre, sous_titre, mention, suite, detail, badge, gabarit, bandeau) -> dict:
    return {
        "reference": f"{code.upper()}-{agent.matricule}",
        "titre": f"{titre} — {agent.matricule}",
        "sujet": titre,
        "mention": mention,
        "suite": suite,
        "service": DRH,
        "detail": detail,
        "kicker": detail,
        "titre_affiche": titre.upper(),
        "sous_titre": f"{agent.nom_complet} · {agent.matricule}",
        "badge": badge,
        "gabarit": gabarit,
        "bandeau": bandeau,
    }


def _meta_drh(reference, titre, sous_titre, mention, suite, detail="", gabarit="etat", bandeau="") -> dict:
    return {
        "reference": reference,
        "titre": titre,
        "sujet": titre,
        "mention": mention,
        "suite": suite,
        "service": DRH,
        "detail": detail,
        "kicker": DRH,
        "titre_affiche": titre.upper(),
        "sous_titre": sous_titre,
        "badge": "OFFICIEL",
        "gabarit": gabarit,
        "bandeau": bandeau or titre.upper(),
    }


def _pourcent(valeur) -> str:
    return f"{valeur:.1f}".replace(".", ",") + " %"


def _date_locale(quand):
    from django.utils import timezone

    return timezone.localtime(quand).date()


def _signataire():
    from ...discipline import resoudre_signataire

    return resoudre_signataire()


def _jour(quand) -> str:
    if not quand:
        return ""
    return date_longue(quand)


def _iso(valeur) -> str:
    if not valeur:
        return ""
    from datetime import date

    try:
        return date_longue(date.fromisoformat(str(valeur)[:10]))
    except ValueError:
        return str(valeur)


def _fcfa(montant) -> str:
    return f"{int(montant):,}".replace(",", "\u00a0") + "\u00a0FCFA"


def _entier(valeur) -> str:
    return f"{int(valeur):,}".replace(",", "\u00a0")


def _nombre(valeur) -> str:
    if valeur is None or valeur == "":
        return "—"
    return str(valeur)


def _personne(user) -> str:
    if user is None:
        return ""
    return user.get_full_name() or user.username
