#include "ui.h"
using Clock = chrono::steady_clock;
int main() {
  setlocale(LC_CTYPE, "C.UTF-8");
  signal(SIGTERM, [](int) { quitting = 1; });
  signal(SIGINT, [](int) { quitting = 1; });
  av_log_set_level(AV_LOG_ERROR);
  Panel panel;
  if (!panel.openPanel())
    return 1;
  int fd = open(env("PLUMOS_INPUT_EVENT", "/dev/input/by-path/platform-singleadc-joypad-event-joystick").c_str(),
                O_RDONLY | O_NONBLOCK);
  if (fd < 0)
    return 2;
  App app;
  rect(0, 0, W, H, bg);
  label("plumOS Music", C, H / 2 - (tall ? 26 : 16), accent, tall ? 4 : 2);
  panel.present();
  scan();
  app.init();
  app.player.start();
  bool select = false, start = false, sleeping = false;
  int axis = 0, frames = 0;
  auto begin = Clock::now(), held = begin, repeat = begin, log = begin,
       frame = begin, save = begin;
  while (!quitting) {
    auto now = Clock::now();
    clockSec = chrono::duration<float>(now - begin).count();
    input_event e;
    while (read(fd, &e, sizeof e) == sizeof e) {
      if (e.type == EV_KEY && e.value != 2) {
        int k = e.code;
        if (k == BTN_SELECT || k == BTN_START) {
          bool &down = k == BTN_SELECT ? select : start;
          if (e.value) {
            down = true;
            if (select && start)
              quitting = 1;
          } else {
            if (down && !quitting)
              app.key(k);
            down = false;
          }
        } else {
          if (k >= BTN_DPAD_UP && k <= BTN_DPAD_RIGHT) {
            static const int dirs[] = {KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT};
            k = dirs[k - BTN_DPAD_UP];
          }
          if (k == KEY_UP || k == KEY_DOWN || k == KEY_LEFT || k == KEY_RIGHT) {
            if (e.value) {
              axis = k;
              held = now;
              repeat = now + chrono::milliseconds(420);
            } else if (axis == k)
              axis = 0;
          }
          if (e.value)
            app.key(k);
        }
      } else if (e.type == EV_ABS && (e.code == 16 || e.code == 17)) {
        axis = !e.value       ? 0
               : e.code == 16 ? (e.value < 0 ? KEY_LEFT : KEY_RIGHT)
                              : (e.value < 0 ? KEY_UP : KEY_DOWN);
        if (axis) {
          held = now;
          repeat = now + chrono::milliseconds(420);
          app.key(axis);
        }
      }
    }
    if (axis && now > repeat) {
      app.key(axis, now - held > chrono::seconds(2) ? 4 : 1);
      repeat = now + chrono::milliseconds(135);
    }
    if (now >= frame) {
      app.draw();
      if (!app.blank || !sleeping)
        panel.present();
      if (sleeping != app.blank) {
        sleeping = app.blank;
        panel.blank(sleeping);
      }
      frames++;
      frame = max(frame + chrono::microseconds(app.blank ? 50000 : 16667), now);
    }
    if (now - save > chrono::seconds(30)) {
      app.save();
      save = now;
    }
    if (now - log > chrono::seconds(2)) {
      if (getenv("PLUMOS_MUSIC_TRACE"))
        fprintf(stderr,
                "page %d row %d theme %d track %d pos %ld pause %d fps %.1f\n",
                app.page, app.sel, app.theme, app.active, long(app.pos),
                int(app.player.paused),
                frames / chrono::duration<double>(now - log).count());
      frames = 0;
      log = now;
    }
    pollfd d{fd, POLLIN, 0};
    poll(&d, 1,
         clamp(int(chrono::duration_cast<chrono::milliseconds>(frame -
                                                               Clock::now())
                       .count()),
               0, 20));
  }
  if (sleeping)
    panel.blank(false);
  app.player.stop();
  app.sync();
  app.save();
  close(fd);
}
