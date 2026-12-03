FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
# CPU-only PyTorch keeps the image much smaller
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt
COPY . .
# Build the optional semantic index only when requested.
CMD ["sh", "-c", "set -e; python -m app.database.seed; if [ \"$BUILD_SEMANTIC_INDEX\" = 1 ]; then python -m app.tools.semantic; fi; exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
