"""Django 5.2 ForeignKey cannot target a composite primary key."""
from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("tournaments", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            """
            ALTER TABLE member ADD CONSTRAINT member_division_fk
                FOREIGN KEY (tournament_id, div) REFERENCES division;
            ALTER TABLE stage ADD CONSTRAINT stage_division_fk
                FOREIGN KEY (tournament_id, div) REFERENCES division;
            ALTER TABLE stage_result ADD CONSTRAINT result_stage_fk
                FOREIGN KEY (tournament_id, div, stage_code) REFERENCES stage;
            ALTER TABLE stage_result ADD CONSTRAINT result_next_fk
                FOREIGN KEY (tournament_id, div, next_stage) REFERENCES stage;
            ALTER TABLE game ADD CONSTRAINT game_result_fk
                FOREIGN KEY (tournament_id, div, stage_code, result_no) REFERENCES stage_result;
            ALTER TABLE game ADD CONSTRAINT game_stage_fk
                FOREIGN KEY (tournament_id, div, stage_code) REFERENCES stage;
            ALTER TABLE game ADD CONSTRAINT game_member_fk
                FOREIGN KEY (member_id, tournament_id, div, roster_key)
                REFERENCES member (id, tournament_id, div, roster_key);
            ALTER TABLE personal_result ADD CONSTRAINT personal_stage_fk
                FOREIGN KEY (tournament_id, div, stage_code) REFERENCES stage;
            ALTER TABLE personal_result ADD CONSTRAINT personal_member_fk
                FOREIGN KEY (member_id, tournament_id, div) REFERENCES member (id, tournament_id, div);
            ALTER TABLE team_round ADD CONSTRAINT team_result_fk
                FOREIGN KEY (tournament_id, div, stage_code, result_no) REFERENCES stage_result;
            """,
            """
            ALTER TABLE team_round DROP CONSTRAINT team_result_fk;
            ALTER TABLE personal_result DROP CONSTRAINT personal_member_fk, DROP CONSTRAINT personal_stage_fk;
            ALTER TABLE game DROP CONSTRAINT game_member_fk, DROP CONSTRAINT game_stage_fk, DROP CONSTRAINT game_result_fk;
            ALTER TABLE stage_result DROP CONSTRAINT result_next_fk, DROP CONSTRAINT result_stage_fk;
            ALTER TABLE stage DROP CONSTRAINT stage_division_fk;
            ALTER TABLE member DROP CONSTRAINT member_division_fk;
            """,
        ),
    ]
