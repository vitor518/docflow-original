package com.docflow.web;

import com.docflow.security.AuthenticatedUser;
import com.docflow.service.DashboardService;
import com.docflow.web.dto.DashboardDtos.CategoryShare;
import com.docflow.web.dto.DashboardDtos.Summary;
import com.docflow.web.dto.DashboardDtos.TimelineEntry;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api/dashboard")
public class DashboardController {

    private final DashboardService dashboard;

    public DashboardController(DashboardService dashboard) {
        this.dashboard = dashboard;
    }

    @GetMapping("/summary")
    public Summary summary() {
        return dashboard.summary();
    }

    @GetMapping("/timeline")
    public List<TimelineEntry> timeline(@RequestParam(defaultValue = "14") int days) {
        return dashboard.timeline(days);
    }

    @GetMapping("/by-category")
    public List<CategoryShare> byCategory(@AuthenticationPrincipal AuthenticatedUser user) {
        return dashboard.byCategory(user);
    }
}
