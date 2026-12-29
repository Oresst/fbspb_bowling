from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0003_holiday_settings")]

    operations = [
        migrations.RemoveConstraint(model_name="holidaysettings", name="holiday_settings_singleton"),
        # Существующая запись с ключом 1 соответствует Новому году.
        migrations.RenameField(model_name="holidaysettings", old_name="id", new_name="theme"),
        migrations.AlterField(
            model_name="holidaysettings", name="theme",
            field=models.PositiveSmallIntegerField("Праздник", choices=[(1, "Новый год")], primary_key=True, serialize=False),
        ),
        migrations.RenameField(model_name="holidaysettings", old_name="new_year", new_name="enabled"),
        migrations.AlterField(
            model_name="holidaysettings", name="enabled",
            field=models.BooleanField("Тема включена", default=False),
        ),
        migrations.RemoveField(model_name="holidaysettings", name="snow"),
    ]
