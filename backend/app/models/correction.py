from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


CorrectionStatus = Literal["pending", "approved", "rejected"]


class CorrectionCreate(BaseModel):
    record_id: int = Field(gt=0)

    requested_check_in: datetime | None = None
    requested_check_out: datetime | None = None

    reason: str = Field(min_length=3, max_length=1000)

    @model_validator(mode="after")
    def validate_requested_times(self):
        if (
            self.requested_check_in is None
            and self.requested_check_out is None
        ):
            raise ValueError(
                "At least one requested attendance time is required."
            )

        if (
            self.requested_check_in is not None
            and self.requested_check_out is not None
            and self.requested_check_in >= self.requested_check_out
        ):
            raise ValueError(
                "Check-in must be earlier than check-out."
            )

        return self


class CorrectionDecision(BaseModel):
    status: Literal["approved", "rejected"]
    decision_note: str | None = Field(default=None, max_length=1000)


class CorrectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    record_id: int
    requested_check_in: datetime | None
    requested_check_out: datetime | None
    reason: str
    status: CorrectionStatus
    requested_by: int
    reviewed_by: int | None
    reviewed_at: datetime | None
    decision_note: str | None