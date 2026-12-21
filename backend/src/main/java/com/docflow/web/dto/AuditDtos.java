package com.docflow.web.dto;

import com.docflow.domain.AuditEvent;

import java.time.Instant;

public final class AuditDtos {
    private AuditDtos() {
    }

    public record AuditResponse(Long id, Instant occurredAt, String actor, String action, String targetType,
                                String targetId, String details, String ip, boolean success) {
        public static AuditResponse from(AuditEvent e) {
            return new AuditResponse(e.getId(), e.getOccurredAt(), e.getActor(), e.getAction(), e.getTargetType(),
                    e.getTargetId(), e.getDetails(), e.getIp(), e.isSuccess());
        }
    }
}
