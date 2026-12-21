package com.docflow.web;

import com.docflow.service.BadRequestException;
import com.docflow.service.ConflictException;
import com.docflow.service.NotFoundException;
import com.docflow.service.TooManyAttemptsException;
import jakarta.validation.ConstraintViolationException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.mapping.PropertyReferenceException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

@RestControllerAdvice
public class ApiExceptionHandler {

    private static final Logger log = LoggerFactory.getLogger(ApiExceptionHandler.class);

    public record ErrorBody(Instant timestamp, int status, String error, Map<String, String> fields) {
    }

    private static ResponseEntity<ErrorBody> body(HttpStatus status, String message, Map<String, String> fields) {
        return ResponseEntity.status(status).body(new ErrorBody(Instant.now(), status.value(), message, fields));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ErrorBody> validation(MethodArgumentNotValidException ex) {
        Map<String, String> fields = new LinkedHashMap<>();
        ex.getBindingResult().getFieldErrors().forEach(f -> fields.putIfAbsent(f.getField(), f.getDefaultMessage()));
        return body(HttpStatus.BAD_REQUEST, "Dados inválidos", fields);
    }

    @ExceptionHandler(ConstraintViolationException.class)
    ResponseEntity<ErrorBody> constraint(ConstraintViolationException ex) {
        return body(HttpStatus.BAD_REQUEST, "Dados inválidos", null);
    }

    @ExceptionHandler({HttpMessageNotReadableException.class, MethodArgumentTypeMismatchException.class,
            PropertyReferenceException.class, BadRequestException.class})
    ResponseEntity<ErrorBody> badRequest(Exception ex) {
        String msg = ex instanceof BadRequestException ? ex.getMessage() : "Requisição inválida";
        return body(HttpStatus.BAD_REQUEST, msg, null);
    }

    @ExceptionHandler(BadCredentialsException.class)
    ResponseEntity<ErrorBody> badCredentials(BadCredentialsException ex) {
        return body(HttpStatus.UNAUTHORIZED, "Usuário ou senha inválidos", null);
    }

    @ExceptionHandler(AccessDeniedException.class)
    ResponseEntity<ErrorBody> denied(AccessDeniedException ex) {
        return body(HttpStatus.FORBIDDEN, "Acesso negado", null);
    }

    @ExceptionHandler(NotFoundException.class)
    ResponseEntity<ErrorBody> notFound(NotFoundException ex) {
        return body(HttpStatus.NOT_FOUND, ex.getMessage(), null);
    }

    @ExceptionHandler({ConflictException.class, DataIntegrityViolationException.class})
    ResponseEntity<ErrorBody> conflict(Exception ex) {
        String msg = ex instanceof ConflictException ? ex.getMessage() : "Conflito com dados existentes";
        return body(HttpStatus.CONFLICT, msg, null);
    }

    @ExceptionHandler(TooManyAttemptsException.class)
    ResponseEntity<ErrorBody> tooMany(TooManyAttemptsException ex) {
        return body(HttpStatus.TOO_MANY_REQUESTS, ex.getMessage(), null);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ErrorBody> unexpected(Exception ex) {
        // exceções do próprio Spring MVC (405, 415, rota inexistente...) já carregam o status correto
        if (ex instanceof org.springframework.web.ErrorResponse er) {
            HttpStatus st = HttpStatus.resolve(er.getStatusCode().value());
            return body(st != null ? st : HttpStatus.BAD_REQUEST, "Requisição não suportada", null);
        }
        log.error("Erro inesperado", ex);
        return body(HttpStatus.INTERNAL_SERVER_ERROR, "Erro interno", null);
    }
}
