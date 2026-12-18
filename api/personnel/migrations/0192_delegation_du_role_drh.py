from django.db import migrations, models


def reprendre_les_sous_directeurs(apps, schema_editor):
    """Les comptes que le code reconnaissait par leur titre gardent leur rôle : sous-directeur du personnel, rattaché à la sous-direction, à la DRH ou au DAAF."""
    Profil = apps.get_model("personnel", "Profil")
    codes = {"sous-direction-du-personnel", "drh", "cabinet-du-daaf"}
    for profil in Profil.objects.select_related("structure", "interim").filter(user__is_active=True):
        fonction = (profil.fonction or "").lower()
        if fonction.startswith("secr"):
            continue  # la secrétaire du sous-directeur n'est pas le sous-directeur
        if "sous" in fonction and "directeur" in fonction and "personnel" in fonction:
            if {getattr(profil.structure, "code", ""), getattr(profil.interim, "code", "")} & codes:
                profil.delegue_drh = True
                profil.save(update_fields=["delegue_drh"])


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0191_cartographie_postes"),
    ]

    operations = [
        migrations.AddField(
            model_name="profil",
            name="delegue_drh",
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(reprendre_les_sous_directeurs, migrations.RunPython.noop),
    ]
