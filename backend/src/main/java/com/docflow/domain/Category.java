package com.docflow.domain;

import jakarta.persistence.*;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;

import java.util.LinkedHashSet;
import java.util.Set;

@Entity
@Table(name = "category")
@Getter
@Setter
@NoArgsConstructor
public class Category {

    public static final String GENERAL = "GERAL";

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 60)
    private String name;

    @Column(length = 255)
    private String description;

    @Column(nullable = false, length = 9)
    private String color = "#7C3AED";

    /** Menor número = mais prioritária (usado como desempate na classificação). */
    @Column(nullable = false)
    private int priority = 100;

    /** Documentos restritos não aparecem para o perfil VIEWER (ex.: RH, dados pessoais — LGPD). */
    @Column(nullable = false)
    private boolean restricted;

    /** Categoria interna (GERAL): não pode ser editada nem removida. */
    @Column(name = "system_category", nullable = false)
    private boolean systemCategory;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(name = "category_keyword", joinColumns = @JoinColumn(name = "category_id"))
    @Column(name = "keyword", nullable = false, length = 120)
    private Set<String> keywords = new LinkedHashSet<>();
}
