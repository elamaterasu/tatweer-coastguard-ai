FROM node:24-bookworm-slim AS build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build:waste

FROM python:3.14-slim
WORKDIR /app
COPY requirements-waste.txt ./
RUN pip install --no-cache-dir -r requirements-waste.txt && useradd --create-home demo
COPY backend/ ./backend/
COPY --from=build /app/frontend/dist/waste/browser ./frontend/dist/waste/browser
USER demo
CMD ["sh", "-c", "exec python -u -m backend.waste_server --host 0.0.0.0 --port ${PORT:-10000} --database /home/demo/reports.sqlite3"]
