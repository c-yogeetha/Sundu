package com.sundu.api.media;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

@Component
public class VideoProbeService {
    private static final long TIMEOUT_SECONDS = 12;
    private static final long MAX_VIDEO_PIXELS = 3840L * 2160L;
    private static final int MAX_VIDEO_DIMENSION = 4096;

    private final ObjectMapper mapper;

    public VideoProbeService(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public BigDecimal probeDuration(Path path) throws IOException {
        Process process = new ProcessBuilder(
                "ffprobe",
                "-v", "error",
                "-show_entries", "stream=codec_type,width,height:format=duration",
                "-of", "json",
                path.toString()
        ).redirectErrorStream(false).start();

        try {
            if (!process.waitFor(TIMEOUT_SECONDS, TimeUnit.SECONDS)) {
                process.destroyForcibly();
                throw new IOException("Video probing timed out");
            }

            String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
            if (process.exitValue() != 0) {
                String detail = new String(process.getErrorStream().readAllBytes(), StandardCharsets.UTF_8);
                throw new IOException(detail.isBlank() ? "ffprobe could not read the file" : "ffprobe rejected the file");
            }
            return parseDuration(output, mapper);
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            process.destroyForcibly();
            throw new IOException("Video probing was interrupted", exception);
        } finally {
            if (process.isAlive()) {
                process.destroyForcibly();
            }
        }
    }

    static BigDecimal parseDuration(String output, ObjectMapper mapper) throws IOException {
        JsonNode root;
        try {
            root = mapper.readTree(output);
        } catch (Exception exception) {
            throw new IOException("ffprobe returned invalid metadata", exception);
        }

        JsonNode streams = root.path("streams");
        boolean hasVideoStream = false;
        if (streams.isArray()) {
            for (JsonNode stream : streams) {
                int width = stream.path("width").asInt(0);
                int height = stream.path("height").asInt(0);
                if ("video".equals(stream.path("codec_type").asText())
                        && width > 0 && height > 0) {
                    if (width > MAX_VIDEO_DIMENSION || height > MAX_VIDEO_DIMENSION
                            || (long) width * height > MAX_VIDEO_PIXELS) {
                        throw new IOException("The video resolution exceeds the supported 4K limit");
                    }
                    hasVideoStream = true;
                    break;
                }
            }
        }
        if (!hasVideoStream) {
            throw new IOException("The uploaded file does not contain a valid video stream");
        }

        String duration = root.path("format").path("duration").asText("");
        if (duration.isBlank() || "N/A".equalsIgnoreCase(duration)) {
            throw new IOException("The video duration is unavailable");
        }

        try {
            return new BigDecimal(duration);
        } catch (NumberFormatException exception) {
            throw new IOException("The video duration is invalid", exception);
        }
    }
}
