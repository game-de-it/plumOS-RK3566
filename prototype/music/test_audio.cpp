// Pass a private directory with six copies of the same six-second, 48 kHz
// signal (flac.flac, m4a.m4a, mp3.mp3, ogg.ogg, opus.opus, wav.wav).
#include "audio.h"
Samples render(Ids order, int fade, bool rg = false, bool trim = false) {
  Playback p;
  p.request(order, 0, 0, 0, fade, rg, false, trim);
  p.producer = thread([&] { p.produce(); });
  Samples result;
  while (true) {
    unique_lock g(p.lock);
    if (!p.cv.wait_for(g, chrono::seconds(5), [&] { return !p.ready.empty(); }))
      abort();
    Block b = move(p.ready.front());
    p.ready.pop_front();
    g.unlock();
    p.cv.notify_all();
    if (b.index < 0)
      break;
    result.insert(result.end(), b.audio.begin(), b.audio.end());
  }
  {
    lock_guard g(p.lock);
    p.done = true;
  }
  p.cv.notify_all();
  p.producer.join();
  return result;
}
static void testEdges() {
  // Uneven chunks, single-channel transients, quiet middle and a short tail.
  Samples source(3 * rate);
  for (size_t i = 40; i < source.size(); i += 149)
    source[i].r = .004f;
  source[rate].r = .04f;
  source[2 * rate].l = -.04f;
  auto verify = [&](int64_t offset, int len, int skip, int cut) {
    Samples result;
    int64_t cursor = offset;
    EdgeSilence edge(cursor);
    auto collect = [&](Stereo *p, int n) {
      result.insert(result.end(), p, p + n);
      return true;
    };
    for (int i = 0; i < len; i += 713)
      assert(edge.push(source.data() + i, min(713, len - i), collect));
    assert(edge.finish(collect));
    assert(cursor == offset + skip);
    assert(result.size() == size_t(len - skip - cut));
    assert(!memcmp(result.data(), source.data() + skip,
                   result.size() * sizeof(Stereo)));
  };
  verify(0, 3 * rate, rate - 960, rate - 480 - 960);
  verify(rate, 3 * rate, 0, rate - 480 - 960);
  verify(0, 2 * rate + 100, rate - 960, 0);
  verify(0, rate, rate - 960, 0);
  verify(0, 4799, 0, 0);
}
int main(int argc, char **argv) {
  testEdges();
  assert(argc == 2);
  av_log_set_level(AV_LOG_ERROR);
  for (string ext : {"flac", "m4a", "mp3", "ogg", "opus", "wav"}) {
    Track t;
    assert(inspect(fs::path(argv[1]) / (ext + "." + ext), t));
    tracks.push_back(t);
  }
  const int length = 6 * rate;
  Playback paused;
  paused.request({5}, 0, length, 0, 2, false, true);
  assert(paused.paused && paused.pos == 0);
  paused.request({5}, 0, length - 1, 0, 2, false, true);
  assert(paused.paused && paused.pos == length - 1);
  auto pcm = render({0, 1, 2, 3, 4, 5}, 0);
  printf("six formats %zu\n", pcm.size());
  assert(pcm.size() == 6 * length);
  assert(!memcmp(pcm.data(), pcm.data() + 5 * length, length * sizeof(Stereo)));
  auto lossless = render({5, 0}, 0);
  assert(lossless.size() == 2 * length);
  for (int i = 0; i < 2; i++)
    assert(!memcmp(lossless.data() + i * length, pcm.data(),
                   length * sizeof(Stereo)));
  auto mixed = render({0, 5}, 2);
  printf("2s overlap %zu\n", mixed.size());
  assert(mixed.size() == 10 * rate);
  // Sources with signal at both edges must not lose frames when the
  // detector is enabled, including while a crossfade is in progress.
  auto unchanged = render({0, 5}, 2, false, true);
  assert(unchanged.size() == mixed.size());
  assert(
      !memcmp(unchanged.data(), mixed.data(), mixed.size() * sizeof(Stereo)));
  auto adjusted = render({0}, 0, true);
  assert(adjusted.size() == length);
  assert(abs(adjusted[100].l / pcm[100].l - .707946) < .001);
  Track a = tracks[0], b = a;
  a.cue = b.cue = true;
  a.end = b.start = rate * 3 + 640;
  tracks.push_back(a);
  tracks.push_back(b);
  auto cue = render({6, 7}, 0);
  assert(cue.size() == length &&
         !memcmp(cue.data(), pcm.data(), length * sizeof(Stereo)));
  puts("lossless boundaries, ReplayGain, CUE OK");
}
