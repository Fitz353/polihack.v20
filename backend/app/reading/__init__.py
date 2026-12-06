"""Reading a document: the model returns values with the page and a word-for-word quote; code checks them."""

import json
from dataclasses import dataclass
from typing import Any, Protocol

from google import genai
from google.genai import types

from app.checks.fields import BY_DOC_TYPE
from app.config import settings
from app.models.enums import DocType


class ReadingError(Exception):
    """Reading failed. The message goes to the agent action log and the UI as it is (CLAUDE.md rule 6)."""


@dataclass(frozen=True, slots=True)
class ReadValue:
    key: str
    value: str
    page: int | None
    quote: str | None


class DocumentReader(Protocol):
    async def read(self, doc_type: DocType, data: bytes, mime_type: str) -> list[ReadValue]: ...


def expected_keys(doc_type: DocType) -> tuple[str, ...]:
    return BY_DOC_TYPE.get(doc_type, ())


PROMPT = """You read one Romanian notarial document: {doc_type}.
Return only these keys, each at most once: {keys}.
For each key you find: the value as written (dates as YYYY-MM-DD, areas as a number in square metres, yes/no
for a mortgage), the 1-based page number, and a short word-for-word quote from the document that shows it.
If a key is not in the document or you are not sure, leave it out. Never guess or fill in a value."""


def response_schema(keys: tuple[str, ...]) -> dict[str, Any]:
    item = {
        "type": "object",
        "properties": {
            "key": {"type": "string", "enum": list(keys)},
            "value": {"type": "string"},
            "page": {"type": "integer"},
            "quote": {"type": "string"},
        },
        "required": ["key", "value", "page", "quote"],
    }
    return {"type": "object", "properties": {"fields": {"type": "array", "items": item}}, "required": ["fields"]}


def parse(text: str | None, keys: tuple[str, ...]) -> list[ReadValue]:
    """The model's JSON → values. Unknown or repeated keys and blank values are dropped, never stored."""
    try:
        items = json.loads(text or "")["fields"]
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise ReadingError(f"The model's answer was not the expected JSON: {error}") from error
    values: dict[str, ReadValue] = {}
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        key, value = item.get("key"), item.get("value")
        if key not in keys or key in values or not isinstance(value, str) or not value.strip():
            continue
        page, quote = item.get("page"), item.get("quote")
        values[key] = ReadValue(
            key,
            value.strip(),
            page if isinstance(page, int) else None,
            quote if isinstance(quote, str) and quote.strip() else None,
        )
    return list(values.values())


class GeminiReader:
    def __init__(self, api_key: str | None, client: Any = None) -> None:
        self._api_key, self._client = api_key, client

    def _models(self) -> Any:
        if self._client is None:
            if not self._api_key:
                raise ReadingError("No model key: set GOOGLE_API_KEY in .env to read documents")
            self._client = genai.Client(api_key=self._api_key)
        return self._client.aio.models

    async def read(self, doc_type: DocType, data: bytes, mime_type: str) -> list[ReadValue]:
        keys = expected_keys(doc_type)
        if not keys:
            return []  # nothing on this document type is checked
        models = self._models()
        try:
            response = await models.generate_content(
                model=settings.gemini_model,
                contents=[
                    types.Part.from_bytes(data=data, mime_type=mime_type),
                    PROMPT.format(doc_type=doc_type.replace("_", " "), keys=", ".join(keys)),
                ],
                config=types.GenerateContentConfig(
                    temperature=0,
                    response_mime_type="application/json",
                    response_json_schema=response_schema(keys),
                ),
            )
        except Exception as error:  # the API's own errors, reported as they are
            raise ReadingError(f"The model call failed: {error}") from error
        return parse(response.text, keys)


class FakeReader:
    """Scripted reader for tests (TEAM_PLAN 9.1): returns the values given for each document type, or raises."""

    def __init__(self, values: dict[DocType, list[ReadValue]] | None = None, error: str | None = None) -> None:
        self.values, self.error, self.calls = values or {}, error, 0

    async def read(self, doc_type: DocType, data: bytes, mime_type: str) -> list[ReadValue]:
        self.calls += 1
        if self.error:
            raise ReadingError(self.error)
        return [v for v in self.values.get(doc_type, []) if v.key in expected_keys(doc_type)]
