package com.sundu.api.media;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.*;

class VideoProbeServiceTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void acceptsAContainerWithAValidVideoStream() throws Exception {
        String json = """
                {
                  "streams": [{"codec_type":"video","width":1920,"height":1080}],
                  "format": {"duration":"42.125"}
                }
                """;

        assertEquals(new BigDecimal("42.125"), VideoProbeService.parseDuration(json, mapper));
    }

    @Test
    void rejectsAudioOnlyFilesEvenWhenTheyHaveDuration() {
        String json = """
                {
                  "streams": [{"codec_type":"audio","channels":2}],
                  "format": {"duration":"42.125"}
                }
                """;

        assertThrows(IOException.class, () -> VideoProbeService.parseDuration(json, mapper));
    }

    @Test
    void rejectsFilesWithoutAUsableVideoResolution() {
        String json = """
                {
                  "streams": [{"codec_type":"video","width":0,"height":0}],
                  "format": {"duration":"42.125"}
                }
                """;

        assertThrows(IOException.class, () -> VideoProbeService.parseDuration(json, mapper));
    }

    @Test
    void rejectsVideoStreamsAboveTheSupported4KPixelLimit() {
        String json = """
                {
                  "streams": [{"codec_type":"video","width":8192,"height":8192}],
                  "format": {"duration":"42.125"}
                }
                """;

        IOException error = assertThrows(IOException.class, () -> VideoProbeService.parseDuration(json, mapper));
        assertTrue(error.getMessage().contains("4K"));
    }

    @Test
    void rejectsMissingOrInvalidDuration() {
        String json = """
                {
                  "streams": [{"codec_type":"video","width":1280,"height":720}],
                  "format": {"duration":"N/A"}
                }
                """;

        assertThrows(IOException.class, () -> VideoProbeService.parseDuration(json, mapper));
    }
}
