FROM node:22-slim AS build
WORKDIR /build
COPY ts/package.json ts/package-lock.json ./
RUN npm ci
COPY ts/tsconfig.json ts/tsconfig.build.json ./
COPY ts/src ./src
RUN npm run build

FROM node:22-slim
ENV NODE_ENV=production \
    DISPATCHER_HOST=0.0.0.0 \
    DISPATCHER_PORT=8787 \
    DISPATCHER_CATALOG=/app/models.json \
    DISPATCHER_LEDGER_PATH=/data/dispatcher-ledger.jsonl
WORKDIR /app
COPY ts/package.json ts/package-lock.json ./
RUN npm ci --omit=dev && mkdir /data && chown node:node /data
COPY --from=build /build/dist ./dist
COPY models.json ./
# Numeric so Kubernetes can verify runAsNonRoot. This is the image's built-in "node" user.
USER 1000:1000
EXPOSE 8787
CMD ["node", "dist/cli.js", "serve"]
