# FROM python:3.11-slim

# RUN apt-get update \
#     && apt-get install -y --no-install-recommends ffmpeg curl \
#     && rm -rf /var/lib/apt/lists/*

# # Install UV
# COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

# WORKDIR /app

# # Copy project files
# COPY pyproject.toml ./
# COPY uv.lock* ./

# # Install dependencies
# RUN uv sync --frozen

# # Copy source code
# COPY source/ ./source/

# CMD ["uv", "run", "python", "-m", "source.main"]
