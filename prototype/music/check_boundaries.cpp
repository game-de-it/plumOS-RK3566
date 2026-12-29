// Run on the handheld against local files in play order. No PCM leaves memory.
// Compare the queued output with the same tracks decoded independently.
#include "audio.h"

static Samples section(const Track &t, int64_t from, int cap) {
  Samples s;
  bool ok = Decoder().play(t, from, [&](Stereo *p, int n) {
    int take = min(cap - int(s.size()), n);
    s.insert(s.end(), p, p + take);
    return (int)s.size() < cap;
  });
  if (!ok || s.empty())
    throw runtime_error("empty section");
  return s;
}

static int quiet(const Samples &s, bool back, float threshold) {
  int n = 0;
  while (n < (int)s.size()) {
    auto v = s[back ? s.size() - 1 - n : n];
    if (max(abs(v.l), abs(v.r)) > threshold)
      break;
    ++n;
  }
  return n;
}

static void check(int i, bool trim) {
  constexpr int window = 10 * rate;
  // Limit each probe to its half of a short track: the opposite
  // edge may also be trimmed, even when the track exceeds 10 seconds.
  int64_t start =
      max<int64_t>(tracks[i].length() / 2, tracks[i].length() - window);
  auto tail = section(tracks[i], start, window * 2);
  if (tail.size() == window * 2)
    throw runtime_error("seek failed");
  auto head = section(tracks[i + 1], 0,
                      min<int64_t>(window, tracks[i + 1].length() / 2));
  auto cut = [&](const Samples &samples, bool back) {
    if (!trim)
      return 0;
    int count = 0;
    for (size_t k = 0; k < samples.size(); k += 480) {
      size_t n = min<size_t>(480, samples.size() - k);
      double left = 0, right = 0, peak = 0;
      for (size_t j = k; j < k + n; j++) {
        double l = samples[j].l, r = samples[j].r;
        left += l * l;
        right += r * r;
        peak = max({peak, abs(l), abs(r)});
      }
      if (peak >= .025f || max(left, right) > n * 1e-5) {
        if (!back)
          break;
        count = 0;
      } else
        count += n;
    }
    return count >= 4800 ? count - 960 : 0;
  };
  int left = cut(tail, true), right = cut(head, false);
  tail.resize(tail.size() - left);
  head.erase(head.begin(), head.begin() + right);
  Playback player;
  player.request({i, i + 1}, 0, start, 0, 0, false, false, trim);
  player.producer = thread([&] { player.produce(); });
  size_t cursor[2] = {};
  bool ok = true;
  while (cursor[1] < head.size()) {
    unique_lock g(player.lock);
    if (!player.cv.wait_for(g, chrono::seconds(10),
                            [&] { return !player.ready.empty(); })) {
      ok = false;
      break;
    }
    auto b = move(player.ready.front());
    player.ready.pop_front();
    g.unlock();
    player.cv.notify_all();
    if (b.index < 0 || b.index > 1 ||
        (b.index == 1 && cursor[0] != tail.size())) {
      ok = false;
      break;
    }
    auto &ref = b.index ? head : tail;
    auto &pos = cursor[b.index];
    size_t n = min(ref.size() - pos, b.audio.size());
    if ((!b.index && n != b.audio.size()) ||
        b.start != int64_t(pos) + (b.index ? right : start) ||
        memcmp(ref.data() + pos, b.audio.data(), n * sizeof(Stereo))) {
      ok = false;
      break;
    }
    pos += n;
  }
  {
    lock_guard g(player.lock);
    player.done = true;
  }
  player.cv.notify_all();
  player.producer.join();
  if (!ok)
    throw runtime_error("queued transition differs");
  printf("trim=%d cut=%d+%d ", int(trim), left, right);
  printf("%d->%d match %zu+%zu zero=%d+%d quiet42=%d+%d\n", i + 1, i + 2,
         cursor[0], cursor[1], quiet(tail, true, 0), quiet(head, false, 0),
         quiet(tail, true, .007943f), quiet(head, false, .007943f));
  fflush(stdout);
}
int main(int argc, char **argv) {
  if (argc < 3)
    return 2;
  av_log_set_level(AV_LOG_ERROR);
  for (int i = 1; i < argc; i++) {
    Track t;
    if (!inspect(argv[i], t) || !t.length())
      return 3;
    if (i <= 3) {
      Media m(t.file);
      auto a = m.f->streams[m.stream]->codecpar;
      printf("%d %s %d Hz\n", i, avcodec_get_name(a->codec_id), a->sample_rate);
    }
    tracks.push_back(t);
    if (i >= 2) {
      check(i - 2, false);
      check(i - 2, true);
    }
  }
}
