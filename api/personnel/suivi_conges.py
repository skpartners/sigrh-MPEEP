"""Registre de suivi des congés pour la GRH : tout ce que les agents ont déposé, avec le circuit de chaque dépôt.

Deux sources : les demandes de congé de l'agent (circuit de visas) et les dates de son calendrier annuel
(agent, hiérarchie, calendrier validé).
"""

import re
import unicodedata
from datetime import timedelta

from .models import Agent, Demande, PlanConge
from .present import agent_brief

LIMITE = 300
# En deçà de ce nombre de jours, une étape n'est pas un goulot d'étranglement.
SEUIL_GOULOT = 3
ETAPES_PLAN = [
    (PlanConge.Palier.AGENT, "Choix de l'agent"),
    (PlanConge.Palier.HIERARCHIE, "Avis du supérieur"),
    (PlanConge.Palier.RH, "Équipe RH"),
    (PlanConge.Palier.DRH, "Validation finale"),
    (PlanConge.Palier.PUBLIE, "Calendrier validé"),
]


def _normaliser(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if unicodedata.category(c) != "Mn")


def _etape(etape: str) -> int:
    trouve = re.search(r"\d+", _normaliser(etape))
    return int(trouve.group(0)) if trouve else 1


def _clos(etape: str) -> bool:
    texte = _normaliser(etape)
    return "etape 5" in texte or "notifie" in texte or "clotur" in texte


def _agent(agent: Agent) -> dict:
    return {**agent_brief(agent), "fonction": agent.fonction}


def _ligne_demande(demande: Demande, portee=None) -> dict:
    from .demande_acte import chaine_affichee

    # La chaîne de validation : les personnes concernées, nommées, sans les étapes passées.
    visas = [
        {
            "ordre": visa.ordre, "instance": visa.instance, "titulaire": titulaire, "fonction": visa.fonction, "avis": visa.avis,
            "commentaire": visa.commentaire, "date": visa.date.isoformat() if visa.date else None,
            "signature_url": visa.signature.url if visa.signature else "",
        }
        for visa, titulaire in chaine_affichee(demande, portee)
    ]
    clos = _clos(demande.etape)
    refuse = any("refus" in visa["avis"].lower() for visa in visas)
    return {
        "source": "demande",
        "reference": demande.reference,
        "agent": _agent(demande.agent),
        "structure": demande.agent.structure,
        "intitule": demande.nature,
        "debut": demande.debut.isoformat() if demande.debut else "",
        # `fin` est le jour de reprise : le dernier jour de congé est la veille.
        "fin": (demande.fin - timedelta(days=1)).isoformat() if demande.fin else "",
        "depose_le": demande.depose_le.isoformat(),
        "etape": demande.etape,
        "responsable": demande.responsable,
        "clos": clos,
        "refuse": refuse,
        "ordre_actuel": None if clos else _etape(demande.etape),
        "visas": visas,
    }


def _ligne_plan(plan: PlanConge, agents: dict[str, Agent]) -> dict:
    agent = agents.get(plan.agent.username)
    # L'étape du sous-directeur du personnel n'existe que tant que le DRH n'est pas nommé : elle s'ajoute quand le plan y passe.
    etapes = list(ETAPES_PLAN)
    if plan.palier == PlanConge.Palier.SD:
        etapes.insert([code for code, _libelle in etapes].index(PlanConge.Palier.DRH), (PlanConge.Palier.SD, "Sous-directeur du personnel"))
    ordres = [code for code, _libelle in etapes]
    courant = ordres.index(plan.palier) if plan.palier in ordres else 0
    publie = plan.palier == PlanConge.Palier.PUBLIE
    visas = []
    for rang, (_code, libelle) in enumerate(etapes):
        fait = publie or rang < courant
        visas.append({
            "ordre": rang + 1, "instance": libelle, "titulaire": plan.chez.get_full_name() if rang == courant and not publie and plan.chez_id else "",
            "fonction": "", "avis": "Validé" if fait else ("À traiter" if rang == courant else "En attente"), "commentaire": "",
            "date": None, "signature_url": "", "etat": "ok" if fait else "attente",
        })
    periodes = f"du {plan.debut:%d/%m/%Y} au {plan.fin:%d/%m/%Y}" + (f" et du {plan.debut2:%d/%m/%Y} au {plan.fin2:%d/%m/%Y}" if plan.debut2 and plan.fin2 else "")
    return {
        "source": "plan",
        "reference": f"PLAN-{plan.exercice}-{plan.id}",
        "agent": _agent(agent) if agent else None,
        "structure": agent.structure if agent else "",
        "intitule": f"Congés annuels {plan.exercice} {periodes}",
        "debut": plan.debut.isoformat(),
        "fin": (plan.fin2 or plan.fin).isoformat(),
        "depose_le": plan.creee_le.date().isoformat() if hasattr(plan, "creee_le") and plan.creee_le else plan.debut.isoformat(),
        "etape": dict(etapes)[etapes[courant][0]],
        "responsable": plan.chez.get_full_name() if plan.chez_id else "",
        "clos": publie,
        "refuse": False,
        "ordre_actuel": None if publie else courant + 1,
        "visas": visas,
    }


