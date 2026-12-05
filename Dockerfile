# The app image: the FastAPI backend with the office agent (port 8000).
# The frontend build stage is added with frontend/ (TEAM_PLAN 5.2); then this image serves the React build too.
FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY backend/pyproject.toml backend/uv.lock backend/.python-version ./
RUN uv sync --locked --no-dev
COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY backend/app ./app
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
# Apply migrations, then start the app.
CMD ["sh", "-c", "alembic upgrade head && fastapi run app/main.py --port 8000"]
