from typing import Annotated

from pydantic import BaseModel, ConfigDict, FiniteFloat, StringConstraints

Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


class SubmitReading(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Code
    station: Code
    bucket_sample: Code
    meter: Code
    sampled_at: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    raw_ntu: FiniteFloat


class RetrySuspended(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Code


class WorkbenchQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bucket_sample: Code
