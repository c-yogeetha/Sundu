FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py worker_daemon.py result_contract.py ./
CMD ["python", "worker_daemon.py"]
