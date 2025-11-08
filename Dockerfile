# Balanced Docker image: Alpine + nginx + supervisor (~180MB)
# Multi-stage build to keep image size minimal

# builder stage
FROM python:3.11-alpine AS builder

# install build dependencies (gcc, g++, etc.)
RUN apk add --no-cache \
    gcc \
    musl-dev \
    libffi-dev \
    python3-dev

# create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# install python dependencies
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /tmp/requirements.txt

# cleanup to reduce size
RUN find /opt/venv -type d -name "tests" -o -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true && \
    find /opt/venv -type f -name "*.pyc" -o -name "*.pyo" -delete && \
    find /opt/venv -name "*.so" -type f -exec strip --strip-unneeded {} \; 2>/dev/null || true

# runtime stage
FROM python:3.11-alpine

USER root

# install runtime dependencies: nginx, supervisor, curl
# note: build tools (gcc/g++) are NOT included here - this saves ~250MB
RUN apk add --no-cache \
    nginx \
    supervisor \
    curl && \
    rm -rf /var/cache/apk/*

# copy python environment from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# create directory structure
RUN mkdir -p /deploy/app /deploy/src /deploy/outputs && \
    chmod 777 /deploy/outputs

# copy application files
COPY app /deploy/app
COPY src /deploy/src
COPY config/nginx.conf /etc/nginx/http.d/artisan.conf
COPY config/supervisord.conf /etc/supervisor/conf.d/supervisord.conf
COPY config/entrypoint.sh /entrypoint.sh

# configure nginx and entrypoint
RUN rm -f /etc/nginx/http.d/default.conf && \
    echo "daemon off;" >> /etc/nginx/nginx.conf && \
    chmod +x /entrypoint.sh

# environment variables
ENV ARTISAN_APP_PATH=/deploy/src \
    ARTISAN_PORT=5001 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /deploy/app

EXPOSE 80

# health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost/health || exit 1

# Start via entrypoint (creates log dirs + starts supervisor)
ENTRYPOINT ["/entrypoint.sh"]

