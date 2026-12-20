package com.docflow.domain;

import jakarta.persistence.*;
import lombok.Getter;
import lombok.NoArgsConstructor;
import org.hibernate.annotations.Immutable;

import java.time.Instant;

/** Linha da trilha de auditoria. Imutável: a aplicação só insere. */
@Entity
@Immutable
@Table(name = "audit_event")
@Getter
@NoArgsConstructor
public class AuditEvent {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "occurred_at", nullable = false, updatable = false)
    private Instant occurredAt = Instant.now();

    @Column(nullable = false, length = 80, updatable = false)
    private String actor;

    @Column(nullable = false, length = 60, updatable = false)
    private String action;

    @Column(name = "target_type", length = 40, updatable = false)
    private String targetType;

    @Column(name = "target_id", length = 80, updatable = false)
    private String targetId;

    @Column(length = 1000, updatable = false)
    private String details;

    @Column(length = 64, updatable = false)
    private String ip;

    @Column(nullable = false, updatable = false)
    private boolean success = true;

    public AuditEvent(String actor, String action, String targetType, String targetId, String details, String ip,
                      boolean success) {
        this.actor = cut(actor, 80);
        this.action = cut(action, 60);
        this.targetType = cut(targetType, 40);
        this.targetId = cut(targetId, 80);
        this.details = cut(details, 1000);
        this.ip = cut(ip, 64);
        this.success = success;
    }

    private static String cut(String s, int max) {
        if (s == null) {
            return null;
        }
        return s.length() > max ? s.substring(0, max) : s;
    }
}
