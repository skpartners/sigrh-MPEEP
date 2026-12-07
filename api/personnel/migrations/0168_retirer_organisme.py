"""Retire l'organisme : le ministère est l'unique employeur, ses structures portent déjà le rattachement.

Les agents, les comptes, les mouvements stratégiques et les alertes de relève ne portent plus d'organisme ; l'enveloppe
d'action sociale devient unique par exercice ; la table des organismes disparaît.
"""

from django.db import migrations, models


def une_enveloppe_par_exercice(apps, schema_editor):
    """Une seule enveloppe par exercice : celle de la DGPE, que l'écran de l'action sociale lisait, sinon la première."""
    Enveloppe = apps.get_model("personnel", "EnveloppeSociale")
    par_exercice: dict[int, list] = {}
    for enveloppe in Enveloppe.objects.select_related("organisme").order_by("exercice", "id"):
        par_exercice.setdefault(enveloppe.exercice, []).append(enveloppe)
    for enveloppes in par_exercice.values():
        gardee = next((item for item in enveloppes if item.organisme.code == "dgpe"), enveloppes[0])
        for item in enveloppes:
            if item.pk != gardee.pk:
                item.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0167_programmation_sans_contractuels"),
    ]

    operations = [
        migrations.RunPython(une_enveloppe_par_exercice, migrations.RunPython.noop),
        migrations.RemoveConstraint(model_name="enveloppesociale", name="enveloppe_sociale_unique"),
        migrations.RemoveField(model_name="enveloppesociale", name="organisme"),
        migrations.AddConstraint(
            model_name="enveloppesociale",
            constraint=models.UniqueConstraint(fields=("exercice",), name="enveloppe_sociale_unique"),
        ),
        migrations.RemoveField(model_name="mouvementstrategique", name="organisme"),
        migrations.RemoveField(model_name="alertereleve", name="organisme"),
        migrations.RemoveField(model_name="profil", name="organisme"),
        migrations.RemoveField(model_name="agent", name="organisme"),
        migrations.DeleteModel(name="Organisme"),
        # Régularise l'écart des choix de PrestationSociale.etat, resté sans migration : sans effet sur la base.
        migrations.AlterField(
            model_name="prestationsociale",
            name="etat",
            field=models.CharField(
                blank=True,
                choices=[
                    ("commission", "Avis de la commission attendu"),
                    ("conforme", "Conforme pour validation"),
                    ("reserve", "Pièces manquantes"),
                    ("mandatee", "Mandatée"),
                ],
                max_length=20,
            ),
        ),
    ]
