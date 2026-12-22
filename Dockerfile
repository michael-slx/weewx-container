ARG ALPINE_VERSION=3

# The build stage compiles the C extensions of WeeWX's dependencies (in
# particular Cheetah's `_namemapper`) against the Python in the image. Alpine
# uses musl libc, so the manylinux wheels for these extensions do not install;
# the extensions have to be built from source. Building them needs a C compiler
# and the Python headers, which the runtime image deliberately does not ship.
FROM docker.io/library/alpine:${ALPINE_VERSION} AS builder

RUN --mount=type=cache,target=/var/cache/apk <<SHELL
apk add python3 py3-pip py3-virtualenv build-base python3-dev
SHELL

ENV WEEWX_BASE_DIR=/weewx
ENV WEEWX_VENV_DIR=$WEEWX_BASE_DIR/venv

ARG WEEWX_VERSION
RUN python3 -m venv $WEEWX_VENV_DIR
# --no-binary CT3 forces Cheetah to be built from source so its C `_namemapper`
# extension is always compiled; a cached pure-Python wheel would otherwise be
# reused and silently skip it. CHEETAH_C_EXTENSIONS_REQUIRED then makes a failed
# C-extension build fail loudly instead of re-installing Cheetah as pure Python.
RUN --mount=type=cache,target=/root/.cache/pip <<SHELL
CHEETAH_C_EXTENSIONS_REQUIRED=1 $WEEWX_VENV_DIR/bin/pip3 install --no-binary CT3 weewx==${WEEWX_VERSION}
SHELL

# Verify the C extension was actually built and installed.
RUN $WEEWX_VENV_DIR/bin/python3 -c "import Cheetah._namemapper"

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

# Copy the ready-made virtual environment (with its compiled C extensions) from
# the build stage; the compiler and headers are not part of the runtime image.
COPY --from=builder $WEEWX_VENV_DIR $WEEWX_VENV_DIR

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
