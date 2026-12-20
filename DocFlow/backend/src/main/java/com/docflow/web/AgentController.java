package com.docflow.web;

import com.docflow.service.DocumentIngestService;
import com.docflow.service.EngineService;
import com.docflow.web.dto.EngineDtos.*;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

/** Endpoints usados pelo motor Python. Autenticados por X-Agent-Key (ver AgentKeyFilter). */
@RestController
@RequestMapping("/api/agent")
public class AgentController {

    private final EngineService engine;
    private final DocumentIngestService ingest;

    public AgentController(EngineService engine, DocumentIngestService ingest) {
        this.engine = engine;
        this.ingest = ingest;
    }

    @GetMapping("/config")
    public AgentConfigResponse config() {
        return engine.buildConfig();
    }

    @PostMapping("/heartbeat")
    public HeartbeatResponse heartbeat(@Valid @RequestBody HeartbeatRequest request) {
        return engine.heartbeat(request);
    }

    @PostMapping("/documents")
    @ResponseStatus(HttpStatus.CREATED)
    public IngestResponse document(@Valid @RequestBody IngestRequest request) {
        return ingest.ingest(request);
    }

    @PostMapping("/archive")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void archive(@Valid @RequestBody ArchiveRequest request) {
        ingest.archive(request);
    }
}
