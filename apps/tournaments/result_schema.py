"""Строгий контракт записи одного полного протокола."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .models import MatchKind, Outcome, Status, TournamentType


Number = Annotated[int, Field(ge=1, le=32767)]
Pins = Annotated[int, Field(ge=0, le=300)]
Score = Annotated[float, Field(ge=0, le=9999.99, multiple_of=0.01)]
Code = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,50}$")]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True,
                              str_min_length=1, str_max_length=250, allow_inf_nan=False)


class Participant(InputModel):
    ref: Code
    name: str
    gender: Literal["male", "female"]
    grade: str | None = None
    athlete_id: Annotated[int, Field(gt=0, le=2**63 - 1)] | None = None
    confirm_new: bool = False
    result_no: Number | None = None
    slot: Number | None = None
    team_name: str | None = None
    eligible: bool = True

    @model_validator(mode="after")
    def check_identity(self):
        if self.athlete_id and self.confirm_new:
            raise ValueError("Укажите либо athlete_id, либо confirm_new.")
        if self.result_no is None and (self.slot or self.team_name):
            raise ValueError("Участнику вне команды нельзя указывать слот или название команды.")
        return self


class GameInput(InputModel):
    pins: Pins
    bonus: Annotated[int, Field(ge=0, le=32767)] = 0
    block_no: Number = 1


class Performance(InputModel):
    ref: Code
    games: list[Pins | GameInput] = Field(max_length=500)
    personal_place: Number | None = None
    official_total: Annotated[int, Field(ge=0, le=2147483647)] | None = None
    source_page: Number | None = None


class Result(InputModel):
    result_no: Number
    final_place: Number | None = None
    stage_place: Number | None = None
    next_stage: Code | None = None
    status: Literal[*Status.values] = "played"
    outcome: Literal[*Outcome.values] | None = None
    match_no: Number | None = None
    match_kind: Literal[*MatchKind.values] | None = None
    side: Annotated[int, Field(ge=1, le=2)] | None = None
    roll_off: Annotated[str, Field(pattern=r"^[0-9X]( [0-9X])*$")] | None = None
    series_score: Score | None = None
    award_points: Score | None = None
    carry_pins: Annotated[int, Field(ge=0, le=2147483647)] = 0
    official_total: Annotated[int, Field(ge=0, le=2147483647)] | None = None
    official_average: Score | None = None
    source_page: Number | None = None

    @model_validator(mode="after")
    def check_match(self):
        if len({bool(self.match_no), bool(self.match_kind), bool(self.side)}) > 1:
            raise ValueError("Для матча нужны вместе match_no, match_kind и side.")
        return self


class TeamRoundInput(InputModel):
    result_no: Number
    round_no: Number
    pins_1: Pins
    pins_2: Pins
    pins_3: Pins | None = None
    points: Score | None = None
    is_bye: bool = False


class StageInput(InputModel):
    code: Code
    title: str
    results: list[Result] = Field(default_factory=list, max_length=500)
    performances: list[Performance] = Field(default_factory=list, max_length=500)
    team_rounds: list[TeamRoundInput] = Field(default_factory=list, max_length=1000)


class TeamWithoutRoster(InputModel):
    result_no: Number
    team_name: str


class DivisionInput(InputModel):
    code: Code
    title: str
    team_size: Annotated[int, Field(ge=1, le=5)] = 1
    members: list[Participant] = Field(max_length=500)
    teams_without_roster: list[TeamWithoutRoster] = Field(default_factory=list, max_length=125)
    stages: list[StageInput] = Field(min_length=1, max_length=100)


class Article(InputModel):
    title: str
    short_description: Annotated[str, Field(max_length=1000)] | None = None
    description: Annotated[str, Field(max_length=20000)] | None = None
    publish: bool = False


class Report(InputModel):
    tournament_type: Literal[*TournamentType.values]
    dry_run: bool = False
    divisions: list[DivisionInput] = Field(min_length=1, max_length=30)
    news: Article | None = None
