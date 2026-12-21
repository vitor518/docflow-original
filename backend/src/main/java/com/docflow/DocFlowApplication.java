package com.docflow;

import com.docflow.config.DocFlowProperties;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
@EnableConfigurationProperties(DocFlowProperties.class)
public class DocFlowApplication {

    public static void main(String[] args) {
        SpringApplication.run(DocFlowApplication.class, args);
    }
}
