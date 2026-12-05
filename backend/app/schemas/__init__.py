"""API request and response shapes. contracts/openapi.json is generated from them (tests/test_openapi.py).

Responses read from the models (from_attributes); enums are the models' enums, so a value can't drift.
"""

from pydantic import BaseModel, ConfigDict


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
