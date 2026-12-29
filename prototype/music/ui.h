#pragma once
#include "art.h"
#include "audio.h"
const char *themes[] = {"Cassette", "Vinyl",    "CD Player", "MiniDisc",
                        "Walkman",  "Spectrum", "Album Art", "Pixel Room"};
int lang = 0;
string tr(int i) {
  static const char *rows[][6] = {
      {"Songs", "曲", "歌曲", "Faixas", "Titres", "Titel"},
      {"Artists", "アーティスト", "艺术家", "Artistas", "Artistes", "Künstler"},
      {"Albums", "アルバム", "专辑", "Álbuns", "Albums", "Alben"},
      {"Genres", "ジャンル", "流派", "Gêneros", "Genres", "Genres"},
      {"Folders", "フォルダ", "文件夹", "Pastas", "Dossiers", "Ordner"},
      {"Favorites", "お気に入り", "收藏", "Favoritos", "Favoris", "Favoriten"},
      {"Playlists", "プレイリスト", "播放列表", "Listas", "Playlists",
       "Listen"},
      {"Queue", "再生キュー", "播放队列", "Fila", "File", "Warteschlange"},
      {"Library", "ライブラリ", "音乐库", "Biblioteca", "Bibliothèque",
       "Bibliothek"},
      {"Settings", "設定", "设置", "Ajustes", "Réglages", "Optionen"},
      {"Theme", "テーマ", "主题", "Tema", "Thème", "Design"},
      {"Playback", "再生方法", "播放模式", "Modo", "Lecture", "Wiedergabe"},
      {"Crossfade", "クロスフェード", "交叉淡化", "Transição", "Fondu",
       "Überblenden"},
      {"Lyrics", "歌詞", "歌词", "Letras", "Paroles", "Songtexte"},
      {"LED sync", "LED連動", "灯光同步", "Luz LED", "LED audio", "LED-Takt"},
      {"Screen off", "画面を消す", "关闭屏幕", "Apagar tela", "Écran noir",
       "Display aus"},
      {"Exit", "終了", "退出", "Sair", "Quitter", "Beenden"},
      {"In order", "順番に再生", "顺序播放", "Em ordem", "En ordre",
       "Reihenfolge"},
      {"Repeat all", "全曲リピート", "全部循环", "Repetir tudo", "Répéter tout",
       "Alle"},
      {"Repeat one", "1曲リピート", "单曲循环", "Repetir uma", "Répéter un",
       "Ein Titel"},
      {"Shuffle", "シャッフル", "随机播放", "Aleatório", "Aléatoire", "Zufall"},
      {"Off", "オフ", "关闭", "Não", "Non", "Aus"},
      {"On", "オン", "开启", "Sim", "Oui", "An"},
      {"Empty", "曲がありません", "暂无歌曲", "Vazio", "Vide", "Leer"},
      {"Resume", "続きから再生", "继续播放", "Retomar", "Reprendre",
       "Fortsetzen"},
      {"Paused", "一時停止", "已暂停", "Pausa", "Pause", "Pause"},
      {"Playing", "再生中", "正在播放", "Tocando", "Lecture", "Wiedergabe"},
      {"Audio error", "音声エラー", "音频错误", "Erro de áudio", "Erreur audio",
       "Audiofehler"},
      {"No artwork", "画像なし", "无图片", "Sem capa", "Sans image",
       "Ohne Bild"},
      {"Skip silence", "無音スキップ", "跳过静音", "Pular silêncio",
       "Saut des silences", "Stille überspringen"}};
  return rows[i][lang];
}
string timecode(int64_t frame) {
  int s = frame / rate;
  char b[32];
  snprintf(b, sizeof b, "%02d:%02d", s / 60, s % 60);
  return b;
}
enum Page { Now, Library, Groups, Tracks, Settings };
#include "portrait.h"
struct App {
  Playback player;
  Page page = Now;
  int theme = 0, mode = 0, fade = 0, cat = 0, sel = 0, group = 0, last = -1,
      active = 0;
  bool trim = false, rg = false, lrc = true, led = false, resume = true,
       blank = false;
  vector<pair<string, Ids>> groups;
  Ids all, queue, base, items;
  set<string> favorites;
  map<int64_t, string> lines;
  int64_t pos = 0;
  array<float, 32> bars{};
  array<float, 512> wave{};
  int id() { return queue[active]; }
  void init() {
    auto sys =
        field(readfile(root + "/config/system/settings.json"), "language");
    for (string name : {"en", "ja", "ch", "pt", "fr", "de"}) {
      if (sys == name + ".lang")
        break;
      lang++;
    }
    lang %= 6;
    all.resize(tracks.size());
    iota(all.begin(), all.end(), 0);
    ifstream f(home + "/music-v2");
    string key, s;
    int eq = 0;
    f >> theme >> mode >> fade >> rg >> eq >> lrc >> led >> resume >> pos >>
        quoted(key);
    theme = clamp(theme, 0, 7);
    mode = clamp(mode, 0, 3);
    fade = clamp(fade, 0, 5);
    player.eq = clamp(eq, 0, 3);
    led = false; // Keep the v2 state field for interchange.
    map<string, int> lookup;
    for (int i : all)
      lookup[tracks[i].key()] = i;
    char type;
    while (f >> type >> quoted(s)) {
      if (type == 'S')
        trim = s == "1";
      if (type == 'F')
        favorites.insert(s);
      if (lookup.count(s)) {
        if (type == 'Q')
          queue.push_back(lookup[s]);
        if (type == 'B')
          base.push_back(lookup[s]);
      }
    }
    if (queue.empty())
      queue = all;
    if (base.empty())
      base = queue;
    if (queue.empty())
      return;
    for (int i = 0; i < (int)queue.size(); i++)
      if (tracks[queue[i]].key() == key) {
        active = i;
        break;
      }
    if (!resume || tracks[id()].key() != key || pos < 0 ||
        pos >= tracks[id()].length())
      pos = 0;
    player.request(queue, active, pos, mode, fade, rg, true, trim);
  }
  void save() {
    string p = home + "/music-v2";
    ofstream f(p + ".tmp");
    f << theme << " " << mode << " " << fade << " " << rg << " " << player.eq
      << " " << lrc << " " << led << " " << resume << " " << pos << " "
      << quoted(queue.empty() ? string() : tracks[id()].key()) << "\n";
    f << "S " << trim << "\n";
    for (auto &s : favorites)
      f << "F " << quoted(s) << "\n";
    for (int i : queue)
      f << "Q " << quoted(tracks[i].key()) << "\n";
    for (int i : base)
      f << "B " << quoted(tracks[i].key()) << "\n";
    f.close();
    if (f)
      rename((p + ".tmp").c_str(), p.c_str());
  }
  void sync() {
    lock_guard g(player.lock);
    active = player.current;
    pos = player.pos;
    bars = player.bins;
    wave = player.wave;
  }
  void play(int i, int64_t offset = 0, bool pause = false) {
    if (queue.empty())
      return;
    active = (i + (int)queue.size()) % int(queue.size());
    pos = offset;
    player.request(queue, active, pos, mode, fade, rg, pause, trim);
  }
  void order(int d) {
    mode = (mode + d + 4) % 4;
    if (queue.empty())
      return;
    int keep = id();
    queue = base;
    if (mode == 3)
      shuffle(queue.begin(), queue.end(), mt19937(random_device{}()));
    play(find(queue.begin(), queue.end(), keep) - queue.begin(), pos,
         player.paused);
  }
  void openCategory(int i) {
    quickQueue = false;
    cat = i;
    sel = 0;
    page = Tracks;
    items.clear();
    groups.clear();
    if (i == 0)
      items = all;
    else if (i == 7) {
      items = queue;
      sel = active;
    } else if (i == 5) {
      for (int j : all)
        if (favorites.count(tracks[j].key()))
          items.push_back(j);
    } else {
      page = Groups;
      if (i == 6)
        groups = lists;
      else {
        map<string, Ids> g;
        for (int j : all) {
          auto &t = tracks[j];
          g[i == 1   ? t.artist
            : i == 2 ? t.album
            : i == 3 ? t.genre
                     : t.file.parent_path().string()]
              .push_back(j);
        }
        for (auto &[s, a] : g)
          groups.emplace_back(s, move(a));
      }
    }
  }
  int size() {
    return page == Library    ? 8
           : page == Settings ? 10
           : page == Groups   ? groups.size()
                              : items.size();
  }
  void change(int d) {
    switch (sel) {
    case 0:
      theme = (theme + d + 8) % 8;
      break;
    case 1:
      order(d);
      break;
    case 2:
      trim = !trim;
      break;
    case 3:
      fade = (fade + d + 6) % 6;
      break;
    case 4:
      rg = !rg;
      break;
    case 5:
      player.eq = (player.eq + 4 + d) % 4;
      break;
    case 6:
      lrc = !lrc;
      break;
    case 7:
      resume = !resume;
      break;
    case 8:
      if (d == 1) {
        page = Now;
        blank = true;
      }
      break;
    case 9:
      if (d == 1)
        quitting = 1;
      break;
    }
    if (sel >= 2 && sel <= 4)
      play(active, pos, player.paused);
  }
  bool quickQueue = false;
  float slideAt = -1;
  int slideDir = 0;
  void key(int k, int steps = 1) {
    sync();
    if (blank) {
      blank = false;
      return;
    }
    if (k == BTN_START || k == BTN_MODE) {
      page = page == Settings ? Now : Settings;
      sel = 0;
      return;
    }
    if (k == BTN_SELECT) {
      order(1);
      return;
    }
    if (k == BTN_WEST) {
      theme = (theme + 1) % 8;
      return;
    }
    if (k == BTN_SOUTH && page == Tracks && quickQueue) {
      page = Now;
      quickQueue = false;
      return;
    }
    if (k == BTN_SOUTH) {
      if (page == Now) {
        page = Library;
        sel = 0;
      } else if (page == Tracks && !groups.empty()) {
        page = Groups;
        sel = group;
      } else if (page == Groups || page == Tracks) {
        page = Library;
        sel = cat;
      } else
        page = Now;
      return;
    }
    if (k == BTN_NORTH && !queue.empty()) {
      if (page == Tracks && !items.empty()) {
        if (cat == 7) {
          if (queue.size() > 1 && sel != active) {
            int item = queue[sel];
            queue.erase(queue.begin() + sel);
            auto it = find(base.begin(), base.end(), item);
            if (it != base.end())
              base.erase(it);
            play(active - (sel < active), pos, player.paused);
            items = queue;
            sel = min(sel, size() - 1);
          }
        } else {
          queue.push_back(items[sel]);
          base.push_back(items[sel]);
          play(active, pos, player.paused);
        }
      } else {
        auto s = tracks[id()].key();
        if (!favorites.erase(s))
          favorites.insert(s);
      }
      return;
    }
    if (k >= BTN_TL && k <= BTN_TR2 && !queue.empty()) {
      int d = (k == BTN_TL || k == BTN_TL2) ? -1 : 1, i = active,
          n = queue.size();
      if (k == BTN_TR || k == BTN_TL)
        play(i + d);
      else {
        while ((i = (i + d + n) % n) != active &&
               tracks[queue[i]].album == tracks[id()].album) {
        }
        while (i > 0 && tracks[queue[i - 1]].album == tracks[queue[i]].album)
          i--;
        play(i);
      }
      return;
    }
    if (page == Now) {
      if (queue.empty())
        return;
      if (k == BTN_EAST) {
        if (player.paused && (player.failed || player.ended ||
                              pos >= tracks[id()].length() - rate / 10))
          play(active);
        else {
          lock_guard g(player.lock);
          player.paused = !player.paused;
          player.cv.notify_all();
        }
      }
      if (k == KEY_LEFT || k == KEY_RIGHT) {
        auto z = max<int64_t>(0, pos + (k == KEY_LEFT ? -1 : 1) * 5LL * rate *
                                           steps);
        if (tracks[id()].length() && z >= tracks[id()].length())
          play(active + 1, 0, player.paused);
        else
          play(active, z, player.paused);
      }
      if (k == KEY_UP || k == KEY_DOWN) {
        openCategory(7);
        quickQueue = true;
        if (size())
          sel = (sel + size() + (k == KEY_UP ? -1 : 1)) % size();
      }
      return;
    }
    if (page == Groups && cat == 2 && size() > 1 &&
        (k == KEY_UP || k == KEY_DOWN || k == KEY_LEFT || k == KEY_RIGHT)) {
      int d = (k == KEY_DOWN || k == KEY_RIGHT) ? 1 : -1;
      int dest = clamp(sel + d, 0, size() - 1);
      if (dest != sel) {
        slideDir = d;
        slideAt = clockSec;
        sel = dest;
      }
      return;
    }
    if (k == KEY_UP || k == KEY_DOWN) {
      if (size())
        sel = (sel + size() + (k == KEY_UP ? -1 : 1)) % size();
      return;
    }
    if (k == KEY_LEFT || k == KEY_RIGHT) {
      int d = k == KEY_LEFT ? -1 : 1;
      if (page == Settings) {
        if (sel < 9)
          change(d);
      } else if (size())
        sel = clamp(sel + d * (page == Groups && cat == 2 ? 1 : 10), 0,
                    size() - 1);
      return;
    }
    if (k != BTN_EAST || !size())
      return;
    if (page == Settings)
      change(1);
    else if (page == Library)
      openCategory(sel);
    else if (page == Groups) {
      group = sel;
      items = groups[sel].second;
      page = Tracks;
      sel = 0;
    } else {
      queue = base = items;
      int i = sel;
      if (mode == 3 && cat != 7) {
        swap(queue[i], queue[0]);
        shuffle(queue.begin() + 1, queue.end(), mt19937(random_device{}()));
        i = 0;
      }
      play(i);
      page = Now;
    }
  }
  void listPage() {
    string title = page == Settings                    ? tr(9)
                   : page == Library                   ? tr(8)
                   : page == Tracks && !groups.empty() ? groups[group].first
                                                       : tr(cat);
    label(title, 14, tall ? 22 : 9, accent, tall ? 3 : 2,
          W - (tall ? 176 : 104), -1);
    label(to_string(size() ? sel + 1 : 0) + " / " + to_string(size()), W - 14,
          tall ? 28 : 15, muted, tall ? 2 : 1, tall ? 140 : 84, 1);
    rect(13, tall ? 76 : 39, W - 26, tall ? 3 : 1, muted);
    if (!size()) {
      label(tr(23), C, H / 2, fg, 2);
      return;
    }
    if (page == Groups && cat == 2) {
      float rest = clamp(1.f - (clockSec - slideAt) / .22f, 0.f, 1.f);
      float offset = slideDir * rest * rest;
      for (int layer = 0; layer < 2; layer++)
        for (int i = -2; i <= 2; i++) {
          float dx = i + offset, dist = abs(dx);
          if (sel + i < 0 || sel + i >= size() || dist > 1.8f ||
              int(dist < .5f) != layer)
            continue;
          int span =
              (tall ? 336 : 156) - 2 * int((tall ? 65 : 27) * min(1.f, dist));
          imageAt(groups[sel + i].second.front(),
                  C + lround(dx * (tall ? 257 : 132)), H / 2 - 13, span, 0,
                  false, !layer);
        }
      label(groups[sel].first, C, H / 2 + (tall ? 192 : 78), fg, tall ? 3 : 2);
      return;
    }
    int n = tall ? 9 : (H - 48) / 34,
        top = tall ? sel / n * n : clamp(sel - n / 2, 0, max(0, size() - n));
    for (int i = top; i < min(top + n, size()); i++) {
      int y = tall ? 94 + (i - top) * 78 : 46 + (i - top) * 34;
      string s, v;
      Color c = i == sel ? ink : fg;
      if (i == sel)
        rect(10, y, W - 20, tall ? 70 : 31, accent);
      if (page == Settings) {
        string keys[] = {tr(10), tr(11), tr(29), tr(12), "ReplayGain", "EQ",
                         tr(13), tr(24), tr(15), tr(16)};
        string eqs[] = {"Flat", "Bass", "Vocal", "Treble"};
        string vals[] = {themes[theme],
                         tr(17 + mode),
                         tr(21 + trim),
                         fade ? to_string(fade) + " s" : tr(21),
                         tr(21 + rg),
                         eqs[player.eq],
                         tr(21 + lrc),
                         tr(21 + resume),
                         "",
                         ""};
        s = keys[i];
        v = vals[i];
      } else if (page == Library)
        s = tr(i);
      else if (page == Groups) {
        s = groups[i].first;
        v = to_string(groups[i].second.size());
      } else {
        s = tracks[items[i]].title;
        v = items[i] == id() ? ">" : timecode(tracks[items[i]].length());
      }
      if (tall) {
        bool settings = page == Settings && !v.empty();
        int w = v.empty() || settings ? 0 : 96;
        label(s, 22, y + (settings ? 5 : 15), c, settings ? 2 : 3, W - 44 - w,
              -1);
        if (!v.empty())
          label(v, W - 22, y + (settings ? 37 : 22), i == sel ? ink : muted, 2,
                settings ? W - 44 : w, 1);
        continue;
      }
      int w = v.empty() ? 0 : page == Settings ? W * 42 / 100 : 58;
      label(s, 19, y + 3, c, 2, W - 40 - w, -1);
      if (w)
        label(v, W - 20, y + 9, i == sel ? ink : muted, 1, w, 1);
    }
  }
  void portraitNow(const Track &t, double p) {
    label(player.failed ? tr(27) : tr(player.paused ? 25 : 26), 16, 28, accent,
          2, 128, -1);
    label(themes[theme], C, 20, fg, 3, 186);
    label(to_string(active + 1) + "/" + to_string(queue.size()), W - 16, 28,
          muted, 2, 128, 1);
    rect(16, 65, W - 32, 2, ink);
    portraitArt(theme, id(), queue[(active + queue.size() - 1) % queue.size()],
                queue[(active + 1) % queue.size()], double(pos) / rate, p, bars,
                wave);
    label(t.title, C, 482, fg, 3, W - 40);
    label(t.artist == "—" ? t.file.extension().string().substr(1) : t.artist, C,
          536, accent, 2, W - 40);
    auto it = lines.upper_bound(pos);
    label(lrc && it != lines.begin() ? prev(it)->second : t.album, C, 575,
          muted, 2, W - 40);
    int played = int((W - 56) * p);
    rect(28, 637, W - 56, 6, muted);
    rect(28, 637, played, 6, accent);
    circle(28 + played, 640, 9, accent);
    label(timecode(pos), 20, 658, fg, 2, 130, -1);
    label(timecode(t.length()), W - 20, 658, fg, 2, 130, 1);
    label(tr(17 + mode), C, 658, accent, 2, 190);
    constexpr int y = 741;
    circle(C, y, 41, accent);
    for (int d : {-1, 1}) {
      for (int i = 0; i < 20; ++i)
        rect(C + d * (94 + i), y - 19 + i, 3, 39 - 2 * i, fg);
      rect(C + d * 122, y - 19, 5, 39, fg);
    }
    if (player.paused) {
      for (int i = 0; i < 27; ++i)
        rect(C - 9 + i, y - 18 + i * 2 / 3, 1, 37 - i * 4 / 3, ink);
    } else {
      rect(C - 14, y - 16, 9, 33, ink);
      rect(C + 5, y - 16, 9, 33, ink);
    }
    if (favorites.count(t.key())) {
      for (int i = 0; i < 16; ++i)
        rect(W - 60 + i, y + i, 32 - 2 * i, 1, orange);
      circle(W - 52, y, 8, orange);
      circle(W - 36, y, 8, orange);
    }
  }
  void draw() {
    sync();
    rect(0, 0, W, H, bg);
    if (blank)
      return;
    if (page != Now) {
      listPage();
      return;
    }
    if (queue.empty()) {
      label(tr(23), C, H / 2 - 30, fg, 2);
      label("SD1 / SD2: Music/", C, H / 2 + 9, accent);
      return;
    }
    auto &t = tracks[id()];
    if (last != id()) {
      last = id();
      lines = lyrics(t);
    }
    double p = clamp(double(pos) / max<int64_t>(1, t.length()), 0., 1.);
    if (tall)
      return portraitNow(t, p);
    label(player.failed ? tr(27) : tr(player.paused ? 25 : 26), 14, 7, accent,
          1, W / 3, -1);
    label(themes[theme], C, 7, fg);
    label(to_string(active + 1) + " / " + to_string(queue.size()), W - 14, 7,
          muted, 1, W / 3, 1);
    int y = 100 + (H - 288) / 2;
    art(theme, y, double(pos) / rate, p, id(),
        queue[(active + queue.size() - 1) % queue.size()],
        queue[(active + 1) % queue.size()], bars, wave);
    if (W > 335 && theme != 5)
      for (int i = 0; i < 18; i++)
        for (int j = 0; j < 2; j++)
          rect(j ? W - 32 : 21, y + 51 - i * 6, 11, 4,
               *max_element(bars.begin() + j * 8, bars.end()) > i / 19.
                   ? i > 14 ? orange : accent
                   : 0x363b49);
    label(t.title, C, H - 110, fg, 2, W - 40);
    string sub = t.artist + "  /  " + t.album;
    if (lrc && !lines.empty()) {
      auto it = lines.upper_bound(pos);
      if (it != lines.begin())
        sub = prev(it)->second;
    }
    label(sub, C, H - 81, muted);
    rect(38, H - 59, W - 76, 3, muted);
    rect(38, H - 59, (W - 76) * p, 3, accent);
    circle(38 + (W - 76) * p, H - 58, 4, accent);
    label(timecode(pos), 19, H - 50, fg, 1, 70, -1);
    label(timecode(t.length()), W - 19, H - 50, fg, 1, 70, 1);
    y = H - 27;
    circle(C, y, 18, accent);
    for (int d : {-1, 1}) {
      for (int i = 0; i < 9; i++)
        rect(C + d * (45 + i), y - 8 + i, 2, 17 - 2 * i, fg);
      rect(C + d * 56, y - 8, 2, 17, fg);
    }
    if (player.paused) {
      for (int i = 0; i < 12; i++)
        rect(C - 4 + i, y - 8 + i * 2 / 3, 1, 17 - i * 4 / 3, ink);
    } else {
      rect(C - 6, y - 7, 4, 15, ink);
      rect(C + 2, y - 7, 4, 15, ink);
    }
    label(tr(17 + mode), 19, H - 24, accent, 1, C - 82, -1);
    if (favorites.count(t.key())) {
      for (int i = 0; i < 8; i++)
        rect(W - 40 + i, y + i, 16 - 2 * i, 1, orange);
      circle(W - 36, y, 4, orange);
      circle(W - 28, y, 4, orange);
    }
  }
};
