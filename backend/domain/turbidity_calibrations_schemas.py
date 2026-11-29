from typing import Annotated

from pydantic import BaseModel, ConfigDict, FiniteFloat, StringConstraints

Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class Pair(BaseModel):
    model_config = ConfigDict(extra="forbid")
    standard: FiniteFloat
    loan: FiniteFloat


class FitCalibration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    meter: Code
    pairs: list[Pair]


class IssueCalibration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Code
    meter: Code
    token: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


class SetErrorLimit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Code
    error_limit: FiniteFloat
