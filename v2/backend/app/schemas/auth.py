from pydantic import BaseModel, EmailStr, Field


class BootstrapAdminRequest(BaseModel):
    bootstrap_token: str = Field(min_length=24, max_length=256)
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    display_name: str = Field(min_length=1, max_length=160)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class AdminCreateUserRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)
    display_name: str = Field(min_length=1, max_length=160)
    role_code: str = Field(min_length=1, max_length=64)


class AdminUpdateUserRoleRequest(BaseModel):
    role_code: str = Field(min_length=1, max_length=64)


class UserResponse(BaseModel):
    id: int
    email: EmailStr
    display_name: str
    is_active: bool
    role_codes: list[str]
