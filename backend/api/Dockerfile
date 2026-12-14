FROM eclipse-temurin:25-jdk AS build
WORKDIR /workspace
COPY backend/api/ ./
RUN chmod +x ./gradlew && ./gradlew bootJar --no-daemon

FROM eclipse-temurin:21-jre
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg python3 python3-venv \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=build /workspace/build/libs/*.jar /app/app.jar
COPY backend/worker/worker_daemon.py backend/worker/result_contract.py /app/worker/

RUN python3 -m venv /opt/worker-venv \
    && /opt/worker-venv/bin/pip install --no-cache-dir \
        "boto3==1.42.8" \
        "psycopg[binary]==3.3.2" \
        "psycopg-pool>=3.2,<4"

ENV PATH="/opt/worker-venv/bin:${PATH}"
ENV JAVA_TOOL_OPTIONS="-Xms64m -Xmx220m -XX:MaxMetaspaceSize=112m -XX:ReservedCodeCacheSize=24m -Xss512k -XX:ActiveProcessorCount=1 -XX:+UseSerialGC"
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
