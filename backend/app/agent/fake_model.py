"""A rule-based stand-in for Gemini, so tests run without a key or quota (TEAM_PLAN 9.1). From the spike.

Rules: after a tool result it answers with text; otherwise it calls the first tool whose keyword is in the
user's message, with the first number in the message as the tool's argument. Stateless on purpose: a paused run
still works after a server restart.
"""

import re
from collections.abc import AsyncGenerator
from typing import ClassVar

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types


def _text(content: types.Content | None) -> str:
    if content is None or not content.parts:
        return ""
    return " ".join(part.text for part in content.parts if part.text)


def _reply(text: str) -> LlmResponse:
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


class FakeModel(BaseLlm):
    model: str = "fake"
    # (keyword in the user's message, tool name, argument name). First match wins; no match means plain text.
    routes: ClassVar[list[tuple[str, str, str]]] = []

    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"fake.*"]

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse]:
        last = llm_request.contents[-1] if llm_request.contents else None
        done = [part.function_response for part in (last.parts or []) if part.function_response] if last else []
        if done:
            yield _reply("Done: " + "; ".join(f"{r.name} -> {r.response}" for r in done))
            return
        said = _text(last)
        number = re.search(r"\d+", said)
        for keyword, tool, arg in self.routes:
            if keyword in said.lower() and tool in llm_request.tools_dict:
                value: int | str = int(number.group()) if number else said
                call = types.FunctionCall(name=tool, args={arg: value})
                yield LlmResponse(content=types.Content(role="model", parts=[types.Part(function_call=call)]))
                return
        yield _reply(f"(fake model) You said: {said}")


class OfficeFakeModel(FakeModel):
    routes: ClassVar[list[tuple[str, str, str]]] = [
        ("run checks", "run_checks", "case_id"),
        ("show checks", "list_checks", "case_id"),
        ("fields", "document_fields", "document_id"),
        ("activity", "agent_activity", "case_id"),
        ("case form", "show_case_form", "case_id"),
        ("conflicts", "show_conflicts", "case_id"),
        ("compare", "open_document_comparison", "case_id"),
        ("approve", "needs_approval", "case_id"),  # tests only: a tool that waits for the user's approval
    ]
