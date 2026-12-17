# syntax=docker/dockerfile:1
FROM dunglas/frankenphp:1-php8.4-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    unzip \
    libsqlite3-dev \
    libpq-dev \
    && install-php-extensions pdo_sqlite pdo_pgsql opcache \
    && rm -rf /var/lib/apt/lists/*

COPY --from=composer:2 /usr/bin/composer /usr/bin/composer

WORKDIR /app
RUN rm -rf /app/* /app/.[!.]* \
    && composer create-project symfony/skeleton:"7.4.*" . --no-interaction \
    && composer require symfony/twig-bundle symfony/cache runtime/frankenphp-symfony --no-interaction

COPY laravel-app/opcache.ini /usr/local/etc/php/conf.d/99-opcache.ini
COPY symfony-app/BenchController.php /app/src/Controller/BenchController.php
COPY symfony-app/TeController.php /app/src/Controller/TeController.php
COPY symfony-app/ssr.html.twig /app/templates/ssr.html.twig
COPY symfony-app/te_fortunes.html.twig /app/templates/te_fortunes.html.twig

RUN mkdir -p /data /seed \
    && echo "APP_ENV=prod" > .env.local \
    && echo "APP_DEBUG=0" >> .env.local \
    && echo "BENCH_DB=/data/bench.db" >> .env.local \
    && composer dump-autoload --optimize --classmap-authoritative \
    && php bin/console cache:clear --env=prod --no-debug \
    && php bin/console cache:warmup --env=prod --no-debug

ENV SERVER_NAME=":8080"
ENV FRANKENPHP_CONFIG="worker /app/public/index.php 2"
ENV APP_RUNTIME="Runtime\\FrankenPhpSymfony\\Runtime"
ENV APP_ENV=prod
ENV APP_DEBUG=0
ENV BENCH_DB=/data/bench.db

EXPOSE 8080

CMD ["sh", "-c", "cp /seed/bench.db /data/bench.db && exec frankenphp run --config /etc/caddy/Caddyfile"]
