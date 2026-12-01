package com.sundu.api.auth;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
import java.io.IOException;
import java.util.List;

@Component
public class JwtCookieFilter extends OncePerRequestFilter {
    private final JwtService jwt; private final UserRepository users;
    public JwtCookieFilter(JwtService jwt,UserRepository users){this.jwt=jwt;this.users=users;}
    @Override protected void doFilterInternal(HttpServletRequest req,HttpServletResponse res,FilterChain chain)throws ServletException,IOException{
        if(req.getCookies()!=null) for(var cookie:req.getCookies()) if("SUNDU_SESSION".equals(cookie.getName())){
            var id=jwt.verify(cookie.getValue()); if(id!=null) users.findById(id).ifPresent(u->{var principal=new CurrentUser(u.id,u.name,u.email);var auth=new UsernamePasswordAuthenticationToken(principal,null,List.of());SecurityContextHolder.getContext().setAuthentication(auth);}); break;
        }
        chain.doFilter(req,res);
    }
}
