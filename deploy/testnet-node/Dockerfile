FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl python3 gosu nginx && rm -rf /var/lib/apt/lists/* && groupadd -g 10001 yoke && useradd -u 10001 -g 10001 -M -s /usr/sbin/nologin yoke
WORKDIR /opt/yokefellow
RUN curl --fail --location --retry 3 -o /tmp/testnet.tar.gz https://github.com/Jhinjuju-Yokefellow/YokefellowChain/releases/download/v1.0.0-testnet.rc.1/yokefellow-testnet-candidate-linux-amd64.tar.gz \
 && echo '9aa4aa8ad6aedadf1f1ce3b3ec5c3aa77baf25d9a93a5bcee04cefc9d7866ef3  /tmp/testnet.tar.gz' | sha256sum -c - \
 && tar -xzf /tmp/testnet.tar.gz --strip-components=1 -C /opt/yokefellow \
 && sha256sum -c SHA256SUMS && rm /tmp/testnet.tar.gz
COPY entrypoint.py entrypoint.sh test_entrypoint.py nginx.conf /opt/yokefellow/
RUN PYTHONPATH=/opt/yokefellow/deploy/node python3 -m unittest -v test_entrypoint \
 && /opt/yokefellow/evmd version
EXPOSE 26656 8080
ENTRYPOINT ["/bin/sh","/opt/yokefellow/entrypoint.sh"]
