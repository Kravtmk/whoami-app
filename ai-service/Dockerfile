# --- Builder ---
    FROM python:3.12-slim as builder
    WORKDIR /build
    COPY requirements.txt .
    RUN pip install --no-cache-dir --prefix=/install -r requirements.txt
    
    # --- Runtime ---
    FROM python:3.12-slim
    RUN useradd -m -u 1000 ops
    WORKDIR /app
    COPY --from=builder /install /usr/local
    COPY . . 
    
    USER ops
    EXPOSE 8001
    CMD ["uvicorn", "ai:app", "--host", "0.0.0.0", "--port", "8001"]