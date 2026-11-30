FROM node:24-slim AS build
ENV PNPM_HOME=/pnpm PATH=/pnpm:$PATH NEXT_TELEMETRY_DISABLED=1
RUN corepack enable && corepack prepare pnpm@11.16.0 --activate
WORKDIR /srv/web
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
RUN NEXT_OUTPUT_STANDALONE=1 pnpm build

# Next.js standalone output: only the traced server files, static assets and public/.
FROM node:24-slim
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3176 HOSTNAME=0.0.0.0
WORKDIR /srv/web
COPY --from=build --chown=node:node /srv/web/.next/standalone ./
COPY --from=build --chown=node:node /srv/web/.next/static ./.next/static
COPY --from=build --chown=node:node /srv/web/public ./public
USER node
EXPOSE 3176
CMD ["node", "server.js"]
