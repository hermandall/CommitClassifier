# 1. Base Image - Lightweight Python 3.12
FROM python:3.12-slim

# 2. Set environment variables
# Evita che Python scriva file .pyc e bufferizzi l'output (per log in tempo reale)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/storage/huggingface \
    REPOS_PATH=/storage/repos \
    DATABASE_URL=sqlite:////storage/sql_app.db

# 3. Install system dependencies (git is required by GitPython)
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    && rm -rf /var/lib/apt/lists/*

# 4. Create a non-root user for security
RUN groupadd -g 1000 appuser && \
    useradd -u 1000 -g appuser -m -s /bin/bash appuser

# 5. Set working directory
WORKDIR /app

# 6. Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# 7. Create storage directory and set permissions
RUN mkdir -p /storage && chown -R appuser:appuser /storage

# 8. Copy application code
COPY --chown=appuser:appuser app/ ./app/

# 9. Switch to non-root user
USER appuser

# 10. Expose the API port
EXPOSE 8000

# 11. Healthcheck (per dimostrare maturità DevOps)
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/docs || exit 1

# 12. Run the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
