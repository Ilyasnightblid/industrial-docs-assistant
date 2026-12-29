package fr.indus.api.chat;

import java.util.UUID;

record Source(int n, String kind, UUID documentId, String title, Integer page, String excerpt) {
}
