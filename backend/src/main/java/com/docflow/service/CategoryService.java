package com.docflow.service;

import com.docflow.domain.Category;
import com.docflow.domain.Role;
import com.docflow.security.AuthenticatedUser;
import com.docflow.repository.CategoryRepository;
import com.docflow.repository.DocumentRepository;
import com.docflow.web.dto.CategoryDtos.CategoryRequest;
import com.docflow.web.dto.CategoryDtos.CategoryResponse;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

@Service
public class CategoryService {

    private final CategoryRepository categories;
    private final DocumentRepository documents;
    private final SettingsService settings;
    private final AuditService audit;

    public CategoryService(CategoryRepository categories, DocumentRepository documents, SettingsService settings,
                           AuditService audit) {
        this.categories = categories;
        this.documents = documents;
        this.settings = settings;
        this.audit = audit;
    }

    @Transactional(readOnly = true)
    public List<CategoryResponse> list() {
        return categories.findAllByOrderByPriorityAscNameAsc().stream().map(CategoryResponse::from).toList();
    }

    /** O Leitor só enxerga categorias não restritas e sem as palavras-chave. */
    @Transactional(readOnly = true)
    public List<CategoryResponse> listFor(AuthenticatedUser user) {
        if (user.role() != Role.VIEWER) {
            return list();
        }
        return categories.findAllByOrderByPriorityAscNameAsc().stream()
                .filter(c -> !c.isRestricted())
                .map(CategoryResponse::limited)
                .toList();
    }

    @Transactional
    public CategoryResponse create(CategoryRequest req) {
        String name = req.name().trim().toUpperCase(Locale.ROOT);
        if (categories.existsByName(name)) {
            throw new ConflictException("Já existe uma categoria chamada " + name);
        }
        Category c = new Category();
        c.setName(name);
        apply(c, req);
        Category saved = categories.save(c);
        settings.bumpVersion();
        audit.record("CATEGORIA_CRIADA", "category", String.valueOf(saved.getId()),
                name + (saved.isRestricted() ? " (restrita)" : ""));
        return CategoryResponse.from(saved);
    }

    @Transactional
    public CategoryResponse update(Long id, CategoryRequest req) {
        Category c = find(id);
        if (c.isSystemCategory()) {
            throw new BadRequestException("A categoria " + c.getName() + " é interna e não pode ser alterada");
        }
        String name = req.name().trim().toUpperCase(Locale.ROOT);
        String before = c.getName() + (c.isRestricted() ? " (restrita)" : "");
        if (!name.equals(c.getName())) {
            if (name.equals(Category.GENERAL) || categories.existsByName(name)) {
                throw new ConflictException("Já existe uma categoria chamada " + name);
            }
            c.setName(name);
        }
        apply(c, req);
        Category saved = categories.save(c);
        settings.bumpVersion();
        audit.record("CATEGORIA_ALTERADA", "category", String.valueOf(id),
                before + " -> " + saved.getName() + (saved.isRestricted() ? " (restrita)" : ""));
        return CategoryResponse.from(saved);
    }

    /** Os documentos da categoria removida passam para GERAL e voltam para a fila de revisão. */
    @Transactional
    public void delete(Long id) {
        Category c = find(id);
        if (c.isSystemCategory()) {
            throw new BadRequestException("A categoria " + c.getName() + " é interna e não pode ser removida");
        }
        long inside = documents.countByCategoryId(c.getId());
        if (c.isRestricted() && inside > 0) {
            // Evita expor por acidente: a categoria restrita só some depois de os documentos serem reclassificados.
            throw new ConflictException("A categoria restrita " + c.getName() + " ainda tem " + inside
                    + " documento(s). Reclassifique-os antes de excluir.");
        }
        Category general = categories.findByName(Category.GENERAL)
                .orElseThrow(() -> new IllegalStateException("Categoria GERAL ausente"));
        documents.moveCategory(c, general);   // voltam para revisão: o Leitor não vê documentos em revisão
        categories.delete(c);
        settings.bumpVersion();
        audit.record("CATEGORIA_EXCLUIDA", "category", String.valueOf(id), c.getName() + " (" + inside + " documento(s))");
    }

    private Category find(Long id) {
        return categories.findById(id).orElseThrow(() -> new NotFoundException("Categoria não encontrada"));
    }

    private static void apply(Category c, CategoryRequest req) {
        c.setDescription(req.description() == null || req.description().isBlank() ? null : req.description().trim());
        c.setColor(req.color() == null ? "#7C3AED" : req.color().toUpperCase(Locale.ROOT));
        c.setPriority(req.priority());
        c.setRestricted(req.restricted());

        // remove vazios e repetições (sem diferenciar maiúsculas), preservando o primeiro texto digitado
        Map<String, String> unique = new LinkedHashMap<>();
        if (req.keywords() != null) {
            for (String k : req.keywords()) {
                String trimmed = k == null ? "" : k.trim();
                if (!trimmed.isEmpty()) {
                    unique.putIfAbsent(trimmed.toUpperCase(Locale.ROOT), trimmed);
                }
            }
        }
        c.getKeywords().clear();
        c.getKeywords().addAll(unique.values());
    }
}
