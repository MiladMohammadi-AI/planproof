FROM node:26-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PLANPROOF_ROOT=/app PLANPROOF_DB=/data/planproof.db
WORKDIR /app
COPY pyproject.toml constraints.txt README.md LICENSE ./
COPY src/ src/
COPY specs/ specs/
COPY counterexamples/ counterexamples/
RUN pip install --no-cache-dir -c constraints.txt -e . && planproof setup-tools
COPY results/ results/
COPY examples/ examples/
COPY --from=frontend /build/dist frontend/dist
RUN useradd --create-home app && mkdir /data && chown -R app /data results
USER app
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --start-period=30s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=2)"]
CMD ["planproof", "serve", "--host", "0.0.0.0"]
