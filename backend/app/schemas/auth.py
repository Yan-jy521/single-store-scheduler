from pydantic import BaseModel, ConfigDict, Field, field_validator


class RegisterRequest(BaseModel):
    invite_code: str | None = Field(default=None, max_length=128)
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=128)
    store_name: str = Field(min_length=1, max_length=120)

    @field_validator("username", "store_name")
    @classmethod
    def strip_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("不能为空")
        return stripped

    @field_validator("invite_code")
    @classmethod
    def normalize_invite(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("username")
    @classmethod
    def username_has_no_spaces(cls, value: str) -> str:
        if any(char.isspace() for char in value):
            raise ValueError("账号不能包含空白字符")
        return value


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class StoreUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("门店名称不能为空")
        return stripped


class StoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class ManagerMe(BaseModel):
    manager_id: int
    username: str
    store_id: int
    store_name: str
