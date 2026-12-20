package com.docflow.repository;

import com.docflow.domain.Alert;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;

import java.util.List;

public interface AlertRepository extends JpaRepository<Alert, Long> {
    List<Alert> findTop50ByOrderByCreatedAtDesc();

    long countByReadFalse();

    @Modifying
    @Query("update Alert a set a.read = true where a.read = false")
    int markAllRead();
}
