package com.docflow.service;

import com.docflow.domain.Document;
import com.docflow.domain.DocumentStatus;

import java.util.EnumSet;
import java.util.Set;

/**
 * Regra única do que o perfil LEITOR pode ver. Um documento só é visível ao Leitor quando TODAS as condições valem:
 *   1. status PROCESSED ou ARCHIVED (duplicatas, quarentena e falhas nunca: o conteúdo não foi classificado);
 *   2. categoria NÃO restrita;
 *   3. não está marcado para revisão (enquanto ninguém confirmou a classificação, o conteúdo pode ser sensível).
 * Operadores e administradores veem tudo.
 */
public final class DocumentVisibility {

    public static final Set<DocumentStatus> VIEWER_STATUSES = EnumSet.of(DocumentStatus.PROCESSED, DocumentStatus.ARCHIVED);

    private DocumentVisibility() {
    }

    public static boolean visibleToViewer(Document d) {
        return VIEWER_STATUSES.contains(d.getStatus())
                && !d.getCategory().isRestricted()
                && !d.isNeedsReview();
    }
}
