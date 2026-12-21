package com.docflow.web.dto;

import java.time.LocalDate;

public final class DashboardDtos {
    private DashboardDtos() {
    }

    public record Summary(long totalProcessed, long todayProcessed, long failures, long duplicates,
                          long needsReview, long unreadAlerts, EngineDtos.EngineStatusResponse engine) {
    }

    public record TimelineEntry(LocalDate date, long processed, long failures, long duplicates) {
    }

    public record CategoryShare(String name, String color, long total) {
    }
}
