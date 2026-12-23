from pydantic import BaseModel, ConfigDict


class ResumeModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )