package com.docflow.web.dto;

import com.docflow.domain.Category;
import jakarta.validation.constraints.*;

import java.util.List;

public final class CategoryDtos {
    private CategoryDtos() {
    }

    public record CategoryResponse(Long id, String name, String description, String color, int priority,
                                   boolean restricted, boolean systemCategory, List<String> keywords) {
        public static CategoryResponse from(Category c) {
            return new CategoryResponse(c.getId(), c.getName(), c.getDescription(), c.getColor(), c.getPriority(),
                    c.isRestricted(), c.isSystemCategory(), c.getKeywords().stream().sorted().toList());
        }

        /** Visão do perfil Leitor: sem palavras-chave (não revela o que é classificado como sensível). */
        public static CategoryResponse limited(Category c) {
            return new CategoryResponse(c.getId(), c.getName(), c.getDescription(), c.getColor(), c.getPriority(),
                    false, c.isSystemCategory(), List.of());
        }
    }

    public record CategoryRequest(
            @NotBlank @Pattern(regexp = "^[A-Za-z0-9_]{2,40}$",
                    message = "Use 2 a 40 letras, números ou _ (sem espaços ou acentos)") String name,
            @Size(max = 255) String description,
            @Pattern(regexp = "^#[0-9A-Fa-f]{6}$", message = "Cor no formato #RRGGBB") String color,
            @Min(1) @Max(9000) int priority,
            boolean restricted,
            @Size(max = 500) List<@NotBlank @Size(max = 120) String> keywords) {
    }
}
