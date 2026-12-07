"""Fusionne une structure en double dans celle que l'on garde (la deuxième est ensuite supprimée).

    python manage.py fusionner_structures --garder daf --retirer daaf             # aperçu : rien n'est écrit
    python manage.py fusionner_structures --garder daf --retirer daaf --appliquer

Ce que la fusion déplace vers la structure gardée :
- les structures rattachées à la structure retirée (sous-directions, services…) ;
- tout ce qui pointe vers elle : profils et intérimaires, besoins, dotation, mouvements, mutations, redéploiements, alertes ;
- les libellés de rattachement qui portent son nom (service, sous-direction, direction, structure des agents et des avancements),
  réécrits au nom de la structure gardée : c'est par ce nom que les agents se rattachent à l'organigramme.

La commande refuse de poursuivre si les deux structures ont exprimé un besoin pour le même emploi et le même appel.
Avec `--meme-nom`, elle refuse aussi si les deux noms, une fois corrigés, ne sont pas les mêmes : garde-fou pour fusionner
des doublons d'orthographe (« Hydrocabure » / « Hydrocarbure ») sur une base dont on n'a pas relu les codes.
Rejouée une fois la fusion faite, elle ne change plus rien. Sauvegardez la base avant `--appliquer`.
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from personnel.models import EntiteTutelle, FicheBesoin
from personnel.normalisation import cle_structure
from personnel.rattachement import champs_texte, structures_sous


class Command(BaseCommand):
    help = "Fusionne une structure en double dans celle que l'on garde (aperçu par défaut)."

    def add_arguments(self, parser):
        parser.add_argument("--garder", required=True, help="Code de la structure conservée (ex. daf).")
        parser.add_argument("--retirer", required=True, help="Code de la structure fusionnée puis supprimée (ex. daaf).")
        parser.add_argument("--appliquer", action="store_true", help="Écrit les changements en base (sans cette option : aperçu).")
        parser.add_argument("--meme-nom", action="store_true", help="Refuse si les deux noms, une fois corrigés, diffèrent (doublons d'orthographe).")

    def handle(self, *args, garder, retirer, appliquer=False, meme_nom=False, **options):
        if garder == retirer:
            raise CommandError("Les deux codes sont identiques : il faut une structure à garder et une autre à retirer.")
        gardee = EntiteTutelle.objects.filter(code=garder).first()
        retiree = EntiteTutelle.objects.filter(code=retirer).first()
        if gardee is None:
            raise CommandError(f"Aucune structure de code « {garder} ».")
        if retiree is None:
            self.stdout.write(f"Aucune structure de code « {retirer} » : la fusion est déjà faite, rien à changer.")
            return
        if meme_nom and cle_structure(gardee.nom) != cle_structure(retiree.nom):
            raise CommandError(
                f"« {gardee.nom} » ({gardee.code}) et « {retiree.nom} » ({retiree.code}) n'ont pas le même nom : "
                "ce ne sont pas des doublons d'orthographe, rien n'est fusionné."
            )
        if "ministere" in (gardee.niveau, retiree.niveau):
            raise CommandError("Le ministère ne se fusionne pas.")
        if gardee.pk in structures_sous([retiree]):
            raise CommandError(f"« {gardee.nom} » est contenue dans « {retiree.nom} » : la fusion la supprimerait avec elle.")

        enfants = list(EntiteTutelle.objects.filter(parent=retiree).order_by("niveau", "nom"))
        # Les structures déplacées deviennent les sœurs de celles que la structure gardée a déjà : un même nom ne doit pas s'y retrouver deux fois.
        deja_la = {cle_structure(enfant.nom): enfant for enfant in EntiteTutelle.objects.filter(parent=gardee)}
        jumelles = [(enfant, deja_la[cle_structure(enfant.nom)]) for enfant in enfants if cle_structure(enfant.nom) in deja_la]
        if jumelles:
            raise CommandError(
                f"Sous « {gardee.nom} », ces structures existeraient en double après la fusion : "
                + " ; ".join(f"« {a.nom} » ({a.code}) sous « {retiree.nom} » et ({b.code}) sous « {gardee.nom} »" for a, b in jumelles)
                + ". Fusionnez d'abord chaque paire (--garder le code gardé --retirer le code à retirer), puis relancez cette fusion."
            )
        liens = []
        for relation in EntiteTutelle._meta.related_objects:
            if relation.related_model is EntiteTutelle:
                continue  # le rattachement : les structures filles, ci-dessus
            if not relation.one_to_many:
                raise CommandError(f"La relation {relation.related_model.__name__}.{relation.name} n'est pas prévue par la fusion.")
            nombre = relation.related_model.objects.filter(**{relation.field.name: retiree}).count()
            if nombre:
                liens.append((relation.related_model, relation.field.name, nombre))
        textes = []
        for modele, champ in champs_texte():
            nombre = modele.objects.filter(**{f"{champ}__iexact": retiree.nom}).count()
            if nombre:
                textes.append((modele, champ, nombre))

        # Un même emploi ne se demande qu'une fois par structure et par appel : la fusion ne doit pas créer de doublon de besoin.
        deja = set(FicheBesoin.objects.filter(entite=gardee).values_list("campagne_id", "emploi_id"))
        conflits = [fiche.reference for fiche in FicheBesoin.objects.filter(entite=retiree) if (fiche.campagne_id, fiche.emploi_id) in deja]
        if conflits:
            raise CommandError(
                f"Besoins déjà exprimés par « {gardee.nom} » pour le même emploi et le même appel : {', '.join(conflits)}. "
                "Retirez l'un des deux dans Expression des besoins, puis relancez la commande."
            )

        self.stdout.write(f"Fusion de « {retiree.nom} » ({retiree.code}) dans « {gardee.nom} » ({gardee.code}) :")
        self.stdout.write(f"  structures rattachées déplacées : {len(enfants)}" + (f" ({', '.join(e.nom for e in enfants)})" if enfants else ""))
        self.stdout.write("  références redirigées : " + (", ".join(f"{m.__name__}.{c} ×{n}" for m, c, n in liens) or "aucune"))
        self.stdout.write("  libellés de rattachement réécrits : " + (", ".join(f"{m.__name__}.{c} ×{n}" for m, c, n in textes) or "aucun"))
        self.stdout.write(f"  « {retiree.nom} » supprimée.")

        if not appliquer:
            self.stdout.write("Aperçu : rien n'est écrit. Sauvegardez la base, puis relancez avec --appliquer.")
            return
        with transaction.atomic():
            EntiteTutelle.objects.filter(parent=retiree).update(parent=gardee)
            for modele, champ, _ in liens:
                modele.objects.filter(**{champ: retiree}).update(**{champ: gardee})
            for modele, champ, _ in textes:
                modele.objects.filter(**{f"{champ}__iexact": retiree.nom}).update(**{champ: gardee.nom})
            retiree.delete()
        self.stdout.write(self.style.SUCCESS("Fusion faite."))
