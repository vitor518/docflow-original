package com.docflow.service;

import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class EngineWatchdog {

    private final EngineService engine;

    public EngineWatchdog(EngineService engine) {
        this.engine = engine;
    }

    @Scheduled(fixedDelay = 60_000, initialDelay = 60_000)
    public void check() {
        engine.checkOffline();
    }
}
