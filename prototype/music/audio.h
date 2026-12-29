#pragma once
#include "library.h"
#include <alsa/asoundlib.h>
struct Stereo {
  float l, r;
};
using Samples = vector<Stereo>;
// libavcodec handles stream priming and packet skip/discard side data.
// Keep time in output frames, never align a song to an ALSA period.
struct Decoder {
  AVCodecContext *c = nullptr;
  SwrContext *sw = nullptr;
  AVPacket *pkt = av_packet_alloc();
  AVFrame *frame = av_frame_alloc();
  ~Decoder() {
    avcodec_free_context(&c);
    swr_free(&sw);
    av_packet_free(&pkt);
    av_frame_free(&frame);
  }
  template <class F> bool play(const Track &t, int64_t offset, F emit) {
    Media m(t.file);
    if (m.stream < 0)
      return false;
    auto st = m.f->streams[m.stream];
    auto par = st->codecpar;
    auto codec = avcodec_find_decoder(par->codec_id);
    if (!codec || !(c = avcodec_alloc_context3(codec)) ||
        avcodec_parameters_to_context(c, par) < 0)
      return false;
    c->pkt_timebase = st->time_base;
    if (avcodec_open2(c, codec, nullptr) < 0 || c->sample_rate <= 0)
      return false;
    AVChannelLayout stereo = AV_CHANNEL_LAYOUT_STEREO;
    if (swr_alloc_set_opts2(&sw, &stereo, AV_SAMPLE_FMT_FLT, rate,
                            &c->ch_layout, c->sample_fmt, c->sample_rate, 0,
                            nullptr) < 0 ||
        swr_init(sw) < 0)
      return false;
    int64_t pos = 0, from = t.start + offset;
    // AAC in MP4 often pads the final access unit. Raw ADTS has no edit list.
    bool limit = t.cue || (par->codec_id == AV_CODEC_ID_AAC &&
                           strstr(m.f->iformat->name, "mov"));
    if (t.end && st->duration > 0 &&
        t.end < av_rescale_q(st->duration, st->time_base, {1, rate}) - 1)
      limit = true;
    bool seek = false;
    if (from > rate * 8 && st->start_time != AV_NOPTS_VALUE) {
      auto ts = av_rescale_q(from - rate * 2, {1, rate}, st->time_base) +
                st->start_time;
      seek = av_seek_frame(m.f, m.stream, ts, AVSEEK_FLAG_BACKWARD) >= 0;
    }
    bool sent = false;
    Samples out;
    auto convert = [&](const uint8_t **data, int count) {
      int cap = swr_get_out_samples(sw, count);
      if (cap <= 0)
        return false;
      out.resize(cap);
      auto dst = (uint8_t *)out.data();
      int got = swr_convert(sw, &dst, cap, data, count);
      if (got <= 0)
        return count != 0 && got == 0;
      int begin = clamp<int64_t>(from - pos, 0, got),
          end = limit && t.end ? clamp<int64_t>(t.end - pos, 0, got) : got;
      pos += got;
      if (end > begin) {
        sent = true;
        if (!emit(out.data() + begin, end - begin))
          return false;
      }
      return !(limit && t.end && pos >= t.end);
    };
    while (!quitting) {
      int r = av_read_frame(m.f, pkt);
      if (r >= 0 && pkt->stream_index != m.stream) {
        av_packet_unref(pkt);
        continue;
      }
      int ret = avcodec_send_packet(c, r < 0 ? nullptr : pkt);
      av_packet_unref(pkt);
      if (ret >= 0)
        while (avcodec_receive_frame(c, frame) >= 0) {
          if (seek) {
            seek = false;
            if (frame->best_effort_timestamp != AV_NOPTS_VALUE)
              pos = av_rescale_q(frame->best_effort_timestamp - st->start_time,
                                 st->time_base, {1, rate});
          }
          if (!convert((const uint8_t **)frame->extended_data,
                       frame->nb_samples))
            return sent;
        }
      if (r < 0)
        break;
    }
    while (!quitting && convert(nullptr, 0)) {
    }
    return sent;
  }
};
struct Block {
  int index;
  int64_t start;
  Samples audio;
};
// Delay only a quiet suffix. A later non-quiet sample makes it an interior
// pause, which must be emitted unchanged. Detect before ReplayGain and EQ.
struct EdgeSilence {
  static constexpr int window = rate / 100, minimum = rate / 10,
                       guard = rate / 50;
  // Use the louder channel's energy over 10ms, independent of decoder packets.
  // Keep short attacks, but don't let MP3 noise reset a multi-second tail.
  static bool quiet(const Stereo *data, int n) {
    double l = 0, r = 0;
    for (int i = 0; i < n; i++) {
      auto s = data[i];
      if (max(abs(s.l), abs(s.r)) >= .025f)
        return false;
      l += double(s.l) * s.l;
      r += double(s.r) * s.r;
    }
    return max(l, r) <= n * 1e-5; // -50 dBFS RMS
  }
  array<Stereo, window> block;
  int used = 0;
  Samples pending;
  bool leading;
  int64_t &cursor;
  explicit EdgeSilence(int64_t &from) : leading(from == 0), cursor(from) {}
  template <class Emit> bool consume(Emit &emit) {
    int n = exchange(used, 0);
    if (!quiet(block.data(), n)) {
      leading = false;
      if (!pending.empty() && !emit(pending.data(), pending.size()))
        return false;
      pending.clear();
      return emit(block.data(), n);
    }
    pending.insert(pending.end(), block.begin(), block.begin() + n);
    if (leading && (cursor > 0 || pending.size() >= minimum)) {
      cursor += pending.size() - guard;
      pending.erase(pending.begin(), pending.end() - guard);
    } else if (pending.size() > 12 * rate) {
      if (!emit(pending.data(), rate))
        return false;
      pending.erase(pending.begin(), pending.begin() + rate);
    }
    return true;
  }
  template <class Emit> bool push(const Stereo *d, int n, Emit &emit) {
    while (n) {
      int take = min(n, window - used);
      copy_n(d, take, block.data() + used);
      used += take;
      d += take;
      n -= take;
      if (used == window && !consume(emit))
        return false;
    }
    return true;
  }
  template <class Emit> bool finish(Emit &emit) {
    if (used && !consume(emit))
      return false;
    if (pending.size() >= minimum)
      pending.resize(guard);
    return pending.empty() || emit(pending.data(), pending.size());
  }
};
struct Playback {
  mutex lock;
  condition_variable cv;
  deque<Block> ready;
  atomic<int> generation{0}, eq{0};
  atomic<bool> ended{false}, paused{true}, done{false}, failed{false};
  int current = 0, mode = 0, fade = 0;
  bool gain = false, trim = false;
  int64_t pos = 0;
  Ids queue;
  array<float, 32> bins{};
  array<float, 512> wave{};
  thread producer, consumer;
  void start() {
    producer = thread([this] { produce(); });
    consumer = thread([this] { output(); });
  }
  void stop() {
    {
      lock_guard g(lock);
      done = true;
    }
    cv.notify_all();
    producer.join();
    consumer.join();
  }
  void request(Ids q, int index, int64_t offset, int order, int seconds,
               bool rg, bool pause = false, bool skipSilence = false) {
    lock_guard g(lock);
    queue = move(q);
    current = index;
    // Changing playback settings at EOF requeues the paused track.
    // At the exact end there is no sample left for the decoder to emit.
    auto length = tracks[queue[index]].length();
    pos = length && offset >= length ? 0 : offset;
    mode = order;
    fade = seconds;
    gain = rg;
    trim = skipSilence;
    paused = pause;
    failed = false;
    ended = false;
    ready.clear();
    generation++;
    cv.notify_all();
  }
  void produce() {
    int gen = 0;
    while (true) {
      unique_lock g(lock);
      cv.wait(g, [&] { return done || gen != generation; });
      if (done)
        return;
      gen = generation;
      auto q = queue;
      int index = current, order = mode, hold = fade * rate;
      bool rg = gain, skipSilence = trim;
      int64_t offset = pos;
      g.unlock();
      Samples tail;
      int last = index, bad = 0;
      int64_t tailpos = 0;
      auto alive = [&] { return !done && gen == generation; };
      auto send = [&](int i, int64_t start, const Stereo *d, int n) {
        while (n > 0) {
          int size = min(n, 1024);
          unique_lock l(lock);
          cv.wait(l, [&] {
            return !alive() || ready.size() < (skipSilence ? 256u : 128u);
          });
          if (!alive())
            return false;
          ready.push_back({i, start, Samples(d, d + size)});
          l.unlock();
          cv.notify_all();
          n -= size;
          start += size;
          d += size;
        }
        return alive();
      };
      while (alive()) {
        bool end = index >= (int)q.size() || bad >= (int)q.size();
        if (end) {
          if (send(last, tailpos, tail.data(), tail.size())) {
            lock_guard l(lock);
            if (alive()) {
              ready.push_back({-1, 0, {}});
              cv.notify_all();
            }
          }
          break;
        }
        auto &t = tracks[q[index]];
        int64_t cursor = offset;
        Samples next;
        // For short incoming tracks only overlap the first half. Keep the
        // rest of the previous track in the output, even across short cues.
        if (t.length() > offset &&
            tail.size() > size_t((t.length() - offset) / 2)) {
          size_t prefix = tail.size() - (t.length() - offset) / 2;
          if (!send(last, tailpos, tail.data(), prefix))
            break;
          tail.erase(tail.begin(), tail.begin() + prefix);
          tailpos += prefix;
        }
        size_t head = 0;
        size_t mixed = 0;
        int reserve =
            min<int64_t>(hold, max<int64_t>(0, (t.length() - offset) / 2));
        EdgeSilence edges(cursor);
        auto emit = [&](Stereo *d, int n) {
          if (!alive())
            return false;
          if (rg)
            for (int j = 0; j < n; j++) {
              d[j].l *= t.gain;
              d[j].r *= t.gain;
            }
          // Keep the old tail until the new head is available. Only overlap on
          // opt-in.
          if (mixed < tail.size()) {
            int count = min<int>(n, tail.size() - mixed);
            for (int j = 0; j < count; j++) {
              float a = float(mixed) / tail.size();
              auto b = tail[mixed++];
              d[j] = {a * d[j].l + (1 - a) * b.l, a * d[j].r + (1 - a) * b.r};
            }
          }
          if (!reserve) {
            bool ok = send(index, cursor, d, n);
            cursor += n;
            return ok;
          }
          next.insert(next.end(), d, d + n);
          int count = int(next.size() - head) - reserve;
          if (count > 0) {
            if (!send(index, cursor, next.data() + head, count))
              return false;
            head += count;
            if (head >= size_t(reserve)) {
              next.erase(next.begin(), next.begin() + head);
              head = 0;
            }
            cursor += count;
          }
          return true;
        };
        bool ok = Decoder().play(t, offset, [&](Stereo *d, int n) {
          if (!alive())
            return false;
          return skipSilence ? edges.push(d, n, emit) : emit(d, n);
        });
        if (ok && skipSilence && alive())
          ok = edges.finish(emit);
        if (!alive())
          break;
        if (ok) {
          next.erase(next.begin(), next.begin() + head);
          tail = move(next);
          tailpos = cursor;
          last = index;
          bad = 0;
        } else {
          fprintf(stderr, "decode failed: %s\n", t.file.c_str());
          bad++;
        }
        offset = 0;
        if (order != 2 || !ok)
          index++;
        if (index == (int)q.size() && order)
          index = 0;
      }
    }
  }
  void analyze(const array<float, 512> &data) {
    complex<float> a[512];
    for (int i = 0, j = 0; i < 512; i++) {
      a[j] = data[i] * float(.5 - .5 * cos(2 * M_PI * i / 512));
      int k = 256;
      while (k && (j & k)) {
        j ^= k;
        k >>= 1;
      }
      j |= k;
    }
    for (int n = 2; n <= 512; n *= 2) {
      auto w = polar(1.f, float(-2 * M_PI / n));
      for (int i = 0; i < 512; i += n) {
        complex<float> z = 1;
        for (int j = i; j < i + n / 2; j++, z *= w) {
          auto v = z * a[j + n / 2];
          a[j + n / 2] = a[j] - v;
          a[j] += v;
        }
      }
    }
    lock_guard g(lock);
    wave = data;
    for (int i = 0; i < 32; i++) {
      float peak = 0;
      for (int j = 1 + i * i / 4; j <= min(255, 1 + (i + 1) * (i + 1) / 4); j++)
        peak = max(peak, abs(a[j]));
      bins[i] =
          max(.84f * bins[i],
              clamp((20 * log10f(peak / 128 + 1e-6f) + 90) / 90, 0.f, 1.f));
    }
  }
  void output() {
    snd_pcm_t *pcm = nullptr;
    int gen = -1;
    array<float, 512> data{};
    int fill = 0;
    float low[2]{}, mid[2]{};
    while (!done) {
      unique_lock g(lock);
      cv.wait_for(g, chrono::milliseconds(25), [&] {
        return done || generation != gen || (!paused && !ready.empty());
      });
      if (done)
        break;
      if (gen != generation) {
        gen = generation;
        if (pcm) {
          snd_pcm_drop(pcm);
          snd_pcm_prepare(pcm);
        }
        fill = 0;
        memset(low, 0, sizeof low);
        memset(mid, 0, sizeof mid);
      }
      // With no writer, the hotplug plugin otherwise leaves the physical
      // stream running until it underruns. Drain only at explicit pauses.
      if (paused && pcm) {
        g.unlock();
        snd_pcm_drain(pcm);
        snd_pcm_close(pcm);
        pcm = nullptr;
        continue;
      }
      if (paused || ready.empty())
        continue;
      auto b = move(ready.front());
      ready.pop_front();
      cv.notify_all();
      if (b.index < 0) {
        ended = true;
        paused = true;
        g.unlock();
        if (pcm) {
          snd_pcm_drain(pcm);
          snd_pcm_close(pcm);
          pcm = nullptr;
        }
        continue;
      }
      g.unlock();
      if (!pcm) {
        int err = snd_pcm_open(
            &pcm, env("PLUMOS_MUSIC_ALSA_DEVICE", "plumos_output").c_str(),
            SND_PCM_STREAM_PLAYBACK, 0);
        if (err >= 0)
          err = snd_pcm_set_params(pcm, SND_PCM_FORMAT_S16_LE,
                                   SND_PCM_ACCESS_RW_INTERLEAVED, 2, rate, 1,
                                   100000);
        if (err < 0) {
          fprintf(stderr, "alsa: %s\n", snd_strerror(err));
          if (pcm)
            snd_pcm_close(pcm);
          pcm = nullptr;
          paused = true;
          failed = true;
          continue;
        }
        if (getenv("PLUMOS_MUSIC_TRACE"))
          fprintf(stderr, "PCM open 48000 stereo\n");
      }
      int16_t output[2048];
      int n = b.audio.size();
      int preset = eq;
      for (int i = 0; i < n; i++) {
        for (int k = 0; k < 2; k++) {
          float x = k ? b.audio[i].r : b.audio[i].l;
          low[k] += .022f * (x - low[k]);
          mid[k] += .35f * (x - mid[k]);
          if (preset == 1)
            x = .78f * x + .68f * low[k];
          if (preset == 2)
            x = .7f * x + .55f * (mid[k] - low[k]);
          if (preset == 3)
            x = .78f * x + .62f * (x - mid[k]);
          output[2 * i + k] = lrintf(clamp(x, -1.f, 1.f) * 32767);
        }
        data[fill++] = (output[2 * i] + output[2 * i + 1]) / 65536.f;
        if (fill == 512) {
          analyze(data);
          fill = 0;
        }
      }
      for (int i = 0; i < n && !done && generation == gen;) {
        auto r = snd_pcm_writei(pcm, output + 2 * i, n - i);
        if (r < 0) {
          fprintf(stderr, "PCM recover %ld\n", long(r));
          if (snd_pcm_recover(pcm, r, 1) < 0) {
            failed = true;
            paused = true;
            break;
          }
        } else
          i += r;
      }
      g.lock();
      if (gen == generation) {
        if (getenv("PLUMOS_MUSIC_TRACE") && (current != b.index || b.start == 0))
          fprintf(stderr, "PCM track %d offset %ld\n", b.index, long(b.start));
        current = b.index;
        pos = b.start + n;
      }
    }
    if (pcm) {
      snd_pcm_drop(pcm);
      snd_pcm_close(pcm);
    }
  }
};
