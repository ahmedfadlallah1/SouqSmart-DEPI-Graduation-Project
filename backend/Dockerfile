FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
# CPU-only PyTorch keeps the image much smaller
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt
COPY . .
# Load the catalog, build the semantic index, then start the API
CMD ["sh", "-c", "python -m app.database.seed && python -m app.tools.semantic && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
