package com.docflow.web.dto;

import com.docflow.domain.Alert;
import com.docflow.domain.AlertLevel;

import java.time.Instant;

public final class AlertDtos {
    private AlertDtos() {
    }

    public record AlertResponse(Long id, Instant createdAt, AlertLevel level, String message, boolean read) {
        public static AlertResponse from(Alert a) {
            return new AlertResponse(a.getId(), a.getCreatedAt(), a.getLevel(), a.getMessage(), a.isRead());
        }
    }
}
