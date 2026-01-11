# Use AWS Lambda Python base image
FROM public.ecr.aws/lambda/python:3.13

# Install system dependencies (ffmpeg for pydub)
# Enable EPEL and install ffmpeg
RUN dnf install -y https://dl.fedoraproject.org/pub/epel/epel-release-latest-9.noarch.rpm && \
    dnf install -y ffmpeg && \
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
