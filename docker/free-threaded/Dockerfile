FROM debian:12-slim

ARG CPYTHON_VERSION=3.14.0
ARG CPYTHON_SHA256=88d2da4eed42fa9a5f42ff58a8bc8988881bd6c547e297e46682c2687638a851
ARG FREE_THREADED=1

ENV DEBIAN_FRONTEND=noninteractive \
    CPYTHON_VERSION=${CPYTHON_VERSION} \
    FREE_THREADED=${FREE_THREADED}

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential ca-certificates curl file \
        libbz2-dev libdb-dev libexpat1-dev libffi-dev liblzma-dev \
        libncursesw5-dev libreadline-dev libsqlite3-dev libssl-dev \
        lksctp-tools libsctp-dev pkg-config tk-dev uuid-dev xz-utils zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

RUN mkdir -p /usr/src \
    && curl --fail --silent --show-error --location \
        "https://www.python.org/ftp/python/${CPYTHON_VERSION}/Python-${CPYTHON_VERSION}.tgz" \
        --output /usr/src/Python.tgz \
    && echo "${CPYTHON_SHA256}  /usr/src/Python.tgz" | sha256sum --check - \
    && tar -xzf /usr/src/Python.tgz -C /usr/src \
    && cd "/usr/src/Python-${CPYTHON_VERSION}" \
    && if [ "${FREE_THREADED}" = "1" ]; then \
         ./configure --prefix=/opt/python314t --disable-gil --with-ensurepip=install --without-lto; \
       else \
         ./configure --prefix=/opt/python314 --with-ensurepip=install --without-lto; \
       fi \
    && make -j2 \
    && make install

COPY . /workspace
COPY docker/free-threaded/entrypoint.sh /usr/local/bin/pysctp-native-test
RUN chmod 0755 /usr/local/bin/pysctp-native-test

WORKDIR /workspace
ENTRYPOINT ["/usr/local/bin/pysctp-native-test"]
