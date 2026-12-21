package com.docflow.domain;

import jakarta.persistence.*;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

import java.time.Instant;

@Entity
@Table(name = "document")
@Getter
@Setter
@NoArgsConstructor
public class Document {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    /** Identificador gerado pelo motor; torna o recebimento idempotente (reenvios não duplicam). */
    @Column(name = "event_id", unique = true, length = 64)
    private String eventId;

    @Column(name = "original_name", nullable = false)
    private String originalName;

    @Column(name = "file_name", nullable = false)
    private String fileName;

    /** Caminho relativo à raiz de dados (docflow.storage-root), sempre com '/'. */
    @Column(name = "relative_path", nullable = false, length = 1000)
    private String relativePath;

    @ManyToOne(optional = false)
    @JoinColumn(name = "category_id", nullable = false)
    private Category category;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private DocumentStatus status;

    @Column(length = 64)
    private String sha256;

    @Column(name = "size_bytes", nullable = false)
    private long sizeBytes;

    @Column(name = "page_count", nullable = false)
    private int pageCount;

    @Column(name = "ocr_used", nullable = false)
    private boolean ocrUsed;

    @Column(nullable = false)
    private double confidence;

    @Column(name = "matched_keywords", length = 500)
    private String matchedKeywords;

    /** Primeiros caracteres do texto extraído; alimenta a busca por conteúdo. */
    @Column(name = "text_excerpt", columnDefinition = "TEXT")
    private String textExcerpt;

    /** JSON (texto) com campos extraídos pelo motor: cnpj, numero_nota, valor_total, datas. Nulo se não houver. */
    @Column(name = "extracted_fields", length = 2000)
    private String extractedFields;

    @Column(name = "needs_review", nullable = false)
    private boolean needsReview;

    @Column(length = 500)
    private String note;

    @Column(name = "reclassified_by", length = 60)
    private String reclassifiedBy;

    @Column(name = "processed_at", nullable = false)
    private Instant processedAt;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @PrePersist
    void onCreate() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
        if (processedAt == null) {
            processedAt = now;
        }
    }

    @PreUpdate
    void onUpdate() {
        updatedAt = Instant.now();
    }
}
