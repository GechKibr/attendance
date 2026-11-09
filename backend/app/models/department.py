from pydantic import BaseModel, ConfigDict, Field


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    manager_id: int | None = Field(default=None, gt=0)


class DepartmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    manager_id: int | None = Field(default=None, gt=0)

    model_config = ConfigDict(extra="forbid")


class DepartmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    manager_id: int | None


class DepartmentDetailResponse(DepartmentResponse):
    employee_count: int = 0