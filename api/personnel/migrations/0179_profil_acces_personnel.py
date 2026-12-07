from django.db import migrations, models


def conserver_l_existant(apps, schema_editor):
    """Jusqu'ici la tête de la hiérarchie voyait tout le ministère : on le reporte tel quel dans le nouveau réglage."""
    Profil = apps.get_model("personnel", "Profil")
    RoleMatrice = apps.get_model("personnel", "RoleMatrice")
    sans_superieur = {r.role for r in RoleMatrice.objects.all() if not (r.superieurs or [])}
    for profil in Profil.objects.select_related("structure"):
        racine = profil.superieur_id is None and profil.role in sans_superieur
        racine = racine or (profil.role == "Directeur" and getattr(profil.structure, "code", "") == "drh")
        if racine:
            profil.acces_personnel = "tous"
            profil.save(update_fields=["acces_personnel"])


class Migration(migrations.Migration):

    dependencies = [("personnel", "0178_ticket_dsi")]

    operations = [
        migrations.AddField(
            model_name="profil",
            name="acces_personnel",
            field=models.CharField(choices=[("tous", "Tout le personnel"), ("structure", "Sa structure uniquement")], default="structure", max_length=10),
        ),
        migrations.RunPython(conserver_l_existant, migrations.RunPython.noop),
    ]
