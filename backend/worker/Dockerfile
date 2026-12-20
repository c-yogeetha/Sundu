FROM python:3.12-slim
WORKDIR /app
# The detector preprocessing pipeline uses ffprobe and ffmpeg before ONNX inference.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY worker_daemon.py result_contract.py onnx_detector.py video_inference.py ./
COPY models/best.onnx ./models/best.onnx
RUN groupadd --system --gid 10001 sundu \
    && useradd --system --uid 10001 --gid 10001 --create-home --home-dir /home/sundu --shell /usr/sbin/nologin sundu \
    && mkdir -p /storage \
    && chown -R 10001:10001 /storage \
    && chmod -R a+rX /app
ENV HOME=/home/sundu
ENV MALLOC_ARENA_MAX=2
ENV OMP_NUM_THREADS=1
ENV OPENBLAS_NUM_THREADS=1
USER 10001:10001
CMD ["python", "worker_daemon.py"]
