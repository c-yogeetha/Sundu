package com.sundu.api.auth;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Base64;
import java.util.UUID;

@Service
public class JwtService {
    private final byte[] secret;
    private final long sessionTtlSeconds;

    public JwtService(
            @Value("${sundu.auth.jwt-secret}") String secret,
            @Value("${sundu.auth.session-ttl-seconds:2592000}") long sessionTtlSeconds
    ) {
        this.secret = secret.getBytes(StandardCharsets.UTF_8);
        if (this.secret.length < 32) {
            throw new IllegalStateException("JWT_SECRET must contain at least 32 characters");
        }
        if (sessionTtlSeconds < 300 || sessionTtlSeconds > 2_592_000) {
            throw new IllegalStateException("Session TTL must be between 5 minutes and 30 days");
        }
        this.sessionTtlSeconds = sessionTtlSeconds;
    }
    public String issue(User user) {
        long exp=Instant.now().plusSeconds(sessionTtlSeconds).getEpochSecond();
        String header=enc("{\"alg\":\"HS256\",\"typ\":\"JWT\"}");
        String payload=enc("{\"sub\":\""+user.id+"\",\"exp\":"+exp+"}");
        String body=header+"."+payload; return body+"."+sign(body);
    }
    public UUID verify(String token) {
        try {
            String[] parts=token.split("\\."); if(parts.length!=3) return null;
            String body=parts[0]+"."+parts[1]; if(!java.security.MessageDigest.isEqual(sign(body).getBytes(StandardCharsets.UTF_8),parts[2].getBytes(StandardCharsets.UTF_8))) return null;
            String payload=new String(Base64.getUrlDecoder().decode(parts[1]),StandardCharsets.UTF_8);
            java.util.regex.Matcher sub=java.util.regex.Pattern.compile("\\\"sub\\\":\\\"([0-9a-fA-F-]{36})\\\"").matcher(payload);
            java.util.regex.Matcher exp=java.util.regex.Pattern.compile("\\\"exp\\\":(\\d+)").matcher(payload);
            if(!sub.find()||!exp.find()||Long.parseLong(exp.group(1))<Instant.now().getEpochSecond()) return null;
            return UUID.fromString(sub.group(1));
        } catch(Exception e){return null;}
    }
    private String sign(String value){try{Mac mac=Mac.getInstance("HmacSHA256");mac.init(new SecretKeySpec(secret,"HmacSHA256"));return Base64.getUrlEncoder().withoutPadding().encodeToString(mac.doFinal(value.getBytes(StandardCharsets.UTF_8)));}catch(Exception e){throw new IllegalStateException(e);}}
    private String enc(String value){return Base64.getUrlEncoder().withoutPadding().encodeToString(value.getBytes(StandardCharsets.UTF_8));}
}
