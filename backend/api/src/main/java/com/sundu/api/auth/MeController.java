package com.sundu.api.auth;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import java.util.Map;
@RestController @RequestMapping("/api/me")
public class MeController {
 @GetMapping Map<String,Object> me(Authentication auth){CurrentUser u=(CurrentUser)auth.getPrincipal();return Map.of("id",u.id(),"name",u.name(),"email",u.email());}
}
