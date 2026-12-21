package com.docflow.service;

import com.docflow.domain.AuditEvent;
import com.docflow.repository.AuditEventRepository;
import com.docflow.security.AuthenticatedUser;
import com.docflow.web.dto.AuditDtos.AuditResponse;
import com.docflow.web.dto.PageResponse;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.domain.Specification;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.context.request.RequestAttributes;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

/**
 * Trilha de auditoria de negócio.
 *  - {@link #record}: junta-se à transação da operação. Se a operação falhar e for desfeita, o registro também é
 *    (a ação não aconteceu); se o registro não puder ser gravado, a operação falha (não existe ação sem rastro).
 *    Atenção: precisa de transação de ESCRITA (não use @Transactional(readOnly = true) em quem audita).
 *  - {@link #recordIndependent} / {@link #recordAs}: transação PRÓPRIA, para o que precisa sobreviver a um erro
 *    (login que falha, ação negada). Use só fora de uma transação longa, para não segurar duas conexões do pool.
 */
@Service
public class AuditService {

    private static final Logger log = LoggerFactory.getLogger(AuditService.class);

    private final AuditEventRepository repo;

    public AuditService(AuditEventRepository repo) {
        this.repo = repo;
    }

    /** Registra em nome do usuário autenticado na requisição atual (ou "anonimo"/"agente"). */
    @Transactional
    public void record(String action, String targetType, String targetId, String details) {
        repo.save(new AuditEvent(currentActor(), action, targetType, targetId, details, currentIp(), true));
    }

    /** Como {@link #record}, mas sobrevive ao desfazer da transação da operação (ex.: ação negada). */
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordIndependent(String action, String targetType, String targetId, String details,
                                  boolean success) {
        repo.save(new AuditEvent(currentActor(), action, targetType, targetId, details, currentIp(), success));
    }

    /** Registra com ator explícito (ex.: tentativa de login, quando ainda não há usuário autenticado). */
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAs(String actor, String action, String targetType, String targetId, String details,
                         String ip, boolean success) {
        repo.save(new AuditEvent(actor, action, targetType, targetId, details, ip, success));
    }

    /** Consulta paginada, da mais recente para a mais antiga. Tamanho de página limitado a 200. */
    @Transactional(readOnly = true)
    public PageResponse<AuditResponse> search(String actor, String action, int page, int size) {
        Specification<AuditEvent> spec = (root, query, cb) -> cb.conjunction();
        if (actor != null && !actor.isBlank()) {
            String a = actor.trim();
            spec = spec.and((root, query, cb) -> cb.equal(root.get("actor"), a));
        }
        if (action != null && !action.isBlank()) {
            String ac = action.trim();
            spec = spec.and((root, query, cb) -> cb.equal(root.get("action"), ac));
        }
        PageRequest pageable = PageRequest.of(Math.max(0, page), Math.max(1, Math.min(size, 200)),
                Sort.by(Sort.Direction.DESC, "occurredAt", "id"));
        return PageResponse.of(repo.findAll(spec, pageable), AuditResponse::from);
    }

    private static String currentActor() {
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth == null || !auth.isAuthenticated()) {
            return "anonimo";
        }
        Object principal = auth.getPrincipal();
        if (principal instanceof AuthenticatedUser user) {
            return user.username();
        }
        return "agente";
    }

    private static String currentIp() {
        try {
            RequestAttributes attrs = RequestContextHolder.getRequestAttributes();
            if (attrs instanceof ServletRequestAttributes servlet) {
                return servlet.getRequest().getRemoteAddr();
            }
        } catch (RuntimeException e) {
            log.debug("Sem requisição HTTP para descobrir o IP", e);
        }
        return null;
    }
}
