FROM eclipse-temurin:25-jdk AS build
WORKDIR /workspace
COPY backend/api/ ./
RUN chmod +x ./gradlew && ./gradlew bootJar --no-daemon

FROM eclipse-temurin:21-jre-noble
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg python3 python3-venv \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=build /workspace/build/libs/*.jar /app/app.jar
COPY backend/worker/worker_daemon.py backend/worker/result_contract.py /app/worker/
COPY backend/worker/onnx_detector.py backend/worker/video_inference.py /app/worker/
RUN mkdir -p /app/worker/models
COPY backend/worker/models/best.onnx /app/worker/models/best.onnx

RUN python3 -m venv /opt/worker-venv \
    && /opt/worker-venv/bin/pip install --no-cache-dir \
        "boto3==1.42.8" \
        "psycopg[binary]==3.3.2" \
        "psycopg-pool>=3.2,<4" \
        "numpy==2.1.3" \
        "onnxruntime==1.32.0" \
        "opencv-python-headless==4.14.0.94"

ENV PATH="/opt/worker-venv/bin:${PATH}"
ENV SUNDU_ONNX_MODEL_PATH="/app/worker/models/best.onnx"
ENV JAVA_TOOL_OPTIONS="-Xms24m -Xmx80m -XX:MaxMetaspaceSize=128m -XX:ReservedCodeCacheSize=32m -Xss256k -XX:ActiveProcessorCount=1 -XX:+UseSerialGC -XX:MaxDirectMemorySize=16m"
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
