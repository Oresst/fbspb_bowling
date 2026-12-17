from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("athletes", "0003_rename_athlete_table")]

    operations = [
        migrations.RenameField("athlete", "last_name", "name"),
        # Compound names cannot be reliably split back into their original parts.
        migrations.RunSQL(
            "UPDATE athlete SET name = btrim(name || ' ' || first_name)"
        ),
        migrations.RemoveField("athlete", "first_name"),
    ]
