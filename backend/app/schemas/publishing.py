from pydantic import BaseModel


class PublishRequest(BaseModel):
    acknowledge_warnings: bool = False
