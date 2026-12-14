#pragma once

#include <string.h>

/* Built-in launchers count as ROMs. Pyxel is pinned but only counts user games. */
static int plumos_top_visible(const char *id, long rom_count, int pinned,
                              int show_empty, int show_builtins) {
  if (!show_builtins) {
    if (strcmp(id, "2048") == 0 || strcmp(id, "mrboom") == 0) {
      return 0;
    }
    if (strcmp(id, "pyxel") == 0) {
      return rom_count > 0;
    }
  }
  return show_empty || rom_count > 0 || pinned;
}
