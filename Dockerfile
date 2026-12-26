# Builds the website, then puts it and the backend into one image.

FROM node:22-alpine AS website
WORKDIR /website
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/app ./app
COPY --from=website /website/dist ./website
ENV WEBSITE_DIR=/app/website
RUN useradd --no-create-home agenttrace
USER agenttrace
# Hosting services such as Render choose the port through PORT.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
