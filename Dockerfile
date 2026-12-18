# --- Étape 1 : build du dashboard React
FROM node:22-alpine AS front
WORKDIR /front
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- Étape 2 : backend Python
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ backend/
COPY data/samples/ data/samples/
COPY --from=front /front/dist frontend/dist
RUN useradd -m bot && mkdir -p data && chown -R bot /app
USER bot
ENV DASHBOARD_HOST=0.0.0.0 DATA_DIR=/app/data DATABASE_URL=sqlite:////app/data/vinted_bot.db
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health')" || exit 1
CMD ["python", "-m", "backend.main"]
