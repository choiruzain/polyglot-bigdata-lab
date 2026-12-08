# Small official Python image matching the version we test with
FROM python:3.12-slim

# Don't write .pyc files; print logs straight away (no buffering)
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Copy requirements first: this layer (and the slow pip install) is cached
# and only rebuilt when requirements.txt changes, not on every code change
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Now copy the application code
COPY app ./app

# Run as an unprivileged user, not root
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
# 0.0.0.0 = listen on all interfaces, so the published port works from the host
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
