FROM node:24-slim AS build
ENV PNPM_HOME=/pnpm PATH=/pnpm:$PATH NEXT_TELEMETRY_DISABLED=1
RUN corepack enable && corepack prepare pnpm@11.16.0 --activate
WORKDIR /srv/web
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
RUN pnpm build && pnpm prune --prod

FROM node:24-slim
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3176 HOSTNAME=0.0.0.0
WORKDIR /srv/web
COPY --from=build --chown=node:node /srv/web/package.json ./package.json
COPY --from=build --chown=node:node /srv/web/next.config.ts ./next.config.ts
COPY --from=build --chown=node:node /srv/web/node_modules ./node_modules
COPY --from=build --chown=node:node /srv/web/.next ./.next
COPY --from=build --chown=node:node /srv/web/public ./public
USER node
EXPOSE 3176
CMD ["node_modules/.bin/next", "start", "--hostname", "0.0.0.0", "--port", "3176"]
