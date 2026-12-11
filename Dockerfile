FROM node:24-bookworm AS frontend
WORKDIR /build
COPY vendor/strata-host-0.2.29.tar.gz /tmp/source.tar.gz
COPY ui /patch/ui
COPY scripts/prepare_ui.py /patch/scripts/prepare_ui.py
RUN echo "901783445bbfa0bf794436ac8c1a0b920975c1b3fd0065b14ac3c86d3d28a9f6  /tmp/source.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/source.tar.gz -C /build \
    && python3 /patch/scripts/prepare_ui.py /build/app/host \
    && cd /build/app/host && npm ci --ignore-scripts --no-audit --no-fund \
    && npm run typecheck && npm run build

FROM ubuntu:24.04
ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl openssl gnupg python3 gosu supervisor nginx-light novnc websockify \
    xvfb x11vnc x11-utils openbox dbus-x11 xauth scrot \
    libgtk-3-0t64 libwebkit2gtk-4.1-0 libayatana-appindicator3-1 librsvg2-2 \
    libvulkan1 mesa-vulkan-drivers libgl1-mesa-dri libegl1 libgbm1 libnss3 libnuma1 libdrm-amdgpu1 \
    fonts-noto-core fonts-noto-cjk xdg-utils zenity \
    && rm -rf /var/lib/apt/lists/*
ARG STRATA_APP_URL=https://github.com/Niko1221/Strata/releases/download/v0.2.29/Strata-0.2.29-linux-x86_64.AppImage
ARG STRATA_APP_SHA256=300b7f3008de8647ceecf46f265fe26804826bd53e0880660ad7e46c0ef66ddb
RUN mkdir -p /opt/strata /opt/fnos /viewer /gateway /data \
    && curl --fail --location --retry 4 "$STRATA_APP_URL" -o /opt/strata/Strata.AppImage \
    && echo "$STRATA_APP_SHA256  /opt/strata/Strata.AppImage" | sha256sum -c - \
    && chmod 755 /opt/strata/Strata.AppImage
COPY docker/ /opt/fnos/
COPY viewer/ /viewer/
COPY ui/public/ /viewer/fnos/
COPY --from=frontend /build/app/host/dist/ /opt/strata-fnos-ui/
COPY LICENSE.upstream /opt/strata/LICENSE
RUN chmod 755 /opt/fnos/*.sh \
    && ln -s /usr/share/novnc/core /viewer/core \
    && ln -s /usr/share/novnc/vendor /viewer/vendor
ENV DISPLAY=:99 HOME=/data/home STRATA_HOME=/data/state \
    STRATA_MODELS_DIR=/data/state/models STRATA_WORKSPACE=/data/workspace \
    XDG_DATA_HOME=/data/home/.local/share XDG_CONFIG_HOME=/data/home/.config \
    STRATA_SHARE_PORT=8787 STRATA_HOST_PORT=47831 STRATA_UI_MODE=window \
    LIBGL_ALWAYS_SOFTWARE=1 WEBKIT_DISABLE_COMPOSITING_MODE=1 \
    APPIMAGE_EXTRACT_AND_RUN=1 PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
LABEL org.opencontainers.image.title="Strata for fnOS" \
      org.opencontainers.image.version="0.2.29" \
      org.opencontainers.image.authors="strata" \
      org.opencontainers.image.vendor="伯承" \
      org.opencontainers.image.source="https://github.com/Bocheng8/strata-fnos"
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=3 \
    CMD python3 /opt/fnos/health.py
ENTRYPOINT ["/opt/fnos/entrypoint.sh"]
