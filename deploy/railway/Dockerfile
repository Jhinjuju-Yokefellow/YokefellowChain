FROM golang:1.26.10-bookworm AS builder
RUN apt-get update && apt-get install -y --no-install-recommends python3 git make gcc g++ ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY scripts/native_yes_devnet.py scripts/native_yes_devnet.py
COPY chain/source chain/source
COPY deploy/railway/history/spot_exchange.go /history/spot_exchange.go
RUN git init /upstream && git -C /upstream remote add origin https://github.com/cosmos/evm.git && git -C /upstream fetch --depth=1 origin b700a9e3c674efde774304da7528bc75c6652582 && git -C /upstream checkout --detach FETCH_HEAD
RUN test "$(git hash-object /history/spot_exchange.go)" = bcb38e3272737b0d04f57c358e064a1920f6e2e6 && \
    python3 scripts/native_yes_devnet.py fork --upstream /upstream --target /release-new && \
    python3 scripts/native_yes_devnet.py fork --upstream /upstream --target /release-old && \
    gofmt < /history/spot_exchange.go > /release-old/evmd/spot_exchange.go && \
    git -C /upstream show HEAD:evmd/upgrades.go > /release-old/evmd/upgrades.go
RUN cd /release-old && make build VERSION=0.7.0-beta.0-85-gb700a9e3 && cd /release-new && make build VERSION=0.7.0-beta.0-85-gb700a9e3
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 ca-certificates gosu && rm -rf /var/lib/apt/lists/* && useradd --system --user-group --home-dir /data --shell /usr/sbin/nologin yokefellow
COPY --from=builder /release-old/build/evmd /opt/yokefellow/genesis/evmd
COPY --from=builder /release-new/build/evmd /opt/yokefellow/upgrade-v1/evmd
COPY deploy/node/node.py /opt/yokefellow/deploy/node/node.py
COPY deploy/railway/replay.py deploy/railway/enrollment.py /opt/yokefellow/deploy/railway/
COPY deploy/railway/entrypoint.sh /opt/yokefellow/entrypoint.sh
ENV HOME=/data
EXPOSE 26656
ENTRYPOINT ["/bin/sh","/opt/yokefellow/entrypoint.sh"]
