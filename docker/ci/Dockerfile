# Test tooling only. No source or credentials enter the build context.
ARG PYTHON=3.12
FROM koalaman/shellcheck@sha256:c9a9cafadb136460fb5a362f6d111427486be1762adb3493d80a56a53c1cc00f AS shellcheck
FROM mvdan/shfmt@sha256:5c31a1feb32544dce1351ef92f381b885d9fd0429a5323cf8bfad4b9c392be26 AS shfmt
FROM rhysd/actionlint@sha256:b1934ee5f1c509618f2508e6eb47ee0d3520686341fec936f3b79331f9315667 AS actionlint
FROM node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS node
FROM python:3.11-bookworm@sha256:59ce5371bb6eb927616f5882ac7a38a9230df547ef128c25f2e52327c2639fc6 AS py3.11
FROM python:3.12-bookworm@sha256:1881c05f01b230414fa4b1fc23f0ac4890a34d1ebdfddbf8e06324dc0bf02ff3 AS py3.12
FROM python:3.13-bookworm@sha256:13fd93ea124518ab0c504b2eabd13e11d22706a958c82c0091b0399f22c2f82f AS py3.13
FROM py${PYTHON}
ARG PYTHON
ARG NUMPY=with-numpy
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=shellcheck /bin/shellcheck /usr/local/bin/shellcheck
COPY --from=shfmt /bin/shfmt /usr/local/bin/shfmt
COPY --from=actionlint /usr/local/bin/actionlint /usr/local/bin/actionlint
COPY *.lock /opt/locks/
ENV PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_CACHE_DIR=1
RUN set -eu; \
    python -m pip install --only-binary=:all: --require-hashes -r "/opt/locks/tools-${PYTHON}.lock"; \
    case "$NUMPY" in \
      with-numpy) python -m pip install --only-binary=:all: --require-hashes -r "/opt/locks/numpy-${PYTHON}.lock" ;; \
      without-numpy) ;; \
      *) exit 2 ;; \
    esac; \
    python -m pip check; \
    git --version; node --version; shellcheck --version; shfmt --version; actionlint -version
ENV HOME=/tmp/home PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
# OpenSSH looks up the caller by UID even for offline key-generation tests.
RUN groupadd --gid 4242 runner && useradd --uid 4242 --gid 4242 --no-create-home --no-log-init --home-dir /tmp/home runner
USER 4242:4242
WORKDIR /tmp
