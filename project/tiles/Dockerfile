# Martin is distroless; busybox adds wget for the health check.
FROM busybox:musl AS bb
FROM ghcr.io/maplibre/martin:2.1.0
COPY --from=bb /bin/busybox /busybox
COPY config.yaml /config.yaml
CMD ["--config", "/config.yaml"]
