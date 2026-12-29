#pragma once
#include <bits/stdc++.h>
#include <sys/stat.h>
#include <unistd.h>
extern "C" {
#include <libavcodec/avcodec.h>
#include <libavformat/avformat.h>
#include <libavutil/avstring.h>
#include <libavutil/replaygain.h>
#include <libswresample/swresample.h>
}
using namespace std;
namespace fs = std::filesystem;
using Ids = vector<int>;
constexpr int rate = 48000;
static volatile sig_atomic_t quitting;
string env(const char *k, string fallback = "") {
  auto v = getenv(k);
  return v && *v ? v : fallback;
}
string root = env("PLUMOS_ROOT", "/storage/plumos-rk3566/frontend"),
       home = env("PLUMOS_MUSIC_PLAYER_STATE", env("HOME", "/tmp"));
string lower(string s) {
  for (char &c : s)
    c = tolower((unsigned char)c);
  return s;
}
string readfile(fs::path p) {
  ifstream f(p);
  return string(istreambuf_iterator<char>(f), {});
}
string field(string s, string key) {
  auto i = s.find("\"" + key + "\"");
  if (i == s.npos)
    return "";
  i = s.find(':', i);
  if (i == s.npos)
    return "";
  i = s.find_first_not_of(" \t\n\"", i + 1);
  return i == s.npos ? "" : s.substr(i, s.find_first_of("\" ,\n}", i) - i);
}
struct Track {
  fs::path file;
  string title, album, artist, genre;
  bool cue = false;
  int number = 0;
  int64_t start = 0, end = 0;
  float gain = 1;
  string key() const { return file.string() + "#" + to_string(start); }
  int64_t length() const { return max<int64_t>(0, end - start); }
};
vector<Track> tracks;
struct Media {
  AVFormatContext *f = nullptr;
  int stream = -1;
  Media(fs::path p) {
    AVDictionary *opts = nullptr;
    av_dict_set(&opts, "protocol_whitelist", "file", 0);
    int status = avformat_open_input(&f, p.c_str(), nullptr, &opts);
    av_dict_free(&opts);
    if (status >= 0 && avformat_find_stream_info(f, nullptr) >= 0)
      stream = av_find_best_stream(f, AVMEDIA_TYPE_AUDIO, -1, -1, nullptr, 0);
  }
  ~Media() { avformat_close_input(&f); }
  string tag(const char *k, string fallback = "") {
    for (auto d : {f->metadata, f->streams[stream]->metadata})
      if (auto e = av_dict_get(d, k, nullptr, 0)) {
        // Legacy ID3v1 bytes decoded as Latin-1 can contain C1 controls.
        // Prefer the filename/folder to displaying a corrupted string.
        string value = e->value;
        auto ptr = reinterpret_cast<const uint8_t *>(value.data());
        const auto end = ptr + value.size();
        int32_t cp;
        bool usable = ptr != end;
        while (usable && ptr < end)
          usable = av_utf8_decode(&cp, &ptr, end, 0) >= 0 &&
                   cp != 0xfffd && (cp < 0x80 || cp >= 0xa0);
        if (usable)
          return value;
      }
    return fallback;
  }
};
bool inspect(fs::path p, Track &t) {
  Media m(p);
  if (m.stream < 0)
    return false;
  auto st = m.f->streams[m.stream];
  t.file = p;
  t.title = m.tag("title", p.stem());
  t.album = m.tag("album", p.parent_path().filename());
  t.artist = m.tag("artist", "—");
  t.genre = m.tag("genre", "—");
  t.number = atoi(m.tag("track").c_str());
  if (st->duration > 0)
    t.end = av_rescale_q(st->duration, st->time_base, {1, rate});
  else if (m.f->duration > 0)
    t.end = av_rescale(m.f->duration, rate, AV_TIME_BASE);
  float db = atof(m.tag("replaygain_track_gain").c_str());
  auto rg = (AVReplayGain *)av_stream_get_side_data(st, AV_PKT_DATA_REPLAYGAIN,
                                                    nullptr);
  if (rg && rg->track_gain != INT32_MIN)
    db = rg->track_gain / 100000.f;
  if (isfinite(db))
    t.gain = pow(10, clamp(db, -30.f, 20.f) / 20);
  return true;
}
vector<pair<string, Ids>> lists;
void scan() {
  set<pair<dev_t, ino_t>> seen;
  set<fs::path> music, cues, playlists;
  const string extensions =
      " mp3 flac wav m4a m4b mp4 aac ogg oga opus wma aiff aif aifc au snd caf "
      "ac3 wv ape mpc tta mka webm 3gp 3g2 amr ra rm dts oma adx dsf dff mod "
      "xm s3m it mptm 669 amf ams dbm dmf dsm far mdl med mtm okt ptm stm ult "
      "umx wow vgm vgz spc nsf gbs gym hes sap ay kss nsfe ";
  auto add = [&](fs::path base) {
    struct stat st;
    if (stat(base.c_str(), &st) || !seen.emplace(st.st_dev, st.st_ino).second)
      return;
    error_code ec;
    for (fs::recursive_directory_iterator
             it(base, fs::directory_options::skip_permission_denied, ec),
         end;
         it != end && !ec && !quitting; it.increment(ec)) {
      auto p = it->path();
      if (p.filename().string()[0] == '.' || it.depth() > 12) {
        it.disable_recursion_pending();
        continue;
      }
      if (!it->is_regular_file(ec) || it->is_symlink(ec))
        continue;
      string ext = lower(p.extension());
      if (ext.empty())
        continue;
      if (ext == ".cue")
        cues.insert(p);
      else if (ext == ".m3u" || ext == ".m3u8")
        playlists.insert(p);
      else if (extensions.find(" " + ext.substr(1) + " ") != string::npos)
        music.insert(p);
    }
  };
  if (getenv("PLUMOS_MUSIC_LIBRARY"))
    add(getenv("PLUMOS_MUSIC_LIBRARY"));
  else {
    string sd1 = env("PLUMOS_SDCARD_ROOT", "/storage/user");
    for (string dir : {sd1, string("/run/media/sd2")}) {
      for (string name : {"Music", "MUSIC", "music"})
        add(dir + "/" + name);
      for (string folder : {"Roms", "roms", "ROMS"})
        for (string name : {"music", "Music", "MUSIC", "_etc/music"})
          add(dir + "/" + folder + "/" + name);
    }
    if (getenv("PLUMOS_ROM_ROOT"))
      for (string name : {"music", "Music", "MUSIC", "_etc/music"})
        add(env("PLUMOS_ROM_ROOT") + "/" + name);
  }
  map<fs::path, vector<Track>> splits;
  for (auto p : cues) {
    ifstream f(p);
    string line, file, title, artist, album, band;
    int number = 0;
    while (getline(f, line)) {
      istringstream in(line);
      string key;
      in >> key;
      key = lower(key);
      if (key == "file") {
        in >> quoted(file);
        number = 0;
      }
      if (key == "track") {
        in >> number;
        title.clear();
        artist.clear();
      }
      if (key == "title")
        in >> quoted(number ? title : album);
      if (key == "performer")
        in >> quoted(number ? artist : band);
      if (key == "index") {
        int id, m, s, b;
        char c;
        if (in >> id >> m >> c >> s >> c >> b && id == 1 && number > 0 &&
            m >= 0 && s >= 0 && s < 60 && b >= 0 && b < 75) {
          Track t;
          t.start = ((int64_t(m) * 60 + s) * 75 + b) * 640;
          t.title = title;
          t.artist = artist.empty() ? band : artist;
          t.album = album;
          t.number = number;
          auto &a = splits[(p.parent_path() / file).lexically_normal()];
          if (a.empty() || a.back().start < t.start)
            a.push_back(t);
        }
      }
    }
  }
  map<fs::path, Ids> byPath;
  for (auto p : music) {
    if (quitting)
      return;
    Track t;
    if (!inspect(p, t))
      continue;
    auto &a = splits[p];
    if (a.empty())
      tracks.push_back(t);
    else
      for (size_t i = 0; i < a.size(); i++) {
        auto v = a[i];
        v.file = p;
        v.cue = true;
        v.genre = t.genre;
        v.gain = t.gain;
        v.end = i + 1 < a.size() ? a[i + 1].start : t.end;
        if (v.album.empty())
          v.album = t.album;
        if (v.artist.empty())
          v.artist = t.artist;
        if (v.title.empty())
          v.title = t.title + " " + to_string(v.number);
        tracks.push_back(v);
      }
  }
  stable_sort(tracks.begin(), tracks.end(), [](auto &a, auto &b) {
    return tie(a.album, a.number, a.file, a.start) <
           tie(b.album, b.number, b.file, b.start);
  });
  for (int i = 0; i < (int)tracks.size(); i++)
    byPath[tracks[i].file].push_back(i);
  for (auto p : playlists) {
    ifstream f(p);
    string line;
    Ids a;
    while (getline(f, line)) {
      if (!line.empty() && line.back() == '\r')
        line.pop_back();
      if (line.empty() || line[0] == '#')
        continue;
      auto q = byPath.find((p.parent_path() / line).lexically_normal());
      if (q != byPath.end())
        a.insert(a.end(), q->second.begin(), q->second.end());
    }
    if (!a.empty())
      lists.emplace_back(p.stem(), move(a));
  }
}
map<int64_t, string> lyrics(const Track &t) {
  auto p = t.file;
  p.replace_extension(".lrc");
  ifstream f(p);
  map<int64_t, string> result;
  string s;
  int offset = 0;
  while (getline(f, s)) {
    if (sscanf(s.c_str(), "[offset:%d]", &offset))
      continue;
    size_t i = 0;
    vector<int64_t> marks;
    int m, n;
    double sec;
    while ((n = 0, sscanf(s.c_str() + i, "[%d:%lf]%n", &m, &sec, &n)) == 2 &&
           n > 0 && isfinite(sec) && sec >= 0 && sec < 60 && m >= 0 &&
           m < 10000 && s.find(']', i) != s.npos) {
      marks.push_back((60. * m + sec) * rate);
      i += n;
    }
    for (auto z : marks)
      result[z - int64_t(offset) * 48 - t.start] = s.substr(i);
  }
  return result;
}
