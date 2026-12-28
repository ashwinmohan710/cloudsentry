FROM node:22-alpine AS dashboard
WORKDIR /src
COPY dashboard/package*.json ./
RUN npm ci
COPY dashboard/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY cloudsentry/ ./cloudsentry/
COPY --from=dashboard /src/dist ./dashboard/dist
RUN useradd --system app
USER app
ENV PYTHONUNBUFFERED=1
CMD ["uvicorn", "cloudsentry.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
