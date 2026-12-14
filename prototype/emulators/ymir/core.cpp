// Experimental NTSC benchmarking adapter. No persistent saves or state writes.
// Ymir generates RGBA in software. RetroArch presents XRGB8888 via Vulkan.
#include "libretro.h"
#include <ymir/sys/saturn.hpp>
#include <ymir/media/loader/loader.hpp>
#include <chrono>
#include <cstdio>
#include <fstream>
#include <mutex>
#include <memory>
#include <vector>

namespace {
using Clock = std::chrono::steady_clock;
using Button = ymir::peripheral::Button;
retro_environment_t env;
retro_video_refresh_t present;
retro_audio_sample_batch_t play;
retro_input_poll_t poll_pad;
retro_input_state_t read_pad;
std::mutex pixels_lock, audio_lock;
std::vector<uint32_t> pixels, output;
std::vector<int16_t> samples, batch;
unsigned w, h, frame;
Button buttons;
std::unique_ptr<ymir::Saturn> sat;

void screen(uint32 *fb, uint32 width, uint32 height, void *) {
    std::lock_guard lock(pixels_lock);
    w = width;
    h = height;
    pixels.resize(w*h);
    for (size_t i=0; i<pixels.size(); ++i) {
        auto c = fb[i];
        pixels[i] = ((c & 255) << 16) | (c & 0xff00) | ((c >> 16) & 255);
    }
}

void sound(sint16 l, sint16 r, void *) {
    std::lock_guard lock(audio_lock);
    samples.push_back(l);
    samples.push_back(r);
}

void input() {
    static constexpr Button map[] = {
        Button::A, Button::X, Button::None, Button::Start,
        Button::Up, Button::Down, Button::Left, Button::Right,
        Button::B, Button::Y, Button::Z, Button::C, Button::L, Button::R
    };
    poll_pad();
    uint16_t state = uint16_t(Button::Default);
    for (unsigned i=0; i<std::size(map); ++i)
        if (read_pad(0, RETRO_DEVICE_JOYPAD, 0, i)) state &= ~uint16_t(map[i]);
    buttons = Button(state);
}
}

extern "C" {
void retro_set_environment(retro_environment_t fn) { env = fn; }
void retro_set_video_refresh(retro_video_refresh_t fn) { present = fn; }
void retro_set_input_poll(retro_input_poll_t fn) { poll_pad = fn; }
void retro_set_input_state(retro_input_state_t fn) { read_pad = fn; }
void retro_set_audio_sample_batch(retro_audio_sample_batch_t fn) { play = fn; }
void retro_set_audio_sample(retro_audio_sample_t) {}
void retro_set_controller_port_device(unsigned, unsigned) {}
unsigned retro_api_version() { return RETRO_API_VERSION; }
void retro_init() {}
void retro_unload_game() {
    sat.reset();
    pixels.clear(); output.clear(); samples.clear(); batch.clear();
}
void retro_deinit() { retro_unload_game(); }
void retro_get_system_info(retro_system_info *i) {
    *i = {"Ymir (benchmark)", "0.4.3-5729fa0", "cue|chd|ccd|mds|iso", true, true};
}
void retro_get_system_av_info(retro_system_av_info *i) {
    *i = {{320,224,704,512,4.0f/3}, {59.94,44100}};
}
unsigned retro_get_region() { return RETRO_REGION_NTSC; }
bool retro_load_game(const retro_game_info *game) {
    retro_pixel_format fmt = RETRO_PIXEL_FORMAT_XRGB8888;
    const char *dir = nullptr;
    if (!game || !game->path || !env(RETRO_ENVIRONMENT_SET_PIXEL_FORMAT, &fmt) ||
        !env(RETRO_ENVIRONMENT_GET_SYSTEM_DIRECTORY, &dir) || !dir) return false;
    std::array<uint8, ymir::sys::kIPLSize> bios;
    bool found = false;
    for (auto name : {"saturn_bios.bin","sega_101.bin","mpr-17933.bin"}) {
        std::ifstream in(std::filesystem::path(dir)/name, std::ios::binary);
        if (in.read(reinterpret_cast<char*>(bios.data()),bios.size()) && in.peek()==EOF) {
            found = true;
            break;
        }
    }
    if (!found) { fprintf(stderr,"Ymir requires a 512 KiB Saturn BIOS\n"); return false; }
    ymir::media::Disc disc{};
    if (!ymir::media::LoadDisc(game->path,disc,false,[](auto, std::string msg) {
        fprintf(stderr,"Ymir: %s\n", msg.c_str());
    })) return false;
    sat = std::make_unique<ymir::Saturn>();
    sat->configuration.audio.threadedSCSP = true;
    sat->configuration.swRenderer.threadedVDP1 = true;
    sat->configuration.swRenderer.threadedVDP2 = true;
    if (!sat->VDP.UseSoftwareRenderer()) { sat.reset(); return false; }
    sat->VDP.SetSoftwareRenderCallback({nullptr,screen});
    sat->SCSP.SetSampleCallback({nullptr,sound});
    auto &port = sat->SMPC.GetPeripheralPort1();
    port.SetPeripheralReportCallback({nullptr, [](ymir::peripheral::PeripheralReport &p, void*) {
        p.report.controlPad.buttons = buttons;
    }});
    port.ConnectControlPad();
    ymir::bup::BackupMemory backup;
    backup.CreateInMemory(ymir::sys::kInternalBackupRAMSize);
    if (!sat->mem.SetInternalBackupRAM(std::move(backup))) { sat.reset(); return false; }
    sat->LoadIPL(bios);
    sat->LoadDisc(std::move(disc));
    sat->AutodetectRegion();
    sat->Reset(true);
    ymir::smpc::PersistentSMPCData clock{};
    clock.STE = true;
    sat->SMPC.LoadPersistentData(clock);
    frame = 0;
    return true;
}
void retro_reset() { if (sat) sat->Reset(true); }
void retro_run() {
    input();
    const auto start = Clock::now();
    sat->RunFrame();
    const auto stop = Clock::now();
    unsigned width, height;
    {
        std::lock_guard lock(pixels_lock);
        width=w; height=h;
        output.clear();
        output.swap(pixels);
    }
    {
        std::lock_guard lock(audio_lock);
        batch.clear();
        samples.swap(batch);
    }
    if (!batch.empty()) play(batch.data(),batch.size()/2);
    present(output.empty()?nullptr:output.data(),width,height,width*4);
    using us = std::chrono::microseconds;
    fprintf(stderr,"ymir-bench %u %lld %lld %zu %ux%u %d\n", ++frame,
            (long long)std::chrono::duration_cast<us>(start.time_since_epoch()).count(),
            (long long)std::chrono::duration_cast<us>(stop-start).count(),
            batch.size()/2,width,height,!output.empty());
}
bool retro_load_game_special(unsigned,const retro_game_info*,size_t) { return false; }
size_t retro_serialize_size() { return 0; }
bool retro_serialize(void*,size_t) { return false; }
bool retro_unserialize(const void*,size_t) { return false; }
void retro_cheat_reset() {}
void retro_cheat_set(unsigned,bool,const char*) {}
void *retro_get_memory_data(unsigned) { return nullptr; }
size_t retro_get_memory_size(unsigned) { return 0; }
}
