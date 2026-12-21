package com.docflow.domain;

import jakarta.persistence.*;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

import java.time.Instant;

/** Linha única (id = 1) com o último estado informado pelo motor. */
@Entity
@Table(name = "engine_state")
@Getter
@Setter
@NoArgsConstructor
public class EngineState {

    public static final long SINGLETON_ID = 1L;

    @Id
    private Long id = SINGLETON_ID;

    @Column(name = "last_heartbeat")
    private Instant lastHeartbeat;

    @Column(length = 40)
    private String version;

    @Column(length = 120)
    private String hostname;

    @Column(name = "pending_queue", nullable = false)
    private int pendingQueue;

    @Column(name = "disk_free_gb")
    private Double diskFreeGb;

    /** Comandos do painel aguardando o próximo heartbeat, separados por vírgula. */
    @Column(name = "pending_commands", length = 500)
    private String pendingCommands;

    @Column(name = "offline_alerted", nullable = false)
    private boolean offlineAlerted;

    @Column(name = "low_disk_alerted", nullable = false)
    private boolean lowDiskAlerted;

    /** Mensagens que o motor desistiu de entregar ou que o backend rejeitou (exigem atenção). */
    @Column(name = "outbox_dead", nullable = false)
    private int outboxDead;

    /** O motor está sendo recusado por chave inválida. */
    @Column(name = "auth_failing", nullable = false)
    private boolean authFailing;

    @Column(name = "dead_alerted", nullable = false)
    private boolean deadAlerted;

    @Column(name = "auth_alerted", nullable = false)
    private boolean authAlerted;
}
