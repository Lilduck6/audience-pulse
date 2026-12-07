FROM node:26-alpine AS build
WORKDIR /web
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM node:26-bookworm AS browser-tests
WORKDIR /web
COPY web/package*.json ./
RUN npm ci && npx playwright install --with-deps chromium
COPY web/playwright.config.ts .
COPY web/e2e e2e
CMD ["npx", "playwright", "test"]

FROM nginx:stable-alpine
COPY web/nginx.conf /etc/nginx/nginx.conf
COPY --from=build /web/dist /usr/share/nginx/html
USER nginx
ENTRYPOINT ["nginx"]
CMD ["-g", "daemon off;"]