def suivi(visibles: set[str] | None) -> list[dict]:
    """Les dépôts de congé des agents du périmètre, les plus récents d'abord."""
    demandes = Demande.objects.filter(categorie="conge").select_related("agent").prefetch_related("visas").order_by("-depose_le", "-id")
    if visibles is not None:
        demandes = demandes.filter(agent__matricule__in=visibles)
    from .demande_acte import PorteeValideurs

    portee = PorteeValideurs()  # les valideurs et leurs périmètres, lus une fois pour toute la liste
    lignes = [_ligne_demande(item, portee) for item in demandes[:LIMITE]]
    plans = PlanConge.objects.select_related("agent", "chez").order_by("-exercice", "-id")
    if visibles is not None:
        plans = plans.filter(agent__username__in=visibles)
    plans = list(plans[:LIMITE])
    agents = {agent.matricule: agent for agent in Agent.objects.filter(matricule__in={plan.agent.username for plan in plans})}
    lignes += [_ligne_plan(plan, agents) for plan in plans if plan.agent.username in agents]
    return sorted(lignes, key=lambda ligne: ligne["depose_le"], reverse=True)


def _jours(debut, fin) -> int:
    return max(0, (fin - debut).days)


def delais(visibles: set[str] | None) -> dict:
    """Temps passé à chaque étape du circuit des congés, pour repérer où les demandes s'accumulent (le goulot).

    Une étape traitée compte les jours écoulés depuis la précédente (les dates n'ont pas d'heure) ; une étape en attente, les jours
    écoulés depuis la dernière étape datée. Les demandes refusées ne comptent plus d'attente : elles sont closes.
    """
    from django.utils import timezone

    aujourd_hui = timezone.localdate()
    demandes = Demande.objects.filter(categorie="conge").prefetch_related("visas").order_by("-depose_le", "-id")
    if visibles is not None:
        demandes = demandes.filter(agent__matricule__in=visibles)
    etapes: dict[str, dict] = {}

    def fiche(visa) -> dict:
        return etapes.setdefault(visa.instance, {"etape": visa.instance, "ordre": visa.ordre, "acteur": visa.fonction, "traitees": [], "attentes": []})

    for demande in demandes[:1000]:
        visas = list(demande.visas.all())
        refusee = any(visa.avis in ("Refusée", "Sans suite") for visa in visas)
        derniere = None
        for rang, visa in enumerate(visas):
            if visa.avis in ("Sans suite", "Sans objet"):
                continue
            if visa.avis == "En attente":
                if derniere is not None and not refusee:
                    fiche(visa)["attentes"].append(_jours(derniere, aujourd_hui))
                break
            if visa.date is None:
                continue
            if rang > 0 and derniere is not None:
                fiche(visa)["traitees"].append(_jours(derniere, visa.date))
            derniere = visa.date

    lignes = []
    for fiche_etape in sorted(etapes.values(), key=lambda item: item["ordre"]):
        traitees, attentes = fiche_etape["traitees"], fiche_etape["attentes"]
        toutes = traitees + attentes
        lignes.append(
            {
                "etape": fiche_etape["etape"],
                "acteur": fiche_etape["acteur"],
                "traitees": len(traitees),
                "moyen": round(sum(traitees) / len(traitees), 1) if traitees else None,
                "maximum": max(traitees) if traitees else None,
                "en_attente": len(attentes),
                "attente_max": max(attentes) if attentes else None,
                "_charge": sum(toutes) / len(toutes) if toutes else 0,
            }
        )
    pire = max(lignes, key=lambda ligne: ligne["_charge"], default=None)
    goulot = pire["etape"] if pire and pire["_charge"] >= SEUIL_GOULOT else ""
    for ligne in lignes:
        ligne.pop("_charge")
    return {"etapes": lignes, "goulot": goulot}
