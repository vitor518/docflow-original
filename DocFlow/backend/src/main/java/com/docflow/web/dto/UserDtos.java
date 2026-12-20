package com.docflow.web.dto;

import com.docflow.domain.AppUser;
import com.docflow.domain.Role;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

import java.time.Instant;

public final class UserDtos {
    private UserDtos() {
    }

    public record UserResponse(Long id, String username, String fullName, Role role, boolean active,
                               Instant createdAt, Instant lastLoginAt) {
        public static UserResponse from(AppUser u) {
            return new UserResponse(u.getId(), u.getUsername(), u.getFullName(), u.getRole(), u.isActive(),
                    u.getCreatedAt(), u.getLastLoginAt());
        }
    }

    public record CreateUserRequest(
            @NotBlank @Pattern(regexp = "^[a-z0-9._-]{3,60}$",
                    message = "Use 3 a 60 caracteres minúsculos, números, ponto, hífen ou _") String username,
            @NotBlank @Size(max = 120) String fullName,
            @NotBlank @Size(min = 8, max = 72) String password,
            @NotNull Role role) {
    }

    public record UpdateUserRequest(@NotBlank @Size(max = 120) String fullName, @NotNull Role role, boolean active) {
    }

    public record ResetPasswordRequest(@NotBlank @Size(min = 8, max = 72) String newPassword) {
    }
}
