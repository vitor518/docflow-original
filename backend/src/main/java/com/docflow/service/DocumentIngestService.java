package com.docflow.service;

import com.docflow.domain.Category;
import com.docflow.domain.Document;
import com.docflow.domain.DocumentStatus;
import com.docflow.repository.CategoryRepository;
import com.docflow.repository.DocumentRepository;
import com.docflow.web.dto.EngineDtos.ArchiveRequest;
import com.docflow.web.dto.EngineDtos.IngestRequest;
import com.docflow.web.dto.EngineDtos.IngestResponse;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.Locale;
import java.util.Optional;

/** Recebe os eventos que o motor envia. Idempotente: o mesmo eventId nunca gera dois registros. */
@Service
public class DocumentIngestService {

    private final DocumentRepository documents;
    private final CategoryRepository categories;

    public DocumentIngestService(DocumentRepository documents, CategoryRepository categories) {
        this.documents = documents;
        this.categories = categories;
    }

    @Transactional
    public IngestResponse ingest(IngestRequest r) {
        Optional<Document> already = documents.findByEventId(r.eventId());
        if (already.isPresent()) {
            return new IngestResponse(already.get().getId()); // reenvio da fila do motor
        }

        // Reprocessamento: se o arquivo estava em quarentena/falha, atualiza o mesmo registro
        Document d = null;
        if (r.sourcePath() != null && !r.sourcePath().isBlank()) {
            d = documents.findFirstByRelativePath(r.sourcePath())
                    .filter(x -> x.getStatus() == DocumentStatus.QUARANTINE || x.getStatus() == DocumentStatus.FAILED)
                    .orElse(null);
        }
        if (d == null) {
            d = new Document();
        }

        d.setEventId(r.eventId());
        d.setOriginalName(r.originalName());
        d.setFileName(r.fileName());
        d.setRelativePath(r.relativePath());
        d.setCategory(resolveCategory(r.category()));
        d.setStatus(r.status());
        d.setSha256(r.sha256());
        d.setSizeBytes(r.sizeBytes());
        d.setPageCount(r.pageCount());
        d.setOcrUsed(r.ocrUsed());
        d.setConfidence(r.confidence());
        d.setMatchedKeywords(r.matchedKeywords());
        d.setTextExcerpt(r.textExcerpt() == null ? null : r.textExcerpt().replace("\u0000", ""));
        d.setExtractedFields(r.extractedFields() == null ? null : r.extractedFields().replace("\u0000", ""));
        d.setNeedsReview(r.needsReview());
        d.setNote(r.note());
        d.setReclassifiedBy(null);
        d.setProcessedAt(r.processedAt() != null ? r.processedAt() : Instant.now());
        return new IngestResponse(documents.save(d).getId());
    }

    @Transactional
    public void archive(ArchiveRequest r) {
        documents.findFirstByRelativePath(r.fromPath()).ifPresent(d -> {
            d.setRelativePath(r.toPath());
            d.setStatus(DocumentStatus.ARCHIVED);
        });
    }

    private Category resolveCategory(String name) {
        if (name != null && !name.isBlank()) {
            Optional<Category> found = categories.findByName(name.trim().toUpperCase(Locale.ROOT));
            if (found.isPresent()) {
                return found.get();
            }
        }
        return categories.findByName(Category.GENERAL)
                .orElseThrow(() -> new IllegalStateException("Categoria GERAL ausente"));
    }
}
