package fr.indus.api;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties("app")
public record AppProperties(
        String jwtSecret,
        String internalToken,
        String aiUrl,
        String storageDir,
        boolean seedDemo,
        String demoPassword,
        int questionsPerMinute) {
}
