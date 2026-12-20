package com.docflow.service;

import com.docflow.domain.Category;
import com.docflow.domain.Document;
import com.docflow.domain.DocumentStatus;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.Predicate;
import org.springframework.data.jpa.domain.Specification;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Filtros dinâmicos da listagem de documentos. */
public final class DocumentSpecs {

    private DocumentSpecs() {
    }

    public static Specification<Document> filter(String q, DocumentStatus status, Long categoryId,
                                                 Instant fromInclusive, Instant toExclusive,
                                                 Boolean needsReview, boolean viewerOnly) {
        return (root, query, cb) -> {
            List<Predicate> where = new ArrayList<>();
            Join<Document, Category> category = root.join("category");

            if (q != null && !q.isBlank()) {
                String like = "%" + escapeLike(q.trim().toLowerCase(Locale.ROOT)) + "%";
                where.add(cb.or(
                        cb.like(cb.lower(root.get("fileName")), like, '\\'),
                        cb.like(cb.lower(root.get("originalName")), like, '\\'),
                        cb.like(cb.lower(root.get("textExcerpt")), like, '\\'),
                        cb.like(cb.lower(root.get("extractedFields")), like, '\\')));
            }
            if (status != null) {
                where.add(cb.equal(root.get("status"), status));
            }
            if (categoryId != null) {
                where.add(cb.equal(category.get("id"), categoryId));
            }
            if (fromInclusive != null) {
                where.add(cb.greaterThanOrEqualTo(root.<Instant>get("processedAt"), fromInclusive));
            }
            if (toExclusive != null) {
                where.add(cb.lessThan(root.<Instant>get("processedAt"), toExclusive));
            }
            if (needsReview != null) {
                where.add(cb.equal(root.get("needsReview"), needsReview));
            }
            if (viewerOnly) {
                // mesma regra de DocumentVisibility.visibleToViewer, aplicada na consulta
                where.add(root.get("status").in(DocumentVisibility.VIEWER_STATUSES));
                where.add(cb.isFalse(category.get("restricted")));
                where.add(cb.isFalse(root.get("needsReview")));
            }
            return cb.and(where.toArray(new Predicate[0]));
        };
    }

    private static String escapeLike(String s) {
        return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_");
    }
}
