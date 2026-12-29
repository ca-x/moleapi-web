FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates libstdc++6 zlib1g \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 moleapi \
    && useradd --uid 10001 --gid 10001 --no-create-home moleapi \
    && mkdir /data && chown moleapi:moleapi /data

ARG TARGETARCH
COPY --chmod=0755 ${TARGETARCH}/moleapi-server /usr/local/bin/moleapi-server
COPY ${TARGETARCH}/runtime/ /opt/moleapi/runtime/
USER 10001:10001
ENV MOLEAPI_BIND=0.0.0.0:8787 \
    MOLEAPI_CODEGEN_JAVA=/opt/moleapi/runtime/java/payload/bin/java \
    MOLEAPI_DUBBO_WORKER_JAR=/opt/moleapi/runtime/dubbo/engine.jar
WORKDIR /data
VOLUME ["/data"]
EXPOSE 8787
ENTRYPOINT ["moleapi-server"]
CMD ["--database", "/data/moleapi.db"]
