#pragma once
#include "library.h"
#include "resources.h"
#include <fcntl.h>
#include <jpeglib.h>
#include <linux/input.h>
#include <png.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <zlib.h>
using Color = uint32_t;
using Cover = array<Color, 128 * 128>;
static Color layers[6 * 45000 + 4 * 16384], screen[480 * 800];
static unsigned char font[65536 * 27];
Color bg = 0x0d1019, fg = 0xfff4df, accent = 0xbcf695, ink = 0x102919,
      muted = 0xa2a9bd;
const Color dark = 0x10141f, gold = 0xffd068, orange = 0xff814a,
            white = 0xfff4d9, metal = 0x8991a4;
int W = 512, H = 288, C = 256;
bool tall = false;
#include "panel.h"
struct JError {
  jpeg_error_mgr base;
  jmp_buf escape;
};
bool decode(Cover &pic, const uint8_t *d, size_t n) {
  if (n < 8 || n > 16 * 1024 * 1024)
    return false;
  auto put = [&](int x, int y, const uint8_t *b) {
    pic[y * 128 + x] = b[0] << 16 | b[1] << 8 | b[2];
  };
  if (!png_sig_cmp(d, 0, 8)) {
    png_image im{};
    im.version = PNG_IMAGE_VERSION;
    if (!png_image_begin_read_from_memory(&im, d, n))
      return false;
    im.format = PNG_FORMAT_RGB;
    if (uint64_t(im.width) * im.height > 12000000) {
      png_image_free(&im);
      return false;
    }
    vector<uint8_t> buf(PNG_IMAGE_SIZE(im));
    if (!png_image_finish_read(&im, nullptr, buf.data(), 0, nullptr)) {
      png_image_free(&im);
      return false;
    }
    for (int y = 0; y < 128; y++)
      for (int x = 0; x < 128; x++)
        put(x, y,
            &buf[3 * ((y * im.height / 128) * im.width + x * im.width / 128)]);
    png_image_free(&im);
    return true;
  }
  if (d[0] != 255 || d[1] != 216)
    return false;
  jpeg_decompress_struct c{};
  JError e{};
  c.err = jpeg_std_error(&e.base);
  e.base.error_exit = [](j_common_ptr p) {
    longjmp(((JError *)p->err)->escape, 1);
  };
  if (setjmp(e.escape)) {
    jpeg_destroy_decompress(&c);
    return false;
  }
  jpeg_create_decompress(&c);
  jpeg_mem_src(&c, d, n);
  jpeg_read_header(&c, TRUE);
  if (uint64_t(c.image_width) * c.image_height > 36000000) {
    jpeg_destroy_decompress(&c);
    return false;
  }
  c.out_color_space = JCS_RGB;
  c.scale_num = 1;
  c.scale_denom = clamp(min(c.image_width, c.image_height) / 128, 1u, 8u);
  jpeg_start_decompress(&c);
  auto row =
      c.mem->alloc_sarray((j_common_ptr)&c, JPOOL_IMAGE, c.output_width * 3, 1);
  int y = 0;
  while (c.output_scanline < c.output_height) {
    auto j = c.output_scanline;
    jpeg_read_scanlines(&c, row, 1);
    while (y < 128 && y * c.output_height / 128 == j) {
      for (int x = 0; x < 128; x++)
        put(x, y, row[0] + 3 * (x * c.output_width / 128));
      y++;
    }
  }
  jpeg_finish_decompress(&c);
  jpeg_destroy_decompress(&c);
  return true;
}
const Cover &cover(int id) {
  static list<pair<int, Cover>> cache;
  for (auto it = cache.begin(); it != cache.end(); ++it)
    if (it->first == id) {
      cache.splice(cache.begin(), cache, it);
      return cache.front().second;
    }
  if (cache.size() >= 5)
    cache.pop_back();
  cache.emplace_front();
  cache.front().first = id;
  auto &pic = cache.front().second;
  auto p = tracks[id].file;
  Media m(p);
  if (m.f)
    for (unsigned i = 0; i < m.f->nb_streams; i++) {
      auto &pkt = m.f->streams[i]->attached_pic;
      if (pkt.data && decode(pic, pkt.data, pkt.size)) {
        return pic;
      }
    }
  for (string base : {p.stem().string(), string("cover"), string("folder"),
                      string("front"), string("Cover"), string("Folder")})
    for (auto ext : {".jpg", ".png", ".jpeg"}) {
      auto file = p.parent_path() / (base + ext);
      error_code ec;
      if (fs::file_size(file, ec) > 16 * 1024 * 1024 || ec)
        continue;
      auto b = readfile(file);
      if (decode(pic, (const uint8_t *)b.data(), b.size()))
        return pic;
    }
  copy_n(layers + 6 * 45000 + id % 4 * 16384, 16384, pic.begin());
  return pic;
}
void rect(int x, int y, int w, int h, Color c) {
  int a = max(0, x), b = min(W, x + w);
  if (b <= a)
    return;
  for (int j = max(y, 0); j < min(y + h, H); j++)
    fill(screen + j * W + a, screen + j * W + b, c | 0xff000000);
}
void circle(int x, int y, int r, Color c) {
  for (int j = -r; j <= r; j++) {
    int dx = sqrt(r * r - j * j);
    rect(x - dx, y + j, dx * 2 + 1, 1, c);
  }
}
void line(int x, int y, int u, int v, Color c, int w = 1) {
  int n = max({1, abs(x - u), abs(y - v)});
  for (int i = 0; i <= n; i++)
    rect(x + (u - x) * i / n, y + (v - y) * i / n, w, w, c);
}
float clockSec = 0;
void label(string s, int cx, int y, Color col, int z = 1, int width = 0,
           int align = 0) {
  if (!width)
    width = W - 18;
  vector<const uint8_t *> chars;
  int len = 0;
  const char *p = s.c_str();
  mbstate_t state{};
  while (*p) {
    wchar_t ch;
    size_t n = mbrtowc(&ch, p, strlen(p), &state);
    if (n > 4 || !n) {
      p++;
      state = {};
      continue;
    }
    p += n;
    if (ch == 0x2014)
      ch = '-';
    // FAT filenames copied from macOS often use combining kana marks.
    if (ch == 0x3099 || ch == 0x309a)
      ch += 2;
    auto g = font + 27 * ((unsigned)ch < 65536 ? ch : 63);
    if (ch == 0x2022)
      g = font + 27 * 42;
    if (!*g)
      g = font + 27 * 63;
    chars.push_back(g);
    len += *g * z;
  }
  int l = cx - (align == 0 ? width / 2 : align > 0 ? width : 0), r = l + width;
  int x = len > width ? l - max(0, int(fmod(clockSec * 22, len + 40)) - 24)
                      : cx - (align == 0  ? len / 2
                              : align > 0 ? len
                                          : 0);
  for (int repeat = 0; repeat < 1 + (len > width); repeat++) {
    for (auto g : chars) {
      if (x < r && x + *g * z > l)
        for (int j = 0; j < 13; j++)
          for (int i = 0; i < *g; i++)
            if (g[1 + j * 2 + i / 8] & (128 >> (i % 8))) {
              int a = x + i * z, b = max(a, l);
              rect(b, y + j * z, min(a + z, r) - b, z, col);
            }
      x += *g * z;
    }
    x += 40;
  }
}
void imageAt(int id, int x, int y, int d, double angle = 0, bool disc = false,
             bool dim = false) {
  auto &pic = cover(id);
  double a = cos(angle) * 128 / d, b = sin(angle) * 128 / d;
  for (int j = -d / 2; j < d / 2; j++)
    for (int i = -d / 2; i < d / 2; i++) {
      if (disc && i * i + j * j > d * d / 4)
        continue;
      auto c = pic[clamp(int(64 + j * a - i * b), 0, 127) * 128 +
                   clamp(int(64 + i * a + j * b), 0, 127)];
      rect(x + i, y + j, 1, 1, dim ? (c & 0xfefefe) >> 1 : c);
    }
}
void art(int theme, int y, double t, double p, int id, int prev, int next,
         const array<float, 32> &bars, const array<float, 512> &wave) {
  int x = C;
  if (theme < 5 || theme == 7) {
    auto s = layers + (theme == 7 ? 5 : theme) * 45000;
    for (int j = -75; j < 75; j++)
      for (int i = -150; i < 150; i++) {
        auto c = *s++;
        if (c && x + i >= 0 && x + i < W)
          screen[(y + j) * W + x + i] = c;
      }
  }
  auto reel = [&](int a, int b, int r) {
    circle(a, b, r, 0x090a12);
    circle(a, b, r - 2, 0x302736);
    circle(a, b, 13, dark);
    circle(a, b, 11, white);
    circle(a, b, 8, dark);
    for (int j = 0; j < 6; j++) {
      double d = j * M_PI / 3 + t * 2.3;
      line(a + 6 * cos(d) - 1, b + 6 * sin(d) - 1, a + 9 * cos(d) - 1,
           b + 9 * sin(d) - 1, white, 3);
    }
  };
  if (theme == 0) {
    label(tracks[id].album, x - 7, y - 52, dark, 2, 112);
    reel(x - 48, y + 2, 28 - 10 * p);
    reel(x + 48, y + 2, 18 + 10 * p);
  }
  if (theme == 4) {
    reel(x - 23, y - 10, 20);
    reel(x + 23, y - 10, 18);
  }
  if (theme == 1) {
    imageAt(id, x - 14, y - 1, 42, t * 3.49, true);
    circle(x - 14, y - 1, 3, white);
    int a = x + 37 - 34 * p;
    for (int i : {6, 4, 2}) {
      auto c = i == 6 ? dark : i == 4 ? metal : white;
      line(x + 64, y - 52, a + 16, y + 17, c, i);
      line(a + 16, y + 17, a, y + 32, c, i);
    }
    rect(a - 5, y + 28, 12, 15, dark);
    rect(a - 4, y + 37, 10, 5, orange);
    circle(x + 69, y + 51, 4, accent);
  }
  if (theme == 2) {
    for (int i = 0; i < 4; i++) {
      double d = t * -0.5 + i * M_PI / 2;
      line(x + 41 * cos(d), y + 41 * sin(d), x + 59 * cos(d), y + 59 * sin(d),
           white, 2);
    }
    imageAt(id, x, y - 1, 76, t * 1.2, true);
    circle(x, y - 1, 14, white);
    circle(x, y - 1, 11, metal);
    circle(x, y - 1, 8, dark);
    circle(x, y - 1, 4, metal);
  }
  if (theme == 3) {
    circle(x - 14, y - 2, 54, 0x8092ce);
    for (int i = 0; i < 16; i++) {
      double d = t * 1.3 + i * M_PI / 8;
      line(x - 14, y - 2, x - 14 + 51 * cos(d), y - 2 + 51 * sin(d),
           i % 2 ? 0xc8bafb : 0x92deed, 2);
    }
    circle(x - 14, y - 2, 17, metal);
    circle(x - 14, y - 2, 12, white);
    circle(x - 14, y - 2, 7, dark);
    rect(x + 24, y - 69, 41, 104, 0xced4e8);
    label("MD", x + 44, y - 56, dark, 2);
    rect(x - 73, y + 12, 146, 43, dark);
    rect(x - 68, y + 17, 136, 33, accent);
    label("MD " + to_string(id + 1) + "       SP", x, y + 18, ink);
    for (int i = 0; i < 31; i++)
      for (int j = 0; j < bars[i] * 5; j++)
        rect(x + i * 4 - 61, y + 45 - 3 * j, 3, 2, ink);
  }
  if (theme == 5) {
    for (int i = 0; i < 32; i++) {
      int h = bars[i] * 26;
      for (int j = 0; j < 27; j++)
        rect(x + i * 9 - 143, y + 40 - j * 4, 7, 3,
             j < h ? (j > 20   ? orange
                      : j > 15 ? gold
                               : accent)
                   : ink);
      rect(x + i * 9 - 143, y + 38 - h * 4, 7, 1, fg);
      for (int j = 0; j < h / 4; j++)
        rect(x + i * 9 - 143, y + 44 + j * 3, 7, 2, muted);
    }
    for (int i = 1; i < 280; i++)
      line(x + i - 141, y - 42 * tanh(wave[i - 1] * 12), x + i - 140,
           y - 42 * tanh(wave[i] * 12), fg, 2);
  }
  if (theme == 6) {
    imageAt(prev, x - 111, y, 96, 0, false, true);
    imageAt(next, x + 111, y, 96, 0, false, true);
    rect(x - 74, y - 74, 148, 148, ink);
    imageAt(id, x, y, 142);
    int n = 3 + 2 * sin(t * 3);
    rect(x - 51 - n, y - 45, 2 * n + 1, 1, white);
    rect(x - 51, y - 45 - n, 1, 2 * n + 1, white);
  }
  if (theme == 7) {
    for (int i = 0; i < 42; i++) {
      int a = x - 99 + (i * 43) % 180, b = y - 63 + fmod(i * 17 + t * 48, 78);
      if (a > x - 35 || b < y - 34)
        line(a, b, a - 2, b + 6, 0xbab4d2);
    }
    imageAt(id, x - 82, y, 36);
    for (int i = 0; i < 5; i++) {
      int h = bars[i * 3] * 26;
      rect(x - 60 + 3 * i, y + 16 - h, 2, h, accent);
    }
    int b = y + 12 + round(sin(t * 2));
    circle(x + 82, y + 27, 13, dark);
    circle(x + 81, b, 11, dark);
    for (int i = 0; i < 8; i++) {
      rect(x + 70, b - 11 + i, i + 1, 1, dark);
      rect(x + 92 - i, b - 11 + i, i + 1, 1, dark);
    }
    for (int i = 0; i < 24; i++)
      rect(x + 87 + i, y + 32 + sin(i * .25 + t * 2) * 3, 4, 4, dark);
    rect(x + 72, b, 3, 2, gold);
    rect(x + 82, b, 3, 2, gold);
  }
}
