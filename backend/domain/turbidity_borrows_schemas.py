from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

Code = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


class BorrowMeter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: Code
    station: Code


class ReturnMeter(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ticket: Code
