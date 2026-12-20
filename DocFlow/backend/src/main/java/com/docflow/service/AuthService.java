package com.docflow.service;

import com.docflow.domain.AppUser;
import com.docflow.repository.UserRepository;
import com.docflow.security.JwtService;
import com.docflow.web.dto.AuthDtos.ChangePasswordRequest;
import com.docflow.web.dto.AuthDtos.LoginRequest;
import com.docflow.web.dto.AuthDtos.LoginResponse;
import com.docflow.web.dto.AuthDtos.UserSummary;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.Optional;

@Service
public class AuthService {

    private final UserRepository users;
    private final PasswordEncoder encoder;
    private final JwtService jwt;
    private final LoginAttemptService attempts;
    private final AuditService audit;
    /** Hash descartável: compara contra ele quando o usuário não existe, para não vazar a existência pelo tempo de resposta. */
    private final String dummyHash;

    public AuthService(UserRepository users, PasswordEncoder encoder, JwtService jwt, LoginAttemptService attempts,
                       AuditService audit) {
        this.users = users;
        this.encoder = encoder;
        this.jwt = jwt;
        this.attempts = attempts;
        this.audit = audit;
        this.dummyHash = encoder.encode("senha-descartavel");
    }

    /**
     * Sem @Transactional de propósito: cada passo usa a sua própria transação curta, e os registros de auditoria
     * (REQUIRES_NEW) de um login que falha não são desfeitos pela exceção.
     */
    public LoginResponse login(LoginRequest req, String ip) {
        String username = req.username().trim().toLowerCase();
        String origin = ip == null ? "desconhecido" : ip;
        try {
            attempts.checkAllowed(username, origin);
        } catch (TooManyAttemptsException e) {
            audit.recordAs(username, "LOGIN_BLOQUEADO", "user", username, "limite de tentativas", origin, false);
            throw e;
        }

        Optional<AppUser> found = users.findByUsername(username);
        boolean passwordOk = encoder.matches(req.password(), found.map(AppUser::getPasswordHash).orElse(dummyHash));
        if (found.isEmpty() || !passwordOk || !found.get().isActive()) {
            attempts.recordFailure(username, origin);
            audit.recordAs(username, "LOGIN_FALHOU", "user", username, null, origin, false);
            throw new BadCredentialsException("Credenciais inválidas");
        }

        attempts.reset(username, origin);
        AppUser user = found.get();
        Instant now = Instant.now();
        user.setLastLoginAt(now);
        users.save(user);
        audit.recordAs(user.getUsername(), "LOGIN", "user", String.valueOf(user.getId()), null, origin, true);
        return new LoginResponse(jwt.generate(user.getUsername(), now), jwt.expiresAt(now), summary(user));
    }

    @Transactional(readOnly = true)
    public UserSummary me(Long userId) {
        return summary(users.findById(userId).orElseThrow(() -> new NotFoundException("Usuário não encontrado")));
    }

    @Transactional
    public void changePassword(Long userId, ChangePasswordRequest req) {
        AppUser user = users.findById(userId).orElseThrow(() -> new NotFoundException("Usuário não encontrado"));
        if (!encoder.matches(req.currentPassword(), user.getPasswordHash())) {
            throw new BadRequestException("Senha atual incorreta");
        }
        user.setPasswordHash(encoder.encode(req.newPassword()));
        audit.record("SENHA_ALTERADA", "user", String.valueOf(userId), null);
    }

    private static UserSummary summary(AppUser u) {
        return new UserSummary(u.getId(), u.getUsername(), u.getFullName(), u.getRole());
    }
}
