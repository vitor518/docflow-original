package com.docflow;

import com.docflow.service.LoginAttemptService;
import com.docflow.service.TooManyAttemptsException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;

/** F-005: o bloqueio de login não pode ser usado para trancar a conta de outra pessoa nem ser "zerado" por inundação. */
class LoginAttemptServiceTest {

    @Test
    void bloqueiaSoACombinacaoUsuarioEIpDepoisDe5Falhas() {
        LoginAttemptService s = new LoginAttemptService();
        for (int i = 0; i < 5; i++) {
            assertDoesNotThrow(() -> s.checkAllowed("ana", "10.0.0.1"));
            s.recordFailure("ana", "10.0.0.1");
        }
        assertThrows(TooManyAttemptsException.class, () -> s.checkAllowed("ana", "10.0.0.1"));
        // o dono da conta, de outro IP, NÃO é bloqueado por quem erra a senha dele de fora (antes era: DoS)
        assertDoesNotThrow(() -> s.checkAllowed("ana", "10.0.0.2"));
        assertDoesNotThrow(() -> s.checkAllowed("bruno", "10.0.0.1"));
    }

    @Test
    void loginComSucessoLimpaACombinacao() {
        LoginAttemptService s = new LoginAttemptService();
        for (int i = 0; i < 4; i++) {
            s.recordFailure("ana", "10.0.0.1");
        }
        s.reset("ana", "10.0.0.1");
        for (int i = 0; i < 4; i++) {
            s.recordFailure("ana", "10.0.0.1");
        }
        assertDoesNotThrow(() -> s.checkAllowed("ana", "10.0.0.1"));
    }

    @Test
    void ipQueTestaMuitosUsuariosEBloqueado() {
        LoginAttemptService s = new LoginAttemptService(20, 100, java.time.Clock.systemUTC());
        for (int i = 0; i < 20; i++) {
            s.recordFailure("usuario" + i, "203.0.113.9");   // um usuário diferente a cada tentativa
        }
        assertThrows(TooManyAttemptsException.class, () -> s.checkAllowed("qualquer", "203.0.113.9"));
        assertDoesNotThrow(() -> s.checkAllowed("qualquer", "198.51.100.7"));
    }

    @Test
    void freioDeEmergenciaPorUsuarioContraAtaqueDistribuido() {
        LoginAttemptService s = new LoginAttemptService(1000, 10, java.time.Clock.systemUTC());
        for (int i = 0; i < 10; i++) {
            s.recordFailure("admin", "198.51.100." + i);     // IPs diferentes, mesmo alvo
        }
        assertThrows(TooManyAttemptsException.class, () -> s.checkAllowed("admin", "192.0.2.1"));
    }

    @Test
    void inundacaoDeChavesNaoLiberaOAlvoQueContinuaSendoTestado() {
        LoginAttemptService s = new LoginAttemptService(Integer.MAX_VALUE, Integer.MAX_VALUE, java.time.Clock.systemUTC());
        for (int i = 0; i < 5; i++) {
            s.recordFailure("admin", "10.9.9.9");
        }
        // o atacante gera muito mais chaves do que o limite de memória E continua tentando a conta alvo.
        // Antes, passar de 10.000 chaves apagava TODOS os bloqueios; agora só sai o menos recentemente usado.
        for (int i = 0; i < 60_000; i++) {
            s.recordFailure("fake" + i, "10.8." + (i % 250) + "." + (i % 200));
            if (i % 1000 == 0) {
                assertThrows(TooManyAttemptsException.class, () -> s.checkAllowed("admin", "10.9.9.9"));
            }
        }
        assertThrows(TooManyAttemptsException.class, () -> s.checkAllowed("admin", "10.9.9.9"));
    }
}
