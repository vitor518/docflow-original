package com.docflow.repository;

import com.docflow.domain.Category;
import com.docflow.domain.Document;
import com.docflow.domain.DocumentStatus;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Optional;

public interface DocumentRepository extends JpaRepository<Document, Long>, JpaSpecificationExecutor<Document> {

    Optional<Document> findByEventId(String eventId);

    Optional<Document> findFirstByRelativePath(String relativePath);

    long countByStatusIn(Collection<DocumentStatus> statuses);

    long countByStatusInAndProcessedAtGreaterThanEqual(Collection<DocumentStatus> statuses, Instant since);

    long countByNeedsReviewTrueAndStatus(DocumentStatus status);

    long countByCategoryId(Long categoryId);

    interface CategoryCount {
        String getName();

        String getColor();

        boolean getRestricted();

        long getTotal();
    }

    @Query("""
            select d.category.name as name, d.category.color as color, d.category.restricted as restricted,
                   count(d) as total
            from Document d
            where d.status in :statuses
            group by d.category.name, d.category.color, d.category.restricted
            order by count(d) desc
            """)
    List<CategoryCount> countByCategory(@Param("statuses") Collection<DocumentStatus> statuses);

    interface TimelinePoint {
        Instant getMoment();

        DocumentStatus getStatus();
    }

    @Query("select d.processedAt as moment, d.status as status from Document d where d.processedAt >= :since")
    List<TimelinePoint> findTimelinePoints(@Param("since") Instant since);

    @Modifying
    @Query("update Document d set d.category = :to, d.needsReview = true where d.category = :from")
    int moveCategory(@Param("from") Category from, @Param("to") Category to);
}
