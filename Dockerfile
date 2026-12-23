# Dockerfile for School Suite Development
FROM frappe/bench:latest

# Install system dependencies
RUN apt-get update && apt-get install -y \
    git \
    mariadb-client \
    redis-tools \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

# Set up environment
ENV PYTHONUNBUFFERED=1

CMD ["sleep", "infinity"]
