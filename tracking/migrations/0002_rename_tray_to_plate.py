# Hand-written 2026-11-08: "tray" renamed to "plate" (MycoMap's word for a set of 96 tubes). Renames keep every row;
# the one-tube-per-position constraint is dropped and re-added around the field rename so Django's state stays exact.
from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):

    dependencies = [
        ("tracking", "0001_initial"),
    ]

    operations = [
        migrations.RemoveConstraint(model_name="specimen", name="one_specimen_per_tube"),
        migrations.RenameModel(old_name="Tray", new_name="Plate"),
        migrations.RenameField(model_name="specimen", old_name="tray", new_name="plate"),
        migrations.AddConstraint(
            model_name="specimen",
            constraint=models.UniqueConstraint(condition=Q(plate__isnull=False) & ~Q(position=""),
                                               fields=("plate", "position"), name="one_specimen_per_tube"),
        ),
        migrations.AlterField(
            model_name="plate",
            name="name",
            field=models.CharField(
                help_text="Our name for the plate, e.g. GCF-2026-01",
                max_length=40,
                unique=True,
            ),
        ),
        migrations.AlterField(
            model_name="specimen",
            name="status",
            field=models.CharField(
                choices=[
                    ("asked", "Email received"),
                    ("invited", "Invited"),
                    ("received", "Specimen received"),
                    ("tubed", "In a plate"),
                    ("shipped", "Shipped to the lab"),
                    ("posted", "Result posted on iNaturalist"),
                    ("no_result", "No result"),
                    ("withdrawn", "Withdrawn"),
                    ("declined", "Not accepted"),
                ],
                default="asked",
                max_length=10,
            ),
        ),
        migrations.AlterField(
            model_name="statuschange",
            name="status",
            field=models.CharField(
                choices=[
                    ("asked", "Email received"),
                    ("invited", "Invited"),
                    ("received", "Specimen received"),
                    ("tubed", "In a plate"),
                    ("shipped", "Shipped to the lab"),
                    ("posted", "Result posted on iNaturalist"),
                    ("no_result", "No result"),
                    ("withdrawn", "Withdrawn"),
                    ("declined", "Not accepted"),
                ],
                max_length=10,
            ),
        ),
    ]
