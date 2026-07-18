import uuid

from pydantic import BaseModel, ConfigDict


class CreateUserRequest(BaseModel):
    username: str
    role: str = "operator"


class CreateUserResponse(BaseModel):
    username: str
    temporary_password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    role: str
    is_active: bool
    totp_confirmed: bool
