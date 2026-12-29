#include "art.h"
#include <cassert>
int main() {
  Panel panel;
  auto check = [&](int w, int h, const char *name, int angle) {
    assert(panel.layout(w, h, name) && panel.angle == angle);
    assert(W * H <= int(std::size(screen)));
    assert(W >= 384 && H >= 288);
    auto at = [&](int x, int y) {return panel.columns[x] + panel.rows[y];};
    assert(at(angle == 90 ? w-1 : 0, angle == 270 ? h-1 : 0) == 0);
    assert(at(angle == 90 ? 0 : w-1, angle == 270 ? 0 : h-1) == W*H-1);
    for (int x : panel.columns)
      for (int y : panel.rows) assert(x+y >= 0 && x+y < W*H);
  };
  check(640, 480, "Anbernic RG353M", 0);
  check(720, 720, "Powkiddy RGB30", 0);
  check(960, 544, "Anbernic RG503", 0);
  check(480, 640, "Anbernic RG ARC", 90);
  check(720, 1280, "GameMT E5 Plus", 90);
  check(720, 1280, "Powkiddy RGB10 Max 3", 270);
}
