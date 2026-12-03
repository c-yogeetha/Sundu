package com.sundu.api;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class SunduApiApplication {

	public static void main(String[] args) {
		SpringApplication.run(SunduApiApplication.class, args);
	}

}
