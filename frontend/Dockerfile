# frontend/Dockerfile
#
# Multi-stage build: Vite/React production build -> static nginx serve.
#
# For local development with hot-reload, do NOT use this image — see
# docker-compose.dev.yml, which builds against the `build` stage below and
# runs `npm run dev` directly instead of shipping the compiled bundle.

# ---------------------------------------------------------------------------
# Stage 1: build — install deps and produce the static production bundle.
# (Also reused, with target: build, by docker-compose.dev.yml for hot-reload.)
# ---------------------------------------------------------------------------
FROM node:20-alpine AS build

WORKDIR /app

COPY package*.json ./
RUN npm ci

COPY . .

# Only needed if the frontend is served from a different origin than the
# backend/nginx proxy (see src/services/api.ts) — leave unset to use the
# relative "/api/v1" default that goes through nginx's reverse proxy.
ARG VITE_API_URL=""
ENV VITE_API_URL=$VITE_API_URL

RUN npm run build

# ---------------------------------------------------------------------------
# Stage 2: production — serve the built bundle with nginx, proxying /api to
# the backend service (see nginx.conf).
# ---------------------------------------------------------------------------
FROM nginx:1.27-alpine AS production

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -qO- http://127.0.0.1:80/ >/dev/null 2>&1 || exit 1

CMD ["nginx", "-g", "daemon off;"]
