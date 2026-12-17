# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS builder

WORKDIR /build
COPY springboot-app/pom.xml ./
RUN mvn -q dependency:go-offline
COPY springboot-app/src ./src
RUN mvn -q package -DskipTests

FROM eclipse-temurin:21-jre-jammy AS runtime
RUN mkdir -p /app /data /seed
COPY --from=builder /build/target/springboot-bench-0.1.0.jar /app/app.jar
ENV BENCH_DB=/data/bench.db
EXPOSE 8080

CMD ["sh", "-c", "cp /seed/bench.db /data/bench.db && exec java -Xms128m -Xmx1024m -jar /app/app.jar"]
