package fr.indus.api;

import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

/** All errors are rendered as application/problem+json by Spring. */
public final class Errors {

    private Errors() {
    }

    /** Also used when the caller has no access, so that existence is not revealed. */
    public static ResponseStatusException notFound() {
        return new ResponseStatusException(HttpStatus.NOT_FOUND, "Ressource introuvable.");
    }

    public static ResponseStatusException of(HttpStatus status, String detail) {
        return new ResponseStatusException(status, detail);
    }
}
