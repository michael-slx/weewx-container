ARG ALPINE_VERSION=3
FROM docker.io/library/alpine:${ALPINE_VERSION}

RUN --mount=type=cache,target=/var/cache/apk <<SHELL
apk add python3 py3-pip py3-virtualenv tzdata
SHELL

ENV WEEWX_BASE_DIR=/weewx
ENV WEEWX_VENV_DIR=$WEEWX_BASE_DIR/venv
ENV WEEWX_DATA_DIR=$WEEWX_BASE_DIR/data
ENV WEEWX_CONFIG=$WEEWX_DATA_DIR/weewx.conf
ENV WEEWX_REQUIREMENTS=$WEEWX_DATA_DIR/requirements.txt
ENV WEEWX_PYLOCK=$WEEWX_BASE_DIR/pylock.toml
ENV WEEWX_HTML_DIR=$WEEWX_BASE_DIR/public_html

ARG WEEWX_VERSION
RUN python3 -m venv $WEEWX_VENV_DIR
RUN --mount=type=cache,target=/root/.cache/pip <<SHELL
$WEEWX_VENV_DIR/bin/pip3 install weewx==${WEEWX_VERSION}
SHELL

RUN <<SHELL
addgroup -g 1000 weewx
adduser -h /home/weewx -s /bin/sh -G weewx -D -u 1000 weewx
SHELL

RUN mkdir -p "${WEEWX_DATA_DIR}" "${WEEWX_HTML_DIR}"
VOLUME [ "${WEEWX_DATA_DIR}", "${WEEWX_HTML_DIR}" ]

RUN chown -R weewx:weewx "${WEEWX_BASE_DIR}"

COPY /entrypoint.sh /entrypoint
RUN chmod 755 /entrypoint

USER weewx

ENTRYPOINT [ "/entrypoint" ]
CMD []
