# Stage 1: install the Python packages
FROM python:3.11-slim-bookworm AS builder
WORKDIR /build
COPY app/requirements.txt .
RUN pip install --no-cache-dir --target=/build/deps -r requirements.txt

# Stage 2: small runtime image with no shell, running as non-root
FROM gcr.io/distroless/python3-debian12:nonroot
WORKDIR /app
COPY --from=builder /build/deps /app/deps
COPY app/ /app/
ENV PYTHONPATH=/app/deps \
    PYTHONUNBUFFERED=1
EXPOSE 8080
USER nonroot
ENTRYPOINT ["/usr/bin/python3", "-m", "gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "--access-logfile", "-", "app:app"]