import { useEffect, useRef, useState } from "react";
import { MessageProcessor, type ActionPayload } from "@a2ui/web_core";
import type { Message } from "@ag-ui/client";

import { notarlyCatalog } from "@/a2ui/catalog";

// What an action on a surface ended in: shown under the surface, with the real error when it failed (rule 6).
export type SurfaceStatus =
  | { kind: "busy" }
  | { kind: "done"; text: string; locked: boolean }
  | { kind: "error"; text: string };

// Actions that must run once (a second click would book or upload twice): their surface locks when done. A surface
// with several decisions (a conflict per field, a field per row) stays open for the next one.
const ONCE = new Set(["book", "upload"]);

// Handles one action; resolves with what to tell the user, throws with the real error.
export type ActionHandler = (action: ActionPayload) => Promise<string>;

export type A2uiMessage = Record<string, unknown>;

// The A2UI messages a tool result carries ({"summary", "a2ui"}: docs/decisions.md, the transport rule).
export function a2uiOf(message: Message): A2uiMessage[] | null {
  if (message.role !== "tool" || typeof message.content !== "string")
    return null;
  try {
    const parsed = JSON.parse(message.content) as { a2ui?: unknown };
    return Array.isArray(parsed.a2ui) && parsed.a2ui.length > 0
      ? (parsed.a2ui as A2uiMessage[])
      : null;
  } catch {
    return null;
  }
}

// The A2UI messages of one tool call: the office chat reads them from the AG-UI tool result, the client's chat
// from its relayed conversation.
export type A2uiLookup = (toolCallId: string) => A2uiMessage[] | null;

// What the office chat looks up: the tool result in the AG-UI thread.
export function fromToolResults(messages: Message[]): A2uiLookup {
  return (toolCallId) => {
    const result = messages.find(
      (m) => m.role === "tool" && m.toolCallId === toolCallId,
    );
    return result ? a2uiOf(result) : null;
  };
}

function surfaceIdOf(a2ui: A2uiMessage[]): string | undefined {
  const created = a2ui.find((m) => typeof m.createSurface === "object")
    ?.createSurface as { surfaceId?: unknown } | undefined;
  return typeof created?.surfaceId === "string" ? created.surfaceId : undefined;
}

// One renderer per conversation. Each tool call's surface is fed once, so it renders under the call that made it,
// also after a refresh (the result is in the conversation history).
// The processor lives as long as the conversation's component and is never disposed by hand: React's StrictMode
// runs effect clean-ups once in development, and a disposed processor silently drops every surface after that.
export function useSurfaces(a2uiFor: A2uiLookup, onAction: ActionHandler) {
  const [status, setStatus] = useState<Record<string, SurfaceStatus>>({});
  // Clicks queue here; the effect below runs each one once with the current handler.
  const [clicked, setClicked] = useState<ActionPayload[]>([]);
  const [processor] = useState(
    () =>
      new MessageProcessor([notarlyCatalog], (action) => {
        setStatus((all) => ({ ...all, [action.surfaceId]: { kind: "busy" } }));
        setClicked((all) => [...all, action]);
      }),
  );
  const handled = useRef(0);

  useEffect(() => {
    for (const action of clicked.slice(handled.current)) {
      onAction(action).then(
        (text) =>
          setStatus((all) => ({
            ...all,
            [action.surfaceId]: {
              kind: "done",
              text,
              locked: ONCE.has(action.name),
            },
          })),
        (err: unknown) => {
          const text = err instanceof Error ? err.message : String(err);
          setStatus((all) => ({
            ...all,
            [action.surfaceId]: { kind: "error", text },
          }));
        },
      );
    }
    handled.current = clicked.length;
  }, [clicked, onAction]);

  // Each tool call's surface, or why it couldn't be shown (a malformed surface never takes the chat down).
  const fed = useRef(new Map<string, { surfaceId?: string; error?: string }>());

  // A new surface is fed while rendering, before it is shown: it only adds to the renderer's own model, once per
  // tool call (the ref remembers which), so nothing else re-renders.
  function surface(toolCallId: string) {
    if (!fed.current.has(toolCallId)) {
      const a2ui = a2uiFor(toolCallId);
      if (!a2ui) return undefined;
      try {
        processor.processMessages(a2ui as never);
        fed.current.set(toolCallId, { surfaceId: surfaceIdOf(a2ui) });
      } catch (err) {
        fed.current.set(toolCallId, {
          error: err instanceof Error ? err.message : String(err),
        });
      }
    }
    const { surfaceId, error } = fed.current.get(toolCallId) ?? {};
    if (error) return { error };
    const model = surfaceId
      ? processor.model.surfacesMap.get(surfaceId)
      : undefined;
    return model ? { model, status: status[model.id] } : undefined;
  }

  return { surface };
}
