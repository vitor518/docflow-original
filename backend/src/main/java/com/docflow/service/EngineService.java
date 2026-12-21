package com.docflow.service;

import com.docflow.config.DocFlowProperties;
import com.docflow.domain.AlertLevel;
import com.docflow.domain.AppSettings;
import com.docflow.domain.EngineState;
import com.docflow.repository.CategoryRepository;
import com.docflow.repository.EngineStateRepository;
import com.docflow.web.dto.EngineDtos.AgentConfigResponse;
import com.docflow.web.dto.EngineDtos.EngineStatusResponse;
import com.docflow.web.dto.EngineDtos.HeartbeatRequest;
import com.docflow.web.dto.EngineDtos.HeartbeatResponse;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** Tudo que envolve o motor: configuração que ele baixa, heartbeat, comandos do painel e detecção de queda. */
@Service
public class EngineService {

    public static final Set<String> ALLOWED_COMMANDS = Set.of("RELOAD_CONFIG", "REPROCESS_QUARANTINE", "RESCAN_INPUT");

    private final EngineStateRepository stateRepo;
    private final SettingsService settings;
    private final CategoryRepository categories;
    private final AlertService alerts;
    private final DocFlowProperties props;

    public EngineService(EngineStateRepository stateRepo, SettingsService settings, CategoryRepository categories,
                         AlertService alerts, DocFlowProperties props) {
        this.stateRepo = stateRepo;
        this.settings = settings;
        this.categories = categories;
        this.alerts = alerts;
        this.props = props;
    }

    // ── agente ────────────────────────────────────────────────────────────────
    @Transactional(readOnly = true)
    public AgentConfigResponse buildConfig() {
        AppSettings s = settings.entity();
        var rules = categories.findAllByOrderByPriorityAscNameAsc().stream()
                .filter(c -> !c.isSystemCategory())
                .map(c -> new AgentConfigResponse.CategoryRule(c.getName(), c.getPriority(),
                        c.getKeywords().stream().sorted().toList(), c.isRestricted()))
                .toList();
        return new AgentConfigResponse(
                s.getVersion(),
                new AgentConfigResponse.Folders(s.getInputDir(), s.getStorageDir(), s.getArchiveDir(),
                        s.getQuarantineDir(), s.getDuplicatesDir(), s.getReportsDir()),
                new AgentConfigResponse.Ocr(s.getOcrLanguage(), s.getOcrDpi(), s.getOcrMaxPages(), s.getMinTextChars()),
                new AgentConfigResponse.Processing(s.getWorkers(), s.getMinFileBytes(), s.getRescanMinutes(),
                        s.getTitleWords()),
                new AgentConfigResponse.Retention(s.getRetentionDays(), s.getCleanupHour()),
                s.getReportHour(), s.getDiskAlertGb(), rules);
    }

    @Transactional
    public HeartbeatResponse heartbeat(HeartbeatRequest req) {
        EngineState state = state();
        state.setLastHeartbeat(Instant.now());
        state.setVersion(req.version());
        state.setHostname(req.hostname());
        state.setPendingQueue(req.pendingQueue());
        state.setDiskFreeGb(req.diskFreeGb());

        if (state.isOfflineAlerted()) {
            alerts.create(AlertLevel.INFO, "O motor voltou a se comunicar.");
            state.setOfflineAlerted(false);
        }

        if (req.deadLetters() != null) {
            state.setOutboxDead(req.deadLetters());
            if (req.deadLetters() > 0) {
                if (!state.isDeadAlerted()) {
                    alerts.create(AlertLevel.ERROR, "O motor tem " + req.deadLetters()
                            + " mensagem(ns) rejeitadas ou desistidas na fila de envio. "
                            + "Verifique os documentos que não chegaram ao painel.");
                    state.setDeadAlerted(true);
                }
            } else {
                state.setDeadAlerted(false);
            }
        }

        if (req.authFailing() != null) {
            state.setAuthFailing(req.authFailing());
            if (req.authFailing()) {
                if (!state.isAuthAlerted()) {
                    alerts.create(AlertLevel.ERROR,
                            "O motor está sendo recusado pelo backend por falha de autenticação. "
                                    + "Verifique a configuração da chave do agente.");
                    state.setAuthAlerted(true);
                }
            } else {
                state.setAuthAlerted(false);
            }
        }

        AppSettings cfg = settings.entity();
        if (req.diskFreeGb() != null && req.diskFreeGb() < cfg.getDiskAlertGb()) {
            if (!state.isLowDiskAlerted()) {
                alerts.create(AlertLevel.ERROR, String.format(Locale.ROOT,
                        "Pouco espaço em disco no motor: %.1f GB livres (mínimo %.1f GB). O processamento está pausado.",
                        req.diskFreeGb(), cfg.getDiskAlertGb()));
                state.setLowDiskAlerted(true);
            }
        } else if (state.isLowDiskAlerted()) {
            state.setLowDiskAlerted(false);
        }

        List<String> commands = new ArrayList<>();
        if (state.getPendingCommands() != null && !state.getPendingCommands().isBlank()) {
            commands.addAll(Arrays.asList(state.getPendingCommands().split(",")));
        }
        state.setPendingCommands(null);
        stateRepo.save(state);
        return new HeartbeatResponse(cfg.getVersion(), commands);
    }

    // ── painel ────────────────────────────────────────────────────────────────
    @Transactional(readOnly = true)
    public EngineStatusResponse status() {
        EngineState s = state();
        return new EngineStatusResponse(isOnline(s), s.getLastHeartbeat(), s.getVersion(), s.getHostname(),
                s.getPendingQueue(), s.getDiskFreeGb(), s.getOutboxDead(), s.isAuthFailing());
    }

    @Transactional
    public void queueCommand(String type) {
        String command = type == null ? "" : type.trim().toUpperCase(Locale.ROOT);
        if (!ALLOWED_COMMANDS.contains(command)) {
            throw new BadRequestException("Comando inválido. Use: " + String.join(", ", ALLOWED_COMMANDS));
        }
        EngineState state = state();
        Set<String> merged = new LinkedHashSet<>();
        if (state.getPendingCommands() != null && !state.getPendingCommands().isBlank()) {
            merged.addAll(Arrays.asList(state.getPendingCommands().split(",")));
        }
        merged.add(command);
        state.setPendingCommands(String.join(",", merged));
        stateRepo.save(state);
    }

    /** Chamado pelo EngineWatchdog: gera um alerta quando o heartbeat para de chegar. */
    @Transactional
    public void checkOffline() {
        EngineState s = state();
        if (s.getLastHeartbeat() == null || isOnline(s) || s.isOfflineAlerted()) {
            return;
        }
        String since = DateTimeFormatter.ofPattern("dd/MM HH:mm")
                .withZone(ZoneId.of(props.timezone())).format(s.getLastHeartbeat());
        alerts.create(AlertLevel.ERROR, "O motor parou de responder (último sinal em " + since + ").");
        s.setOfflineAlerted(true);
        stateRepo.save(s);
    }

    private boolean isOnline(EngineState s) {
        return s.getLastHeartbeat() != null && Duration.between(s.getLastHeartbeat(), Instant.now())
                .toMinutes() < props.engineOfflineAfterMinutes();
    }

    private EngineState state() {
        return stateRepo.findById(EngineState.SINGLETON_ID).orElseGet(EngineState::new);
    }
}
