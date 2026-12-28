FROM python:3.11-slim AS base
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000

FROM base AS dev
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--reload", "--reload-dir", "app"]

FROM base AS prod
RUN useradd --system app && mkdir data && chown app data
USER app
# One process: the sign-in limits and locks are kept in its memory.
# Only the web server can reach this port, so its word on who is visiting can be trusted.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--workers", "1", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header"]
