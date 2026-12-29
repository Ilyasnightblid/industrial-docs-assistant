FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /build
COPY pom.xml .
RUN --mount=type=cache,target=/root/.m2 mvn -B -ntp -q dependency:go-offline
COPY src ./src
# Tests need Docker and run in scripts/ci.sh, not in the image build.
RUN --mount=type=cache,target=/root/.m2 mvn -B -ntp -q package -Dmaven.test.skip=true

FROM eclipse-temurin:21-jre
RUN useradd --uid 10001 --create-home app && mkdir /files && chown app /files
COPY --from=build /build/target/api.jar /app.jar
USER app
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=65", "-jar", "/app.jar"]
