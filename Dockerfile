# Multi-stage build for production NexusOps
FROM python:3.12-slim as builder

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create venv
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy requirements and source code
COPY pyproject.toml README.md /tmp/
COPY src /tmp/src
WORKDIR /tmp

# Install Python dependencies
RUN pip install --upgrade pip setuptools wheel && \
    pip install -e .

# Production stage
FROM python:3.12-slim

# Install runtime dependencies only
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy venv from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Create app user
RUN useradd -m -u 1000 nexusops

# Setup application directory
WORKDIR /app
RUN chown -R nexusops:nexusops /app

# Copy application code
COPY --chown=nexusops:nexusops . .

# Switch to app user
USER nexusops

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV LOG_LEVEL=INFO

# Expose port (for metrics/health checks if needed)
EXPOSE 8000

# Run the application
ENTRYPOINT ["python", "-m", "nexusops"]
CMD ["--mode", "orchestrator"]
