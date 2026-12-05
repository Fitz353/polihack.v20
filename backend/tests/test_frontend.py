from pathlib import Path

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.frontend import mount_frontend


def make_app(dist: Path) -> FastAPI:
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>app</html>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    (dist.parent / "secret.txt").write_text("outside the build")
    app = FastAPI()
    mount_frontend(app, dist)
    return app


async def get(app: FastAPI, path: str):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        return await client.get(path)


async def test_serves_build_files_and_falls_back_to_index(tmp_path: Path) -> None:
    app = make_app(tmp_path / "dist")

    assert (await get(app, "/assets/app.js")).text == "console.log(1)"
    assert (await get(app, "/")).text == "<html>app</html>"
    assert (await get(app, "/cases/14")).text == "<html>app</html>"


async def test_unknown_api_paths_are_404_not_the_app(tmp_path: Path) -> None:
    app = make_app(tmp_path / "dist")

    assert (await get(app, "/api/nope")).status_code == 404


async def test_never_serves_files_outside_the_build(tmp_path: Path) -> None:
    app = make_app(tmp_path / "dist")

    response = await get(app, "/../secret.txt")
    assert "outside the build" not in response.text
    response = await get(app, "/%2e%2e/secret.txt")
    assert "outside the build" not in response.text
