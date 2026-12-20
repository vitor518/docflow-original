package com.docflow.domain;

import jakarta.persistence.*;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

import java.time.Instant;

/**
 * Configuração do sistema (linha única). O motor baixa isto via /api/agent/config.
 * {@code version} é incrementada a cada alteração (inclusive de categorias) para o motor saber que precisa recarregar.
 */
@Entity
@Table(name = "app_settings")
@Getter
@Setter
@NoArgsConstructor
public class AppSettings {

    public static final long SINGLETON_ID = 1L;

    @Id
    private Long id = SINGLETON_ID;

    @Column(nullable = false)
    private int version;

    // Pastas: relativas à raiz de dados do motor, ou absolutas (ex.: compartilhamento de rede do scanner)
    @Column(name = "input_dir", nullable = false, length = 500)
    private String inputDir;
    @Column(name = "storage_dir", nullable = false, length = 500)
    private String storageDir;
    @Column(name = "archive_dir", nullable = false, length = 500)
    private String archiveDir;
    @Column(name = "quarantine_dir", nullable = false, length = 500)
    private String quarantineDir;
    @Column(name = "duplicates_dir", nullable = false, length = 500)
    private String duplicatesDir;
    @Column(name = "reports_dir", nullable = false, length = 500)
    private String reportsDir;

    @Column(name = "retention_days", nullable = false)
    private int retentionDays;
    @Column(name = "cleanup_hour", nullable = false)
    private int cleanupHour;
    @Column(name = "report_hour", nullable = false)
    private int reportHour;
    @Column(name = "disk_alert_gb", nullable = false)
    private double diskAlertGb;

    @Column(name = "title_words", nullable = false)
    private int titleWords;
    @Column(name = "ocr_language", nullable = false, length = 20)
    private String ocrLanguage;
    @Column(name = "ocr_dpi", nullable = false)
    private int ocrDpi;
    @Column(name = "ocr_max_pages", nullable = false)
    private int ocrMaxPages;
    @Column(name = "min_text_chars", nullable = false)
    private int minTextChars;
    @Column(name = "min_file_bytes", nullable = false)
    private int minFileBytes;
    @Column(nullable = false)
    private int workers;
    @Column(name = "rescan_minutes", nullable = false)
    private int rescanMinutes;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt = Instant.now();
}
