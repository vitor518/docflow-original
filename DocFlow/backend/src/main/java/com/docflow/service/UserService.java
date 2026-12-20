package com.docflow.service;

import com.docflow.domain.AppUser;
import com.docflow.domain.Role;
import com.docflow.repository.UserRepository;
import com.docflow.web.dto.UserDtos.CreateUserRequest;
import com.docflow.web.dto.UserDtos.UpdateUserRequest;
import com.docflow.web.dto.UserDtos.UserResponse;
import org.springframework.data.domain.Sort;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
public class UserService {

    private final UserRepository users;
    private final PasswordEncoder encoder;
    private final AuditService audit;

    public UserService(UserRepository users, PasswordEncoder encoder, AuditService audit) {
        this.users = users;
        this.encoder = encoder;
        this.audit = audit;
    }

    @Transactional(readOnly = true)
    public List<UserResponse> list() {
        return users.findAll(Sort.by("username")).stream().map(UserResponse::from).toList();
    }

    @Transactional
    public UserResponse create(CreateUserRequest req) {
        if (users.existsByUsername(req.username())) {
            throw new ConflictException("Já existe um usuário com este login");
        }
        AppUser u = new AppUser();
        u.setUsername(req.username());
        u.setFullName(req.fullName().trim());
        u.setPasswordHash(encoder.encode(req.password()));
        u.setRole(req.role());
        AppUser saved = users.save(u);
        audit.record("USUARIO_CRIADO", "user", String.valueOf(saved.getId()), saved.getUsername() + " (" + saved.getRole() + ")");
        return UserResponse.from(saved);
    }

    @Transactional
    public UserResponse update(Long id, UpdateUserRequest req) {
        AppUser u = find(id);
        boolean isActiveAdmin = u.getRole() == Role.ADMIN && u.isActive();
        boolean staysActiveAdmin = req.role() == Role.ADMIN && req.active();
        if (isActiveAdmin && !staysActiveAdmin && users.countByRoleAndActiveTrue(Role.ADMIN) <= 1) {
            throw new ConflictException("Deve existir pelo menos um administrador ativo");
        }
        String before = u.getRole() + (u.isActive() ? "" : " (inativo)");
        u.setFullName(req.fullName().trim());
        u.setRole(req.role());
        u.setActive(req.active());
        AppUser saved = users.save(u);
        audit.record("USUARIO_ALTERADO", "user", String.valueOf(id), saved.getUsername() + ": " + before + " -> "
                + saved.getRole() + (saved.isActive() ? "" : " (inativo)"));
        return UserResponse.from(saved);
    }

    @Transactional
    public void resetPassword(Long id, String newPassword) {
        AppUser u = find(id);
        u.setPasswordHash(encoder.encode(newPassword));
        audit.record("SENHA_REDEFINIDA_POR_ADMIN", "user", String.valueOf(id), u.getUsername());
    }

    private AppUser find(Long id) {
        return users.findById(id).orElseThrow(() -> new NotFoundException("Usuário não encontrado"));
    }
}
