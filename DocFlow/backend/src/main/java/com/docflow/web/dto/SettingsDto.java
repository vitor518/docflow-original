package com.docflow.web.dto;

import jakarta.validation.constraints.*;

/** Mesmo formato para leitura e escrita da configuração do sistema. */
public record SettingsDto(
        int version,
        @NotBlank @Size(max = 500) @Pattern(regexp = SettingsDto.SAFE_PATH, message = SettingsDto.SAFE_PATH_MSG) String inputDir,
        @NotBlank @Size(max = 500) @Pattern(regexp = SettingsDto.SAFE_PATH, message = SettingsDto.SAFE_PATH_MSG) String storageDir,
        @NotBlank @Size(max = 500) @Pattern(regexp = SettingsDto.SAFE_PATH, message = SettingsDto.SAFE_PATH_MSG) String archiveDir,
        @NotBlank @Size(max = 500) @Pattern(regexp = SettingsDto.SAFE_PATH, message = SettingsDto.SAFE_PATH_MSG) String quarantineDir,
        @NotBlank @Size(max = 500) @Pattern(regexp = SettingsDto.SAFE_PATH, message = SettingsDto.SAFE_PATH_MSG) String duplicatesDir,
        @NotBlank @Size(max = 500) @Pattern(regexp = SettingsDto.SAFE_PATH, message = SettingsDto.SAFE_PATH_MSG) String reportsDir,
        @Min(1) @Max(36500) int retentionDays,
        @Min(0) @Max(23) int cleanupHour,
        @Min(0) @Max(23) int reportHour,
        @DecimalMin("0.0") @DecimalMax("100000.0") double diskAlertGb,
        @Min(1) @Max(10) int titleWords,
        @NotBlank @Pattern(regexp = "^[a-z]{3}(\\+[a-z]{3})*$",
                message = "Código Tesseract, ex.: por ou por+eng") String ocrLanguage,
        @Min(72) @Max(600) int ocrDpi,
        @Min(1) @Max(100) int ocrMaxPages,
        @Min(1) @Max(10000) int minTextChars,
        @Min(1) @Max(1048576) int minFileBytes,
        @Min(1) @Max(16) int workers,
        @Min(1) @Max(1440) int rescanMinutes) {

    /** Recusa "..": a pasta não pode "subir" para fora do que foi configurado. */
    static final String SAFE_PATH = "^(?!.*(^|[\\\\/])\\.\\.([\\\\/]|$)).*$";
    static final String SAFE_PATH_MSG = "A pasta não pode conter '..'";
}
