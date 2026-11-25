FROM golang:1.26.10-bookworm AS builder
RUN apt-get update && apt-get install -y --no-install-recommends python3 git make gcc g++ ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY scripts/native_yes_devnet.py scripts/native_yes_devnet.py
COPY chain/source chain/source
COPY deploy/railway/history /history
RUN git init /upstream && git -C /upstream remote add origin https://github.com/cosmos/evm.git && git -C /upstream fetch --depth=1 origin b700a9e3c674efde774304da7528bc75c6652582 && git -C /upstream checkout --detach FETCH_HEAD
RUN test "$(git hash-object /history/spot_exchange.go)" = bcb38e3272737b0d04f57c358e064a1920f6e2e6 && \
    test "$(git hash-object /history/v1/upgrades.go)" = fc35453840017c83f979b55868a6b9b153755d36 && \
    test "$(git hash-object /history/v1/yes_issuance.go)" = bb82552f7ce39f22c2dff569c35d56664b5e395c && \
    test "$(git hash-object /history/v1/yespolicy/issuance.go)" = 13ff24f8cf06f9266a73d432776753a5027cbaeb && \
    test "$(git hash-object /history/v1/yespolicy/rewards.go)" = a93af911366cc2200808faa33860e51b7271e3fb && \
    test "$(git hash-object /history/v1/yespolicy/supply.go)" = 2cf3ead3c8f19d46dcfb45b0a4951b501e78c592 && \
    test "$(git hash-object /history/tusd/exchange/engine.go)" = 2de2810df86851658340f5d6a4a9f908435d1439 && \
    test "$(git hash-object /history/tusd/exchange/engine_test.go)" = 23c5eebbca1d4db65cce8118143a253e5fa6759b && \
    test "$(git hash-object /history/tusd/spot_exchange.go)" = 0ef7fdc065e8c385cf72efd397389a312fd0416f && \
    test "$(git hash-object /history/tusd/upgrades.go)" = 1f1f08b1cb3483fd9c5cc72f38d1cf544ae92362 && \
    python3 scripts/native_yes_devnet.py fork --upstream /upstream --target /release-atomic && \
    cp -a /release-atomic /release-v1 && \
    gofmt < /history/tusd/exchange/engine.go > /release-v1/evmd/exchange/engine.go && \
    gofmt < /history/tusd/exchange/engine_test.go > /release-v1/evmd/exchange/engine_test.go && \
    gofmt < /history/tusd/spot_exchange.go > /release-v1/evmd/spot_exchange.go && \
    cp /history/v1/upgrades.go /release-v1/evmd/upgrades.go && \
    cp /history/v1/yes_issuance.go /release-v1/evmd/yes_issuance.go && \
    cp /history/v1/yespolicy/issuance.go /release-v1/evmd/yespolicy/issuance.go && \
    cp /history/v1/yespolicy/rewards.go /release-v1/evmd/yespolicy/rewards.go && \
    cp /history/v1/yespolicy/supply.go /release-v1/evmd/yespolicy/supply.go && \
    cp -a /release-v1 /release-old && \
    cp -a /release-v1 /release-tusd && \
    gofmt < /history/spot_exchange.go > /release-old/evmd/spot_exchange.go && \
    git -C /upstream show HEAD:evmd/upgrades.go > /release-old/evmd/upgrades.go && \
    cp /history/tusd/upgrades.go /release-tusd/evmd/upgrades.go && \
    gofmt -w /release-tusd/evmd/upgrades.go
RUN cd /release-old && make build VERSION=0.7.0-beta.0-85-gb700a9e3 && \
    cd /release-v1 && make build VERSION=0.7.0-beta.0-85-gb700a9e3 && \
    cd /release-tusd && make build VERSION=0.7.0-beta.0-85-gb700a9e3 && \
    cd /release-atomic && make build VERSION=0.7.0-beta.0-85-gb700a9e3
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 ca-certificates gosu && rm -rf /var/lib/apt/lists/* && useradd --system --user-group --home-dir /data --shell /usr/sbin/nologin yokefellow
COPY --from=builder /release-old/build/evmd /opt/yokefellow/genesis/evmd
COPY --from=builder /release-v1/build/evmd /opt/yokefellow/upgrade-v1/evmd
COPY --from=builder /release-tusd/build/evmd /opt/yokefellow/upgrade-tusd/evmd
COPY --from=builder /release-atomic/build/evmd /opt/yokefellow/upgrade-atomic-yes/evmd
COPY deploy/node/node.py /opt/yokefellow/deploy/node/node.py
COPY deploy/railway/replay.py deploy/railway/enrollment.py /opt/yokefellow/deploy/railway/
COPY deploy/railway/entrypoint.sh /opt/yokefellow/entrypoint.sh
ENV HOME=/data
EXPOSE 26656
ENTRYPOINT ["/bin/sh","/opt/yokefellow/entrypoint.sh"]
