import { A2uiSurface } from "@a2ui/react";
import type { ComponentProps } from "react";
import { useTranslation } from "react-i18next";

import type { SurfaceStatus } from "@/a2ui/useSurfaces";

// A surface the agent composed from our catalog, named on screen as A2UI (the demo shows each protocol).
type Surface = ComponentProps<typeof A2uiSurface>["surface"];

export default function SurfaceBlock({
  surface,
  status,
}: {
  surface: Surface;
  status?: SurfaceStatus;
}) {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-1.5">
      <span className="w-fit rounded-full border border-sidebar-border px-2 py-0.5 text-[0.65rem] tracking-wide text-sidebar-foreground/70 uppercase">
        {t("a2ui.tag")}
      </span>
      {/* A booking or an upload, once done, is done: a second click would send it again. */}
      <fieldset
        disabled={
          status?.kind === "busy" || (status?.kind === "done" && status.locked)
        }
        className="contents"
      >
        <A2uiSurface surface={surface} />
      </fieldset>
      {status?.kind === "done" && (
        <p role="status" className="text-xs text-sidebar-foreground/80">
          {status.text}
        </p>
      )}
      {status?.kind === "error" && (
        <p role="alert" className="text-xs break-words text-destructive">
          {t("a2ui.result.error", { detail: status.text })}
        </p>
      )}
    </div>
  );
}
