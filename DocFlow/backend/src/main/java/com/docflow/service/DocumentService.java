package com.docflow.service;

import com.docflow.config.DocFlowProperties;
import com.docflow.domain.Category;
import com.docflow.domain.Document;
import com.docflow.domain.DocumentStatus;
import com.docflow.domain.Role;
import com.docflow.repository.CategoryRepository;
import com.docflow.repository.DocumentRepository;
import com.docflow.security.AuthenticatedUser;
import com.docflow.web.dto.DocumentDtos.DocumentResponse;
import com.docflow.web.dto.PageResponse;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.data.domain.Pageable;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.LocalDate;
import java.time.ZoneId;

@Service
public class DocumentService {

    public record FileContent(Resource resource, String fileName, long size) {
    }

    private final DocumentRepository documents;
    private final CategoryRepository categories;
    private final DocFlowProperties props;
    private final AuditService audit;

    public DocumentService(DocumentRepository documents, CategoryRepository categories, DocFlowProperties props,
                           AuditService audit) {
        this.documents = documents;
        this.categories = categories;
        this.props = props;
        this.audit = audit;
    }

    @Transactional(readOnly = true)
    public PageResponse<DocumentResponse> search(String q, DocumentStatus status, Long categoryId, LocalDate from,
                                                 LocalDate to, Boolean needsReview, Pageable pageable,
                                                 AuthenticatedUser user) {
        ZoneId zone = ZoneId.of(props.timezone());
        var spec = DocumentSpecs.filter(q, status, categoryId,
                from == null ? null : from.atStartOfDay(zone).toInstant(),
                to == null ? null : to.plusDays(1).atStartOfDay(zone).toInstant(),
                needsReview, user.role() == Role.VIEWER);
        return PageResponse.of(documents.findAll(spec, pageable), d -> DocumentResponse.from(d, false));
    }

    @Transactional  // não é readOnly: grava a trilha de auditoria
    public DocumentResponse get(Long id, AuthenticatedUser user) {
        Document d = findAllowed(id, user);
        audit.record("DOCUMENTO_VISUALIZADO", "document", String.valueOf(id), null);
        return DocumentResponse.from(d, true);
    }

    @Transactional
    public DocumentResponse reclassify(Long id, Long categoryId, AuthenticatedUser user) {
        Document d = findAllowed(id, user);
        Category target = categories.findById(categoryId)
                .orElseThrow(() -> new NotFoundException("Categoria não encontrada"));
        Category previous = d.getCategory();
        // Tirar um documento de uma categoria restrita o torna menos protegido: só o administrador decide isso.
        if (previous.isRestricted() && !target.isRestricted() && user.role() != Role.ADMIN) {
            audit.recordIndependent("DOCUMENTO_RECLASSIFICACAO_NEGADA", "document", String.valueOf(id),
                    previous.getName() + " -> " + target.getName(), false);
            throw new AccessDeniedException("Somente um administrador pode tirar um documento de uma categoria restrita");
        }
        d.setCategory(target);
        d.setNeedsReview(false);
        d.setReclassifiedBy(user.username());
        Document saved = documents.save(d);
        audit.record("DOCUMENTO_RECLASSIFICADO", "document", String.valueOf(id),
                previous.getName() + " -> " + target.getName());
        return DocumentResponse.from(saved, true);
    }

    @Transactional  // não é readOnly: grava a trilha de auditoria
    public FileContent file(Long id, AuthenticatedUser user) {
        Document d = findAllowed(id, user);
        Path root = Path.of(props.storageRoot()).toAbsolutePath().normalize();
        Path file = root.resolve(d.getRelativePath()).normalize();
        // impede path traversal e caminhos fora da raiz de dados
        if (!file.startsWith(root) || !Files.isRegularFile(file)) {
            throw new NotFoundException("Arquivo não encontrado no armazenamento");
        }
        try {
            audit.record("DOCUMENTO_BAIXADO", "document", String.valueOf(id), d.getFileName());
            return new FileContent(new FileSystemResource(file), d.getFileName(), Files.size(file));
        } catch (IOException e) {
            throw new NotFoundException("Arquivo não pôde ser lido");
        }
    }

    private Document findAllowed(Long id, AuthenticatedUser user) {
        Document d = documents.findById(id).orElseThrow(() -> new NotFoundException("Documento não encontrado"));
        if (user.role() == Role.VIEWER && !DocumentVisibility.visibleToViewer(d)) {
            throw new AccessDeniedException("Documento não disponível para o seu perfil");
        }
        return d;
    }
}
