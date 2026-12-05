"""Serves the React build from the backend (Docker and the demo): one URL, no CORS. In dev, Vite serves it instead."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse


def mount_frontend(app: FastAPI, dist: Path) -> None:
    """Real files from the build as they are; any other path gets index.html, so client-side routes work.

    Register it after the API routers: its catch-all route must come last.
    """
    root = dist.resolve()
    index = root / "index.html"

    # A plain def: FastAPI runs it in a thread, so the file checks don't block the event loop.
    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404)
        file = (root / path).resolve()
        if path and file.is_relative_to(root) and file.is_file():
            return FileResponse(file)
        return FileResponse(index)
