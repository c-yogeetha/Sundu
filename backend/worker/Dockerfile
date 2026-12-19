FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py worker_daemon.py result_contract.py onnx_detector.py video_inference.py ./
COPY models/best.onnx ./models/best.onnx
CMD ["python", "worker_daemon.py"]
