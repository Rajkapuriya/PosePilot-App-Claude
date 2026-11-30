from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid", str_strip_whitespace=True)


class Message(ApiModel):
    message: str


class Page[T](ApiModel):
    """Cursor page: pass `next_cursor` back as `cursor` to continue; null means the end."""

    items: list[T]
    next_cursor: str | None = None
