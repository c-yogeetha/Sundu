package com.sundu.api.auth;

import jakarta.servlet.http.HttpServletResponse;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.web.csrf.CsrfToken;
import java.time.Duration;
import java.util.Map;

@RestController @RequestMapping("/api/auth")
public class AuthController {
    public record RegisterRequest(@NotBlank @Size(max=80) String name,@NotBlank @Email @Size(max=254) String email,@NotBlank @Size(min=8,max=72) String password){}
    public record LoginRequest(@NotBlank @Email String email,@NotBlank String password){}
    private final UserRepository users; private final PasswordEncoder passwords; private final JwtService jwt; private final boolean secure;
    public AuthController(UserRepository users,PasswordEncoder passwords,JwtService jwt,@Value("${sundu.auth.cookie-secure:false}") boolean secure){this.users=users;this.passwords=passwords;this.jwt=jwt;this.secure=secure;}
    @GetMapping("/csrf") Map<String,String> csrf(CsrfToken token){return Map.of("token",token.getToken());}
    @PostMapping("/register") ResponseEntity<?> register(@Valid @RequestBody RegisterRequest r){String email=r.email().trim().toLowerCase();if(users.findByEmailIgnoreCase(email).isPresent())return ResponseEntity.status(409).body(Map.of("error","An account with this email already exists"));User u=users.save(new User(r.name().trim(),email,passwords.encode(r.password())));return loginResponse(u);}
    @PostMapping("/login") ResponseEntity<?> login(@Valid @RequestBody LoginRequest r){User u=users.findByEmailIgnoreCase(r.email().trim()).orElse(null);if(u==null||!passwords.matches(r.password(),u.passwordHash))return ResponseEntity.status(401).body(Map.of("error","Email or password is incorrect"));return loginResponse(u);}
    @PostMapping("/logout") ResponseEntity<?> logout(){return ResponseEntity.ok().header(HttpHeaders.SET_COOKIE,cookie("",0).toString()).body(Map.of("message","Signed out"));}
    @GetMapping("/me") ResponseEntity<?> me(Authentication auth){if(auth==null||!(auth.getPrincipal() instanceof CurrentUser u))return ResponseEntity.status(401).body(Map.of("error","Not signed in"));return ResponseEntity.ok(Map.of("id",u.id(),"name",u.name(),"email",u.email()));}
    private ResponseEntity<?> loginResponse(User u){return ResponseEntity.ok().header(HttpHeaders.SET_COOKIE,cookie(jwt.issue(u),604800).toString()).body(Map.of("id",u.id,"name",u.name,"email",u.email));}
    private ResponseCookie cookie(String value,long age){return ResponseCookie.from("SUNDU_SESSION",value).httpOnly(true).secure(secure).sameSite("Lax").path("/").maxAge(Duration.ofSeconds(age)).build();}
}
