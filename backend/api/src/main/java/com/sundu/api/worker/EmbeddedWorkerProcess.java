package com.sundu.api.worker;

import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.SmartLifecycle;
import org.springframework.stereotype.Component;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

/**
 * Runs the existing PostgreSQL-polling Python worker as a supervised child
 * process inside the free API web-service container. This keeps the worker
 * process separate from the HTTP request threads without requiring a paid
 * Render background-worker instance.
 *
 * Enable only with WORKER_MODE=embedded. Local Compose continues to run its
 * own worker container with WORKER_MODE=daemon.
 */
@Component
@ConditionalOnProperty(prefix = "sundu.worker", name = "mode", havingValue = "embedded")
public class EmbeddedWorkerProcess implements SmartLifecycle {
    private static final Logger log = LoggerFactory.getLogger(EmbeddedWorkerProcess.class);
    private final String pythonExecutable;
    private final String scriptPath;

    private volatile boolean running;
    private volatile Process child;
    private Thread supervisor;

    public EmbeddedWorkerProcess(
            @Value("${sundu.worker.python:python3}") String pythonExecutable,
            @Value("${sundu.worker.script:/app/worker/worker_daemon.py}") String scriptPath) {
        this.pythonExecutable = pythonExecutable;
        this.scriptPath = scriptPath;
    }

    @Override
    public synchronized void start() {
        if (running) return;
        running = true;
        supervisor = new Thread(this::supervise, "sundu-worker-supervisor");
        supervisor.setDaemon(true);
        supervisor.start();
        log.info("Embedded PostgreSQL worker supervisor started");
    }

    private void supervise() {
        while (running) {
            try {
                Process process = new ProcessBuilder(pythonExecutable, scriptPath)
                        .redirectErrorStream(true)
                        .start();
                child = process;
                if (!running) process.destroy();
                log.info("Started embedded Python worker (pid={})", process.pid());

                try (var reader = new BufferedReader(
                        new InputStreamReader(process.getInputStream(), StandardCharsets.UTF_8))) {
                    String line;
                    while ((line = reader.readLine()) != null) {
                        log.info("[sundu-worker] {}", line);
                    }
                }

                int exitCode = process.waitFor();
                child = null;
                if (running) {
                    log.error("Embedded Python worker exited with code {}; restarting in 5 seconds", exitCode);
                }
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
                break;
            } catch (Exception exception) {
                child = null;
                if (running) {
                    log.error("Could not start or supervise the embedded Python worker", exception);
                }
            }

            if (running) {
                try {
                    Thread.sleep(5_000);
                } catch (InterruptedException exception) {
                    Thread.currentThread().interrupt();
                    break;
                }
            }
        }
        log.info("Embedded Python worker supervisor stopped");
    }

    /**
     * Signal an idle worker immediately after the API commits a new queue item.
     * SIGUSR1 wakes the Python event wait without introducing another HTTP port.
     */
    public void wake() {
        Process process = child;
        if (process == null || !process.isAlive()) return;
        try {
            Process signal = new ProcessBuilder(
                    "/bin/sh", "-c", "kill -USR1 " + process.pid())
                    .redirectErrorStream(true)
                    .start();
            if (!signal.waitFor(2, TimeUnit.SECONDS) || signal.exitValue() != 0) {
                log.warn("Could not signal the embedded worker; it will discover the job on its next poll");
            }
        } catch (Exception exception) {
            log.warn("Could not wake the embedded worker; it will discover the job on its next poll", exception);
        }
    }

    @Override
    public synchronized void stop() {
        running = false;
        Process process = child;
        if (process != null && process.isAlive()) {
            process.destroy(); // Sends SIGTERM; the worker finishes its current job before exiting.
            try {
                if (!process.waitFor(20, TimeUnit.SECONDS)) {
                    log.warn("Embedded worker did not stop gracefully; forcing process termination");
                    process.destroyForcibly();
                }
            } catch (InterruptedException exception) {
                Thread.currentThread().interrupt();
                process.destroyForcibly();
            }
        }
        if (supervisor != null) supervisor.interrupt();
    }

    @PreDestroy
    public void shutdown() {
        stop();
    }

    @Override
    public boolean isRunning() {
        return running;
    }

    @Override
    public boolean isAutoStartup() {
        return true;
    }

    @Override
    public int getPhase() {
        return 0;
    }
}
