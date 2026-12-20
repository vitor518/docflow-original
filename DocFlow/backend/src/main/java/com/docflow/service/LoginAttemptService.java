package com.docflow.service;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Limita tentativas de login sem permitir que um desconhecido bloqueie a conta de outra pessoa.
 *
 * Três contadores independentes, todos em janela de 10 minutos:
 *  - (usuário + IP de origem): 5 falhas  -> bloqueia só aquela combinação (quem erra a senha não trava o dono da conta);
 *  - IP de origem:             {@code maxPerIp} falhas (padrão 60) -> segura quem testa muitos usuários/senhas;
 *  - usuário (qualquer IP):    {@code maxPerUser} falhas (padrão 100) -> freio de emergência contra ataque distribuído.
 *
 * O IP vem de {@code request.getRemoteAddr()}; atrás do nginx, {@code server.forward-headers-strategy: native}
 * resolve o X-Forwarded-For SOMENTE de proxies internos confiáveis.
 *
 * A memória é limitada (50 mil chaves): ao encher, remove primeiro o que já expirou e depois o menos recente.
 * (A versão anterior zerava TUDO ao passar de 10 mil chaves, o que liberava o ataque.)
 * Em memória: com 2+ instâncias do backend, trocar por tabela/Redis.
 */
@Service
public class LoginAttemptService {

    static final int MAX_PER_USER_AND_IP = 5;
    static final Duration WINDOW = Duration.ofMinutes(10);
    static final int MAX_TRACKED = 50_000;

    private final int maxPerIp;
    private final int maxPerUser;
    private final Clock clock;
    /** Ordem de acesso: o primeiro elemento é o menos recentemente usado. */
    private final Map<String, Deque<Instant>> failures = new LinkedHashMap<>(1024, 0.75f, true);

    @Autowired
    public LoginAttemptService(@Value("${docflow.login.max-per-ip:60}") int maxPerIp,
                               @Value("${docflow.login.max-per-user:100}") int maxPerUser) {
        this(maxPerIp, maxPerUser, Clock.systemUTC());
    }

    public LoginAttemptService(int maxPerIp, int maxPerUser, Clock clock) {
        this.maxPerIp = maxPerIp;
        this.maxPerUser = maxPerUser;
        this.clock = clock;
    }

    /** Construtor de conveniência (testes e uso simples). */
    public LoginAttemptService() {
        this(60, 100, Clock.systemUTC());
    }

    public synchronized void checkAllowed(String username, String ip) {
        Instant now = clock.instant();
        if (count(pairKey(username, ip), now) >= MAX_PER_USER_AND_IP
                || count(ipKey(ip), now) >= maxPerIp
                || count(userKey(username), now) >= maxPerUser) {
            throw new TooManyAttemptsException("Muitas tentativas. Tente novamente em alguns minutos.");
        }
    }

    public synchronized void recordFailure(String username, String ip) {
        Instant now = clock.instant();
        add(pairKey(username, ip), now);
        add(ipKey(ip), now);
        add(userKey(username), now);
        evictIfNeeded(now);
    }

    /** Login com sucesso: limpa só a combinação (usuário + IP). Os contadores de IP e de usuário continuam. */
    public synchronized void reset(String username, String ip) {
        failures.remove(pairKey(username, ip));
    }

    private int count(String key, Instant now) {
        Deque<Instant> q = failures.get(key);
        if (q == null) {
            return 0;
        }
        prune(q, now);
        return q.size();
    }

    private void add(String key, Instant now) {
        Deque<Instant> q = failures.computeIfAbsent(key, k -> new ArrayDeque<>());
        prune(q, now);
        q.addLast(now);
    }

    private void evictIfNeeded(Instant now) {
        if (failures.size() <= MAX_TRACKED) {
            return;
        }
        Instant limit = now.minus(WINDOW);
        Iterator<Map.Entry<String, Deque<Instant>>> it = failures.entrySet().iterator();
        while (it.hasNext()) {
            Deque<Instant> q = it.next().getValue();
            if (q.isEmpty() || q.peekLast().isBefore(limit)) {
                it.remove();
            }
        }
        it = failures.entrySet().iterator();
        while (failures.size() > MAX_TRACKED && it.hasNext()) {
            it.next();
            it.remove(); // o menos recentemente usado
        }
    }

    private static void prune(Deque<Instant> q, Instant now) {
        Instant limit = now.minus(WINDOW);
        while (!q.isEmpty() && q.peekFirst().isBefore(limit)) {
            q.removeFirst();
        }
    }

    private static String pairKey(String username, String ip) {
        return "p|" + username + "|" + ip;
    }

    private static String ipKey(String ip) {
        return "i|" + ip;
    }

    private static String userKey(String username) {
        return "u|" + username;
    }

    /** Só para testes: quantas chaves estão sendo rastreadas. */
    synchronized int trackedKeys() {
        return failures.size();
    }
}
