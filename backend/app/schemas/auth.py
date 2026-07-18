from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    next_step: str  # "setup_required" | "totp_required"


class VerifyTotpRequest(BaseModel):
    code: str


class SetupPasswordRequest(BaseModel):
    new_password: str = Field(min_length=12)


class TotpEnrollResponse(BaseModel):
    qr_code_data_uri: str
    manual_entry_key: str


class TotpConfirmRequest(BaseModel):
    code: str


class TotpConfirmResponse(BaseModel):
    backup_codes: list[str]


class MeResponse(BaseModel):
    username: str
    role: str
    must_change_password: bool
    totp_confirmed: bool
