package com.docflow.config;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

import java.util.Arrays;

/**
 * Impede subir com configuração insegura conhecida:
 *  - perfil "dev" (credenciais públicas no README) apontando para um banco que não seja o H2 local;
 *  - PostgreSQL sem senha.
 */
@Component
public class StartupSafetyCheck {

    public StartupSafetyCheck(Environment env) {
        String url = env.getProperty("spring.datasource.url", "");
        boolean dev = Arrays.asList(env.getActiveProfiles()).contains("dev");
        if (dev && !url.startsWith("jdbc:h2:")) {
            throw new IllegalStateException("O perfil 'dev' usa credenciais conhecidas e só pode rodar com o H2 local. "
                    + "Remova SPRING_PROFILES_ACTIVE=dev em produção.");
        }
        String password = env.getProperty("spring.datasource.password", "");
        if (url.startsWith("jdbc:postgresql:") && password.isBlank()) {
            throw new IllegalStateException("DB_PASSWORD é obrigatório (não há senha padrão do banco).");
        }
    }
}
