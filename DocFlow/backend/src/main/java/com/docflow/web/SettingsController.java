package com.docflow.web;

import com.docflow.service.SettingsService;
import com.docflow.web.dto.SettingsDto;
import jakarta.validation.Valid;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/settings")
@PreAuthorize("hasRole('ADMIN')")
public class SettingsController {

    private final SettingsService settings;

    public SettingsController(SettingsService settings) {
        this.settings = settings;
    }

    @GetMapping
    public SettingsDto get() {
        return settings.get();
    }

    @PutMapping
    public SettingsDto update(@Valid @RequestBody SettingsDto request) {
        return settings.update(request);
    }
}
