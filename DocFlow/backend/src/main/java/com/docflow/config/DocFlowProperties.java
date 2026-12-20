package com.docflow.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.util.List;

/** Propriedades da aplicação (prefixo {@code docflow}). Veja application.yml. */
@ConfigurationProperties(prefix = "docflow")
public record DocFlowProperties(
        Jwt jwt,
        String agentKey,
        String storageRoot,
        List<String> corsAllowedOrigins,
        String timezone,
        int engineOfflineAfterMinutes,
        Admin admin) {

    public record Jwt(String secret, long expirationMinutes) {
    }

    public record Admin(String username, String password) {
    }
}
