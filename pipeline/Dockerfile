# MARS analysis pipeline container.
# Ubuntu 24.04 gives Python 3.12 (system). deadsnakes provides 3.9.
# Three Python contexts:
#   - server  (3.12, minimal: fastapi + uvicorn) -> runs the HTTP API
#   - pose2d_py312 (3.12) -> stages 1 & 3
#   - poseformer_py39 (3.9) -> stage 2
# The server shells out to the orchestrator, which uses the two analysis venvs.

FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

# --- System dependencies ---
# software-properties-common: for add-apt-repository
# ffmpeg / libgl1 / libglib2.0-0: OpenCV + video decoding need these
RUN apt-get update && apt-get install -y --no-install-recommends \
        software-properties-common \
        curl \
        ca-certificates \
        ffmpeg \
        libgl1 \
        libglib2.0-0 \
        python3.12 \
        python3.12-venv \
        python3.12-dev \
    && add-apt-repository -y ppa:deadsnakes/ppa \
    && apt-get update && apt-get install -y --no-install-recommends \
        python3.9 \
        python3.9-venv \
        python3.9-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# --- Copy project code ---
# (Assumes the build context is the pipeline/ folder.)
COPY . /app

# --- Build the three venvs ---
# 1. pose2d_py312 (stages 1 & 3)
RUN python3.12 -m venv /app/.venvs/pose2d_py312 \
    && /app/.venvs/pose2d_py312/bin/python -m pip install --upgrade pip \
    && /app/.venvs/pose2d_py312/bin/python -m pip install \
        -r /app/requirements/requirements_pose2d_py312.txt \
    && /app/.venvs/pose2d_py312/bin/python -m pip install --no-deps \
        pose2sim==0.10.27

# 2. poseformer_py39 (stage 2)
RUN python3.9 -m venv /app/.venvs/poseformer_py39 \
    && /app/.venvs/poseformer_py39/bin/python -m pip install --upgrade pip \
    && /app/.venvs/poseformer_py39/bin/python -m pip install \
        -r /app/requirements/requirements_poseformer_py39.txt

# 3. server (minimal: fastapi + uvicorn + python-multipart for uploads)
RUN python3.12 -m venv /app/.venvs/server \
    && /app/.venvs/server/bin/python -m pip install --upgrade pip \
    && /app/.venvs/server/bin/python -m pip install \
        "fastapi>=0.115" "uvicorn[standard]>=0.30" "python-multipart>=0.0.9"

# --- Tell the analysis scripts where the venvs are (Linux paths) ---
ENV POSE2D_PYTHON=/app/.venvs/pose2d_py312/bin/python
ENV POSEFORMER_PYTHON=/app/.venvs/poseformer_py39/bin/python

EXPOSE 9000

# Run the server (in its own venv) with uvicorn.
CMD ["/app/.venvs/server/bin/python", "-m", "uvicorn", "server:app", \
     "--host", "0.0.0.0", "--port", "9000"]
