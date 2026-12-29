#pragma once
#include <xf86drm.h>
#include <xf86drmMode.h>

// Render in logical landscape coordinates. Scale in scanout order for the
// internal LCD, with the same physical orientation as the update screen.
struct Panel {
  int fd = -1;
  uint32_t crtc = 0, connector = 0;
  drmModeModeInfo mode{};
  struct Buffer {
    drm_mode_create_dumb bo{};
    uint32_t id = 0;
    Color *pixels = nullptr;
  } buffers[2];
  int next = 0, angle = 0;
  vector<int> columns, rows;
  string power;
  int previous = -1;

  bool layout(int width, int height, const string &name) {
    angle = 0;
    if (width < height) {
      if (name == "Anbernic RG ARC" || name == "GameMT E5 Plus")
        angle = 90;
      else if (lower(name) == "powkiddy rgb10 max 3" ||
               lower(name) == "powkiddy rgb10max3")
        angle = 270;
    }
    int w = angle ? height : width, h = angle ? width : height;
    if (w < h || w > 2*h || !h)
      return false;
    W = max(384, (w*288 + h/2)/h);
    H = max(288, (h*384 + w/2)/w);
    C = W/2;
    columns.resize(width);
    rows.resize(height);
    for (int x = 0; x < width; ++x)
      columns[x] = angle ? (angle == 90 ? width-1-x : x)*H/width*W : x*W/width;
    for (int y = 0; y < height; ++y)
      rows[y] = angle ? (angle == 90 ? y : height-1-y)*W/height : y*H/height*W;
    return true;
  }

  bool openPanel() {
    uLongf n = sizeof layers;
    if (uncompress((Bytef *)layers, &n, sprites, sizeof sprites) != Z_OK)
      return false;
    n = sizeof font;
    if (uncompress(font, &n, glyphs, sizeof glyphs) != Z_OK)
      return false;
    fd = open(env("PLUMOS_DRM_DEVICE", "/dev/dri/card0").c_str(), O_RDWR | O_CLOEXEC);
    if (fd < 0)
      return false;
    auto res = drmModeGetResources(fd);
    if (!res)
      return false;
    for (int i = 0; !connector && i < res->count_connectors; ++i) {
      auto c = drmModeGetConnector(fd, res->connectors[i]);
      if (!c)
        continue;
      if (c->connector_type == DRM_MODE_CONNECTOR_DSI &&
          c->connection == DRM_MODE_CONNECTED && c->count_modes) {
        connector = c->connector_id;
        mode = c->modes[0];
        for (int j = 0; j < c->count_modes; ++j)
          if (c->modes[j].type & DRM_MODE_TYPE_PREFERRED) {
            mode = c->modes[j];
            break;
          }
        uint32_t possible = 0;
        for (int j = 0; j < c->count_encoders; ++j) {
          auto enc = drmModeGetEncoder(fd, c->encoders[j]);
          if (!enc) continue;
          if (enc->encoder_id == c->encoder_id)
            crtc = enc->crtc_id;
          possible |= enc->possible_crtcs;
          drmModeFreeEncoder(enc);
        }
        for (int j = 0; !crtc && j < res->count_crtcs; ++j)
          if (possible & (1u << j)) crtc = res->crtcs[j];
      }
      drmModeFreeConnector(c);
    }
    drmModeFreeResources(res);
    string name = readfile("/proc/device-tree/model").c_str();
    if (!crtc || !layout(mode.hdisplay, mode.vdisplay, name))
      return false;
    for (auto &b : buffers) {
      b.bo.width = mode.hdisplay;
      b.bo.height = mode.vdisplay;
      b.bo.bpp = 32;
      if (drmIoctl(fd, DRM_IOCTL_MODE_CREATE_DUMB, &b.bo)) return false;
      drm_mode_map_dumb map{};
      map.handle = b.bo.handle;
      if (drmModeAddFB(fd, b.bo.width, b.bo.height, 24, 32, b.bo.pitch,
                       b.bo.handle, &b.id) ||
          drmIoctl(fd, DRM_IOCTL_MODE_MAP_DUMB, &map))
        return false;
      b.pixels = (Color *)mmap(nullptr, b.bo.size, PROT_WRITE | PROT_READ,
                               MAP_SHARED, fd, map.offset);
      if (b.pixels == MAP_FAILED) return false;
    }
    next = 1;
    return !drmModeSetCrtc(fd, crtc, buffers[0].id, 0, 0, &connector, 1, &mode);
  }

  void present() {
    auto &b = buffers[next];
    Color *dst = b.pixels;
    for (int offset : rows) {
      const auto *line = screen + offset;
      for (size_t x = 0; x < columns.size(); ++x)
        dst[x] = line[columns[x]];
      dst += b.bo.pitch / sizeof(Color);
    }
    if (drmModePageFlip(fd, crtc, b.id, DRM_MODE_PAGE_FLIP_EVENT, nullptr)) {
      if (drmModeSetCrtc(fd, crtc, b.id, 0, 0, &connector, 1, &mode))
        quitting = 1;
    } else {
      pollfd event{fd, POLLIN, 0};
      drmEventContext ctx{};
      ctx.version = 2;
      if (poll(&event, 1, 500) <= 0 || !(event.revents & POLLIN) ||
          drmHandleEvent(fd, &ctx) < 0)
        quitting = 1;
    }
    next ^= 1;
  }
  void blank(bool off) {
    if (off && previous < 0) {
      error_code ec;
      for (auto &entry : fs::directory_iterator("/sys/class/backlight", ec)) {
        power = entry.path() / "bl_power";
        int saved;
        if (!(ifstream(power) >> saved)) continue;
        ofstream out(power);
        out << 4;
        out.close();
        if (out) {
          previous = saved;
          break;
        }
      }
    } else if (!off && previous >= 0) {
      ofstream out(power);
      out << previous;
      out.close();
      if (out) previous = -1;
    }
  }
  ~Panel() {
    blank(false);
    for (auto &b : buffers) {
      if (b.pixels && b.pixels != MAP_FAILED) munmap(b.pixels, b.bo.size);
      if (b.id) drmModeRmFB(fd, b.id);
    }
    if (fd >= 0) close(fd);
  }
};
