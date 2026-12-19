package com.sundu.api.storage;

import jakarta.annotation.PreDestroy;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import software.amazon.awssdk.auth.credentials.AwsBasicCredentials;
import software.amazon.awssdk.auth.credentials.StaticCredentialsProvider;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.S3Configuration;
import software.amazon.awssdk.services.s3.model.CopyObjectRequest;
import software.amazon.awssdk.services.s3.model.DeleteObjectRequest;
import software.amazon.awssdk.services.s3.model.GetObjectRequest;
import software.amazon.awssdk.services.s3.model.HeadObjectRequest;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;
import software.amazon.awssdk.services.s3.presigner.S3Presigner;
import software.amazon.awssdk.services.s3.presigner.model.GetObjectPresignRequest;
import software.amazon.awssdk.services.s3.presigner.model.PutObjectPresignRequest;

import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

@Service
public class R2ObjectStorage {
    private final String bucket;
    private final boolean enabled;
    private final S3Client s3;
    private final S3Presigner presigner;

    public R2ObjectStorage(
            @Value("${sundu.storage.mode:local}") String mode,
            @Value("${sundu.r2.endpoint:}") String endpoint,
            @Value("${sundu.r2.region:auto}") String region,
            @Value("${sundu.r2.access-key-id:}") String accessKey,
            @Value("${sundu.r2.secret-access-key:}") String secretKey,
            @Value("${sundu.r2.bucket:}") String bucket) {
        this.bucket = bucket;
        this.enabled = "r2".equalsIgnoreCase(mode);
        if (!enabled) {
            this.s3 = null;
            this.presigner = null;
            return;
        }
        if (endpoint.isBlank() || accessKey.isBlank() || secretKey.isBlank() || bucket.isBlank()) {
            throw new IllegalStateException("R2 storage is enabled but one or more R2 settings are missing");
        }

        var credentials = StaticCredentialsProvider.create(AwsBasicCredentials.create(accessKey, secretKey));
        var endpointUri = java.net.URI.create(endpoint);
        var serviceConfig = S3Configuration.builder().pathStyleAccessEnabled(true).build();
        this.s3 = S3Client.builder()
                .endpointOverride(endpointUri)
                .region(Region.of(region))
                .credentialsProvider(credentials)
                .serviceConfiguration(serviceConfig)
                .build();
        this.presigner = S3Presigner.builder()
                .endpointOverride(endpointUri)
                .region(Region.of(region))
                .credentialsProvider(credentials)
                .serviceConfiguration(serviceConfig)
                .build();
    }

    public boolean isEnabled() {
        return enabled;
    }

    public String presignPut(String key, String contentType, Duration lifetime) {
        requireEnabled();
        var object = software.amazon.awssdk.services.s3.model.PutObjectRequest.builder()
                .bucket(bucket)
                .key(key)
                .contentType(contentType)
                .build();
        var request = PutObjectPresignRequest.builder()
                .signatureDuration(lifetime)
                .putObjectRequest(object)
                .build();
        return presigner.presignPutObject(request).url().toString();
    }

    public String presignGet(String key, Duration lifetime) {
        requireEnabled();
        var object = GetObjectRequest.builder().bucket(bucket).key(key).build();
        var request = GetObjectPresignRequest.builder()
                .signatureDuration(lifetime)
                .getObjectRequest(object)
                .build();
        return presigner.presignGetObject(request).url().toString();
    }

    public long sizeOf(String key) {
        requireEnabled();
        return s3.headObject(HeadObjectRequest.builder().bucket(bucket).key(key).build()).contentLength();
    }

    public Path downloadToTemp(String key) throws IOException {
        requireEnabled();
        Path target = Files.createTempFile("sundu-upload-", ".video");
        try (var input = s3.getObject(GetObjectRequest.builder().bucket(bucket).key(key).build())) {
            Files.copy(input, target, java.nio.file.StandardCopyOption.REPLACE_EXISTING);
            return target;
        } catch (Exception exception) {
            Files.deleteIfExists(target);
            if (exception instanceof IOException io) throw io;
            throw new IOException("Could not download the uploaded video from R2", exception);
        }
    }

    public void copy(String sourceKey, String destinationKey) {
        requireEnabled();
        String copySource = URLEncoder.encode(bucket + "/" + sourceKey, StandardCharsets.UTF_8)
                .replace("%2F", "/")
                .replace("+", "%20");
        s3.copyObject(CopyObjectRequest.builder()
                .copySource(copySource)
                .bucket(bucket)
                .key(destinationKey)
                .build());
    }

    public void uploadFromFile(String key, Path source, String contentType) {
        requireEnabled();
        s3.putObject(PutObjectRequest.builder()
                        .bucket(bucket)
                        .key(key)
                        .contentType(contentType)
                        .build(),
                RequestBody.fromFile(source));
    }

    public void delete(String key) {
        requireEnabled();
        s3.deleteObject(DeleteObjectRequest.builder().bucket(bucket).key(key).build());
    }

    private void requireEnabled() {
        if (!enabled || s3 == null || presigner == null) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
                    "Cloud video storage is not configured for this deployment");
        }
    }

    @PreDestroy
    void close() {
        if (s3 != null) s3.close();
        if (presigner != null) presigner.close();
    }
}
