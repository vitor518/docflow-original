package com.docflow.service;

import com.docflow.domain.AppSettings;
import com.docflow.repository.AppSettingsRepository;
import com.docflow.web.dto.SettingsDto;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;

@Service
public class SettingsService {

    private final AppSettingsRepository repo;
    private final AuditService audit;

    public SettingsService(AppSettingsRepository repo, AuditService audit) {
        this.repo = repo;
        this.audit = audit;
    }

    @Transactional(readOnly = true)
    public AppSettings entity() {
        return repo.findById(AppSettings.SINGLETON_ID)
                .orElseThrow(() -> new IllegalStateException("Configuração inicial ausente (migration não aplicada?)"));
    }

    @Transactional(readOnly = true)
    public SettingsDto get() {
        return toDto(entity());
    }

    @Transactional
    public SettingsDto update(SettingsDto d) {
        AppSettings s = entity();
        s.setInputDir(d.inputDir().trim());
        s.setStorageDir(d.storageDir().trim());
        s.setArchiveDir(d.archiveDir().trim());
        s.setQuarantineDir(d.quarantineDir().trim());
        s.setDuplicatesDir(d.duplicatesDir().trim());
        s.setReportsDir(d.reportsDir().trim());
        s.setRetentionDays(d.retentionDays());
        s.setCleanupHour(d.cleanupHour());
        s.setReportHour(d.reportHour());
        s.setDiskAlertGb(d.diskAlertGb());
        s.setTitleWords(d.titleWords());
        s.setOcrLanguage(d.ocrLanguage());
        s.setOcrDpi(d.ocrDpi());
        s.setOcrMaxPages(d.ocrMaxPages());
        s.setMinTextChars(d.minTextChars());
        s.setMinFileBytes(d.minFileBytes());
        s.setWorkers(d.workers());
        s.setRescanMinutes(d.rescanMinutes());
        s.setVersion(s.getVersion() + 1);
        s.setUpdatedAt(Instant.now());
        SettingsDto saved = toDto(repo.save(s));
        audit.record("CONFIGURACAO_ALTERADA", "settings", "1", "versão " + saved.version());
        return saved;
    }

    /** Sinaliza ao motor que há configuração nova (usado quando categorias mudam). */
    @Transactional
    public void bumpVersion() {
        AppSettings s = entity();
        s.setVersion(s.getVersion() + 1);
        s.setUpdatedAt(Instant.now());
        repo.save(s);
    }

    private static SettingsDto toDto(AppSettings s) {
        return new SettingsDto(s.getVersion(), s.getInputDir(), s.getStorageDir(), s.getArchiveDir(),
                s.getQuarantineDir(), s.getDuplicatesDir(), s.getReportsDir(), s.getRetentionDays(),
                s.getCleanupHour(), s.getReportHour(), s.getDiskAlertGb(), s.getTitleWords(), s.getOcrLanguage(),
                s.getOcrDpi(), s.getOcrMaxPages(), s.getMinTextChars(), s.getMinFileBytes(), s.getWorkers(),
                s.getRescanMinutes());
    }
}
