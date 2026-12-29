package fr.indus.api.chat;

import fr.indus.api.AppProperties;
import java.time.Clock;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

/** Sliding one-minute window per user, to bound the LLM cost. In memory: one api instance. */
@Component
class RateLimiter {

    private static final long WINDOW_MS = 60_000;

    private final Map<UUID, Deque<Long>> calls = new ConcurrentHashMap<>();
    private final int limit;
    private final Clock clock = Clock.systemUTC();

    RateLimiter(AppProperties properties) {
        this.limit = properties.questionsPerMinute();
    }

    boolean tryAcquire(UUID userId) {
        Deque<Long> window = calls.computeIfAbsent(userId, k -> new ArrayDeque<>());
        synchronized (window) {
            long now = clock.millis();
            while (!window.isEmpty() && now - window.peekFirst() >= WINDOW_MS) {
                window.pollFirst();
            }
            if (window.size() >= limit) {
                return false;
            }
            window.addLast(now);
            return true;
        }
    }
}
