# Only the test tools enter the build. Mount the tracked source later, read-only.
FROM node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS tools
WORKDIR /opt/browser
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund

FROM mcr.microsoft.com/playwright:v1.66.1-noble@sha256:6e51ecafc37cbc4a35e851b5610767561f89e7f0de7d2e91032b74a24f854199
COPY --from=tools /usr/local/bin/node /usr/local/bin/node
COPY --from=tools /opt/browser/node_modules/ /opt/browser/node_modules/
ENV NODE_PATH=/opt/browser/node_modules HOME=/tmp/home
RUN node -p "process.version + ' Playwright ' + require('playwright/package.json').version"
USER 4242:4242
WORKDIR /tmp
