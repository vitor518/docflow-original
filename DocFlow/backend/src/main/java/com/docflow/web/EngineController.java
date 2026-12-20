package com.docflow.web;

import com.docflow.service.EngineService;
import com.docflow.web.dto.EngineDtos.CommandRequest;
import com.docflow.web.dto.EngineDtos.EngineStatusResponse;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

/** Visão do painel sobre o motor. O motor em si fala com {@link AgentController}. */
@RestController
@RequestMapping("/api/engine")
public class EngineController {

    private final EngineService engine;

    public EngineController(EngineService engine) {
        this.engine = engine;
    }

    @GetMapping("/status")
    public EngineStatusResponse status() {
        return engine.status();
    }

    /** Enfileira um comando; o motor o executa no próximo heartbeat (até ~1 min). */
    @PostMapping("/commands")
    @ResponseStatus(HttpStatus.ACCEPTED)
    @PreAuthorize("hasRole('ADMIN')")
    public void command(@Valid @RequestBody CommandRequest request) {
        engine.queueCommand(request.type());
    }
}
