FROM node:22-bookworm-slim AS build
WORKDIR /web
COPY apps/web/ ./
ARG NEXT_PUBLIC_GRIDFLEX_API=http://127.0.0.1:8000
ENV NEXT_PUBLIC_GRIDFLEX_API=$NEXT_PUBLIC_GRIDFLEX_API NEXT_TELEMETRY_DISABLED=1
RUN npm ci && npm run build

FROM node:22-bookworm-slim
WORKDIR /web
COPY --from=build --chown=node:node /web/.next/standalone ./
COPY --from=build --chown=node:node /web/.next/static ./.next/static
COPY --from=build --chown=node:node /web/public ./public
ENV HOSTNAME=0.0.0.0 PORT=3000
USER node
EXPOSE 3000
CMD ["node","server.js"]
