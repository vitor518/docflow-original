package com.docflow.service;

import com.docflow.domain.Alert;
import com.docflow.domain.AlertLevel;
import com.docflow.repository.AlertRepository;
import com.docflow.web.dto.AlertDtos.AlertResponse;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
public class AlertService {

    private final AlertRepository alerts;

    public AlertService(AlertRepository alerts) {
        this.alerts = alerts;
    }

    @Transactional
    public void create(AlertLevel level, String message) {
        alerts.save(new Alert(level, message));
    }

    @Transactional(readOnly = true)
    public List<AlertResponse> latest() {
        return alerts.findTop50ByOrderByCreatedAtDesc().stream().map(AlertResponse::from).toList();
    }

    @Transactional(readOnly = true)
    public long unread() {
        return alerts.countByReadFalse();
    }

    @Transactional
    public void markAllRead() {
        alerts.markAllRead();
    }
}
