package com.docflow.security;

import com.docflow.domain.Role;

/** Principal colocado no SecurityContext após validar o JWT. */
public record AuthenticatedUser(Long id, String username, Role role) {
}
