from django.db import migrations, models


def reprendre_l_existant(apps, schema_editor):
    """L'intérimaire du DRH que le programme reconnaissait déjà garde son rôle : le compte dont l'intérim porte sur la DRH, sinon le
    supérieur du sous-directeur délégué (le DAAF). Une secrétaire ne tient jamais la délégation."""
    Profil = apps.get_model("personnel", "Profil")
    for profil in Profil.objects.filter(delegue_drh=True, role="Secrétaire"):
        profil.delegue_drh = False
        profil.save(update_fields=["delegue_drh"])
    actifs = Profil.objects.filter(user__is_active=True)
    if actifs.filter(role="DRH").exists() or actifs.filter(role="Directeur", structure__code="drh").exists() or actifs.filter(interim_drh=True).exists():
        return
    candidats = list(actifs.filter(interim__code="drh").exclude(role="Secrétaire")[:1])
    if not candidats:
        superieurs = [p.superieur_id for p in actifs.filter(delegue_drh=True) if p.superieur_id]
        candidats = list(actifs.filter(user_id__in=superieurs)[:1])
    for profil in candidats:
        profil.interim_drh = True
        profil.save(update_fields=["interim_drh"])


class Migration(migrations.Migration):

    dependencies = [
        ("personnel", "0193_destinataire_du_depot"),
    ]

    operations = [
        migrations.AddField(
            model_name="profil",
            name="interim_drh",
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(reprendre_l_existant, migrations.RunPython.noop),
    ]
