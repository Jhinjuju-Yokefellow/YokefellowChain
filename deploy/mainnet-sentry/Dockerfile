FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl python3 gosu && rm -rf /var/lib/apt/lists/* && groupadd -g 10001 yoke && useradd -u 10001 -g 10001 -M -s /usr/sbin/nologin yoke
WORKDIR /opt/yokefellow
RUN curl --fail --location --retry 3 -o /tmp/node.tar.gz https://github.com/Jhinjuju-Yokefellow/YokefellowChain/releases/download/v1.0.0-rc.1/yokefellow-mainnet-linux-amd64.tar.gz \
 && echo '19b76989d3b7ba346f974eb78607bae2f33d3f548cfad68e93f6f8755551c590  /tmp/node.tar.gz' | sha256sum -c - \
 && tar -xzf /tmp/node.tar.gz --strip-components=1 -C /opt/yokefellow \
 && echo '417a0ef47be5ea4a3ae317a99518550f680d9db2c5b38de342aa5fbf39ac311d  /opt/yokefellow/evmd' | sha256sum -c - \
 && rm /tmp/node.tar.gz
COPY entrypoint.py /opt/yokefellow/entrypoint.py
COPY entrypoint.sh /opt/yokefellow/entrypoint.sh
COPY test_entrypoint.py /opt/yokefellow/test_entrypoint.py
RUN python3 -m unittest -v test_entrypoint
EXPOSE 26656
ENTRYPOINT ["/bin/sh","/opt/yokefellow/entrypoint.sh"]
