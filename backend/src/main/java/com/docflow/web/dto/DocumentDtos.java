package com.docflow.web.dto;

import com.docflow.domain.Document;
import com.docflow.domain.DocumentStatus;
import jakarta.validation.constraints.NotNull;

import java.time.Instant;

public final class DocumentDtos {
    private DocumentDtos() {
    }

    public record DocumentResponse(
            Long id, String fileName, String originalName,
            Long categoryId, String categoryName, String categoryColor, boolean categoryRestricted,
            DocumentStatus status, long sizeBytes, int pageCount, boolean ocrUsed, double confidence,
            String matchedKeywords, boolean needsReview, String note, String reclassifiedBy,
            Instant processedAt, String textExcerpt, String extractedFields) {

        public static DocumentResponse from(Document d, boolean includeExcerpt) {
            return new DocumentResponse(
                    d.getId(), d.getFileName(), d.getOriginalName(),
                    d.getCategory().getId(), d.getCategory().getName(), d.getCategory().getColor(),
                    d.getCategory().isRestricted(),
                    d.getStatus(), d.getSizeBytes(), d.getPageCount(), d.isOcrUsed(), d.getConfidence(),
                    d.getMatchedKeywords(), d.isNeedsReview(), d.getNote(), d.getReclassifiedBy(),
                    d.getProcessedAt(), includeExcerpt ? d.getTextExcerpt() : null, d.getExtractedFields());
        }
    }

    public record ReclassifyRequest(@NotNull Long categoryId) {
    }
}
