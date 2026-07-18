import uuid

from pydantic import BaseModel, ConfigDict


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    is_active: bool


class CommandRequest(BaseModel):
    command: str


class CommandResponse(BaseModel):
    status: str  # success | failure | error
    detail: str | None = None
