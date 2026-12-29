#pragma once

// Only scale the original 300x150 animated illustration. The labels,
// transport and meters are drawn directly in physical LCD pixels.
void portraitArt(int theme, int id, int previous, int next, double seconds,
                 double progress, const array<float, 32> &bars,
                 const array<float, 512> &wave) {
  constexpr int center = 242;
  if (theme == 6) {
    imageAt(previous, 52, center, 180, 0, false, true);
    imageAt(next, W - 52, center, 180, 0, false, true);
    rect(C - 165, center - 165, 330, 330, accent);
    imageAt(id, C, center, 318);
    int n = 6 + 4 * sin(seconds * 3);
    rect(C - 120 - n, center - 110, 2 * n + 1, 2, white);
    rect(C - 120, center - 110 - n, 2, 2 * n + 1, white);
  } else if (theme == 5) {
    for (int i = 0; i < 32; ++i) {
      int x = 17 + i * 14, h = bars[i] * 32;
      for (int j = 0; j < 32; ++j)
        rect(x, 321 - j * 7, 11, 5,
             j >= h   ? ink
             : j > 25 ? orange
             : j > 18 ? gold
                      : accent);
      rect(x, 319 - h * 7, 11, 2, fg);
      for (int j = 0; j < h / 4; ++j)
        rect(x, 331 + j * 7, 11, 4, muted);
    }
    for (int i = 1; i < 446; ++i)
      line(16 + i, center - 92 * tanh(wave[i - 1] * 12), 17 + i,
           center - 92 * tanh(wave[i] * 12), fg, 2);
  } else {
    art(theme, center, seconds, progress, id, previous, next, bars, wave);
    // Only the room uses the entire width of the source. The others fit
    // in the middle 240 columns and retain an exact two-pixel dot pitch.
    static Color tile[150][300];
    for (int j = 0; j < 150; ++j)
      copy_n(screen + (center - 75 + j) * W + C - 150, 300, tile[j]);
    int h = theme == 7 ? 240 : 300;
    for (int y = 0; y < h; ++y) {
      auto src = tile[y * 150 / h];
      auto dst = screen + (center - h / 2 + y) * W;
      for (int x = 0; x < W; ++x)
        dst[x] = src[150 + (x * 150 / h) - (W / 2 * 150 / h)];
    }
  }
  // Reserve the same baseline for the metadata in all eight themes.
  for (int i = 0; i < 32; ++i) {
    int h = 3 + int(36 * bars[i]);
    rect(17 + 14 * i, 461 - h, 11, h, bars[i] > .86f ? orange : accent);
  }
}
