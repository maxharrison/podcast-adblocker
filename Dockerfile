# Use AWS Lambda Python base image
FROM public.ecr.aws/lambda/python:3.13

# Install system dependencies (ffmpeg for pydub)
# Amazon Linux 2023 has ffmpeg in the standard repos
RUN dnf install -y tar gzip xz && \
    curl -L https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-amd64-static.tar.xz -o /tmp/ffmpeg.tar.xz && \
    tar -xf /tmp/ffmpeg.tar.xz -C /tmp && \
    mv /tmp/ffmpeg-*-amd64-static/ffmpeg /usr/local/bin/ && \
    mv /tmp/ffmpeg-*-amd64-static/ffprobe /usr/local/bin/ && \
    rm -rf /tmp/ffmpeg* && \
    dnf clean all

# Install UV using the installer script
RUN curl -LsSf https://astral.sh/uv/install.sh | sh && \
    mv /root/.local/bin/uv /usr/local/bin/ && \
    mv /root/.local/bin/uvx /usr/local/bin/

# Set working directory to Lambda task root
WORKDIR ${LAMBDA_TASK_ROOT}

# Copy project files
COPY pyproject.toml ./
COPY uv.lock* ./

# Install dependencies directly to Lambda task root (not in a venv)
# Lambda needs packages in site-packages or the task root itself
RUN uv export --no-dev --no-hashes > requirements.txt && \
    uv pip install --system --no-cache -r requirements.txt && \
    rm requirements.txt

# Copy source code
COPY src/ ./src/

# Set the Lambda handler
CMD ["src.lambda_handler.lambda_handler"]
