FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HF_HOME=/opt/hf

# CPU-only torch first: the default build pulls several GB of GPU libraries.
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
# Store the embedding model in the image, so the first question does not download it.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

COPY backend backend
COPY ai ai
RUN useradd --create-home app && chmod -R a+rX /opt/hf
USER app
ENV HF_HUB_OFFLINE=1
EXPOSE 8000
CMD ["sh", "-c", "python -m backend.seed && exec uvicorn backend.main:app --host 0.0.0.0 --port 8000 --no-access-log"]
