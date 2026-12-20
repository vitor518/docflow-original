package com.docflow.web.dto;

import com.docflow.domain.DocumentStatus;
import jakarta.validation.constraints.*;

import java.time.Instant;
import java.util.List;

public final class EngineDtos {
    private EngineDtos() {
    }

    // ── painel ────────────────────────────────────────────────────────────────
    public record EngineStatusResponse(boolean online, Instant lastHeartbeat, String version, String hostname,
                                       int pendingQueue, Double diskFreeGb, int deadLetters, boolean authFailing) {
    }

    public record CommandRequest(@NotBlank String type) {
    }

    // ── agente (motor) ────────────────────────────────────────────────────────
    public record AgentConfigResponse(int version, Folders folders, Ocr ocr, Processing processing,
                                      Retention retention, int reportHour, double diskAlertGb,
                                      List<CategoryRule> categories) {
        public record Folders(String input, String storage, String archive, String quarantine,
                              String duplicates, String reports) {
        }

        public record Ocr(String language, int dpi, int maxPages, int minTextChars) {
        }

        public record Processing(int workers, int minFileBytes, int rescanMinutes, int titleWords) {
        }

        public record Retention(int days, int cleanupHour) {
        }

        public record CategoryRule(String name, int priority, List<String> keywords, boolean restricted) {
        }
    }

    public record HeartbeatRequest(@Size(max = 40) String version, @Size(max = 120) String hostname,
                                   @Min(0) int pendingQueue, Double diskFreeGb,
                                   @Min(0) Integer deadLetters, Boolean authFailing) {
    }

    public record HeartbeatResponse(int configVersion, List<String> commands) {
    }

    public record IngestRequest(
            @NotBlank @Size(max = 64) String eventId,
            @NotBlank @Size(max = 255) String originalName,
            @NotBlank @Size(max = 255) String fileName,
            @NotBlank @Size(max = 1000) String relativePath,
            @Size(max = 1000) String sourcePath,
            @Size(max = 60) String category,
            @NotNull DocumentStatus status,
            @Size(max = 64) String sha256,
            @PositiveOrZero long sizeBytes,
            @PositiveOrZero int pageCount,
            boolean ocrUsed,
            @DecimalMin("0.0") @DecimalMax("1.0") double confidence,
            @Size(max = 500) String matchedKeywords,
            @Size(max = 20000) String textExcerpt,
            @Size(max = 2000) String extractedFields,   // JSON com CNPJ, nº da nota, valor e datas (V2)
            boolean needsReview,
            @Size(max = 500) String note,
            Instant processedAt) {
    }

    public record IngestResponse(Long id) {
    }

    public record ArchiveRequest(@NotBlank @Size(max = 1000) String fromPath,
                                 @NotBlank @Size(max = 1000) String toPath) {
    }
}
