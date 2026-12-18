# Internship & Career Portal (ICP): Flask application image.
# Build:  docker build -t icp-app .
# Run the full stack (app + MySQL) with docker compose; see README "Run with Docker".
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Unprivileged runtime user.
RUN useradd --create-home --uid 10001 icp

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY src ./src

# Résumé PDFs live here; docker-compose mounts a named volume on this path.
RUN mkdir -p /app/uploads/resumes && chown -R icp:icp /app/uploads

USER icp

# Production mode: the app refuses to start without a strong SECRET_KEY.
ENV APP_ENV=production \
    UPLOAD_FOLDER=/app/uploads/resumes

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/login', timeout=4)"

CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", \
     "--access-logfile", "-", "src.app:app"]
