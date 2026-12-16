from django.db import migrations, models


def exercice_depuis_campagne(apps, schema_editor):
    PlanConge = apps.get_model("personnel", "PlanConge")
    for plan in PlanConge.objects.select_related("campagne"):
        plan.exercice = plan.campagne.exercice
        plan.save(update_fields=["exercice"])


class Migration(migrations.Migration):
    """Plus de campagne : le calendrier de congés reste ouvert chez l'agent, chaque plan porte son exercice."""

    dependencies = [("personnel", "0183_distinction_annee")]

    operations = [
        migrations.AddField(
            model_name="planconge",
            name="exercice",
            field=models.PositiveSmallIntegerField(null=True),
        ),
        migrations.RunPython(exercice_depuis_campagne, migrations.RunPython.noop),
        migrations.RemoveConstraint(model_name="planconge", name="plan_conge_agent_unique"),
        migrations.RemoveField(model_name="planconge", name="campagne"),
        migrations.RemoveField(model_name="planconge", name="echeance"),
        migrations.AlterField(
            model_name="planconge",
            name="exercice",
            field=models.PositiveSmallIntegerField(),
        ),
        migrations.AddConstraint(
            model_name="planconge",
            constraint=models.UniqueConstraint(fields=("exercice", "agent"), name="plan_conge_agent_exercice_unique"),
        ),
        migrations.AlterField(
            model_name="planconge",
            name="palier",
            field=models.CharField(
                choices=[("agent", "Chez l'agent"), ("hierarchie", "Chez le supérieur"), ("rh", "Équipe RH"), ("drh", "Validation finale"), ("publie", "Arrêté publié")],
                default="agent", max_length=20,
            ),
        ),
        migrations.AlterField(
            model_name="repriseconge",
            name="palier",
            field=models.CharField(
                choices=[("hierarchie", "Chez le supérieur"), ("rh", "Équipe RH"), ("drh", "Validation finale"), ("acceptee", "Acceptée"), ("refusee", "Refusée")],
                default="hierarchie", max_length=20,
            ),
        ),
        migrations.DeleteModel(name="RappelEcheance"),
        migrations.DeleteModel(name="CampagnePlanConge"),
    ]
