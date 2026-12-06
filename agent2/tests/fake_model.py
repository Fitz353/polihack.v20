"""A scripted stand-in for Gemini, so tests run without a key or quota (TEAM_PLAN 9.1); the backend's
app/agent/fake_model.py is the same idea.

After a tool result it answers with text; otherwise it calls the tool scripted for the first keyword found in
the user's message, with the scripted arguments; no keyword means a plain text answer.
"""

from collections.abc import AsyncGenerator
from typing import Any

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import Field


def _reply(text: str) -> LlmResponse:
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]))


class ScriptedModel(BaseLlm):
    model: str = "fake"
    # keyword in the user's message -> (tool name, its arguments)
    script: dict[str, tuple[str, dict[str, Any]]] = Field(default_factory=dict)

    async def generate_content_async(
        self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse]:
        last = llm_request.contents[-1] if llm_request.contents else None
        parts = (last.parts or []) if last else []
        done = [part.function_response for part in parts if part.function_response]
        if done:
            yield _reply("Done: " + "; ".join(f"{r.name} -> {r.response}" for r in done))
            return
        said = " ".join(part.text for part in parts if part.text)
        for keyword, (tool, args) in self.script.items():
            if keyword in said.lower():
                call = types.FunctionCall(name=tool, args=args)
                yield LlmResponse(content=types.Content(role="model", parts=[types.Part(function_call=call)]))
                return
        yield _reply(f"(fake model) You said: {said}")
