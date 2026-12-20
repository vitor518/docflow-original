package com.docflow.web;

import com.docflow.domain.DocumentStatus;
import com.docflow.security.AuthenticatedUser;
import com.docflow.service.DocumentService;
import com.docflow.web.dto.DocumentDtos.DocumentResponse;
import com.docflow.web.dto.DocumentDtos.ReclassifyRequest;
import com.docflow.web.dto.PageResponse;
import jakarta.validation.Valid;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.core.io.Resource;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

import java.nio.charset.StandardCharsets;
import java.time.LocalDate;

@RestController
@RequestMapping("/api/documents")
public class DocumentController {

    private final DocumentService documents;

    public DocumentController(DocumentService documents) {
        this.documents = documents;
    }

    @GetMapping
    public PageResponse<DocumentResponse> list(
            @RequestParam(required = false) String q,
            @RequestParam(required = false) DocumentStatus status,
            @RequestParam(required = false) Long categoryId,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate from,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate to,
            @RequestParam(required = false) Boolean needsReview,
            @PageableDefault(size = 20, sort = "processedAt", direction = Sort.Direction.DESC) Pageable pageable,
            @AuthenticationPrincipal AuthenticatedUser user) {
        return documents.search(q, status, categoryId, from, to, needsReview, pageable, user);
    }

    @GetMapping("/{id}")
    public DocumentResponse get(@PathVariable Long id, @AuthenticationPrincipal AuthenticatedUser user) {
        return documents.get(id, user);
    }

    @GetMapping("/{id}/file")
    public ResponseEntity<Resource> file(@PathVariable Long id, @AuthenticationPrincipal AuthenticatedUser user) {
        var content = documents.file(id, user);
        return ResponseEntity.ok()
                .contentType(MediaType.APPLICATION_PDF)
                .contentLength(content.size())
                .header(HttpHeaders.CONTENT_DISPOSITION,
                        ContentDisposition.inline().filename(content.fileName(), StandardCharsets.UTF_8).build().toString())
                .body(content.resource());
    }

    @PatchMapping("/{id}/category")
    @PreAuthorize("hasAnyRole('ADMIN','OPERATOR')")
    public DocumentResponse reclassify(@PathVariable Long id, @Valid @RequestBody ReclassifyRequest request,
                                       @AuthenticationPrincipal AuthenticatedUser user) {
        return documents.reclassify(id, request.categoryId(), user);
    }
}
