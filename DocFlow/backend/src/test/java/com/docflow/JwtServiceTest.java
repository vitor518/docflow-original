package com.docflow;

import com.docflow.config.DocFlowProperties;
import com.docflow.security.JwtService;
import org.junit.jupiter.api.Test;

import java.time.Instant;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class JwtServiceTest {

    private static DocFlowProperties props(String secret) {
        return new DocFlowProperties(new DocFlowProperties.Jwt(secret, 60), "k", "./data",
                List.of(), "America/Sao_Paulo", 5, new DocFlowProperties.Admin("admin", "x"));
    }

    @Test
    void geraEValidaToken() {
        JwtService jwt = new JwtService(props("0123456789012345678901234567890123456789"));
        String token = jwt.generate("maria", Instant.now());
        assertEquals("maria", jwt.validate(token).orElseThrow());
    }

    @Test
    void rejeitaTokenAdulteradoOuExpirado() {
        JwtService jwt = new JwtService(props("0123456789012345678901234567890123456789"));
        String token = jwt.generate("maria", Instant.now());
        assertTrue(jwt.validate(token + "x").isEmpty());
        assertTrue(jwt.validate(jwt.generate("maria", Instant.now().minusSeconds(7200))).isEmpty());
        assertTrue(jwt.validate("lixo").isEmpty());
    }

    @Test
    void tokenAssinadoComOutroSegredoEInvalido() {
        JwtService a = new JwtService(props("AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"));
        JwtService b = new JwtService(props("BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB"));
        assertTrue(b.validate(a.generate("x", Instant.now())).isEmpty());
    }

    @Test
    void segredoCurtoImpedeInicializacao() {
        assertThrows(IllegalStateException.class, () -> new JwtService(props("curto")));
        assertThrows(IllegalStateException.class, () -> new JwtService(props("")));
    }
}
