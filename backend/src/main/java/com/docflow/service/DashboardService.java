package com.docflow.service;

import com.docflow.config.DocFlowProperties;
import com.docflow.domain.DocumentStatus;
import com.docflow.domain.Role;
import com.docflow.repository.DocumentRepository;
import com.docflow.security.AuthenticatedUser;
import com.docflow.web.dto.DashboardDtos.CategoryShare;
import com.docflow.web.dto.DashboardDtos.Summary;
import com.docflow.web.dto.DashboardDtos.TimelineEntry;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.EnumSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Supplier;

@Service
@Transactional(readOnly = true)
public class DashboardService {

    private static final Set<DocumentStatus> DONE = EnumSet.of(DocumentStatus.PROCESSED, DocumentStatus.ARCHIVED);
    private static final Set<DocumentStatus> PROBLEMS = EnumSet.of(DocumentStatus.QUARANTINE, DocumentStatus.FAILED);

    /** Quanto tempo cada indicador pode ser reaproveitado entre usuários (o painel consulta a cada 15-60 s). */
    private static final long SUMMARY_TTL_NANOS = 10_000_000_000L;
    private static final long TIMELINE_TTL_NANOS = 60_000_000_000L;
    private static final long CATEGORY_TTL_NANOS = 30_000_000_000L;

    private record Cached(Object value, long expiresAtNanos) {
    }

    /** Cache curto por chave: N usuários com o painel aberto geram UMA consulta por intervalo, não N. */
    private final Map<String, Cached> cache = new ConcurrentHashMap<>();

    private final DocumentRepository documents;
    private final EngineService engine;
    private final AlertService alerts;
    private final DocFlowProperties props;

    public DashboardService(DocumentRepository documents, EngineService engine, AlertService alerts,
                            DocFlowProperties props) {
        this.documents = documents;
        this.engine = engine;
        this.alerts = alerts;
        this.props = props;
    }

    public Summary summary() {
        return cached("summary", SUMMARY_TTL_NANOS, this::computeSummary);
    }

    private Summary computeSummary() {
        ZoneId zone = ZoneId.of(props.timezone());
        Instant startOfToday = LocalDate.now(zone).atStartOfDay(zone).toInstant();
        return new Summary(
                documents.countByStatusIn(DONE),
                documents.countByStatusInAndProcessedAtGreaterThanEqual(DONE, startOfToday),
                documents.countByStatusIn(PROBLEMS),
                documents.countByStatusIn(EnumSet.of(DocumentStatus.DUPLICATE)),
                documents.countByNeedsReviewTrueAndStatus(DocumentStatus.PROCESSED),
                alerts.unread(),
                engine.status());
    }

    public List<TimelineEntry> timeline(int days) {
        int span = Math.max(1, Math.min(days, 90));
        return cached("timeline:" + span, TIMELINE_TTL_NANOS, () -> computeTimeline(span));
    }

    private List<TimelineEntry> computeTimeline(int span) {
        ZoneId zone = ZoneId.of(props.timezone());
        LocalDate today = LocalDate.now(zone);
        LocalDate start = today.minusDays(span - 1L);

        Map<LocalDate, long[]> buckets = new TreeMap<>(); // [processados, falhas, duplicatas]
        for (int i = 0; i < span; i++) {
            buckets.put(start.plusDays(i), new long[3]);
        }
        for (var p : documents.findTimelinePoints(start.atStartOfDay(zone).toInstant())) {
            long[] b = buckets.get(p.getMoment().atZone(zone).toLocalDate());
            if (b == null) {
                continue;
            }
            if (DONE.contains(p.getStatus())) {
                b[0]++;
            } else if (PROBLEMS.contains(p.getStatus())) {
                b[1]++;
            } else if (p.getStatus() == DocumentStatus.DUPLICATE) {
                b[2]++;
            }
        }
        return buckets.entrySet().stream()
                .map(e -> new TimelineEntry(e.getKey(), e.getValue()[0], e.getValue()[1], e.getValue()[2]))
                .toList();
    }

    public List<CategoryShare> byCategory(AuthenticatedUser user) {
        boolean hideRestricted = user.role() == Role.VIEWER;
        return cached("categories:" + hideRestricted, CATEGORY_TTL_NANOS, () -> computeByCategory(hideRestricted));
    }

    private List<CategoryShare> computeByCategory(boolean hideRestricted) {
        return documents.countByCategory(DONE).stream()
                .filter(c -> !(hideRestricted && c.getRestricted()))
                .map(c -> new CategoryShare(c.getName(), c.getColor(), c.getTotal()))
                .toList();
    }

    @SuppressWarnings("unchecked")
    private <T> T cached(String key, long ttlNanos, Supplier<T> loader) {
        long now = System.nanoTime();
        Cached hit = cache.get(key);
        if (hit != null && now - hit.expiresAtNanos() < 0) {
            return (T) hit.value();
        }
        T value = loader.get();
        cache.put(key, new Cached(value, System.nanoTime() + ttlNanos));
        return value;
    }
}
