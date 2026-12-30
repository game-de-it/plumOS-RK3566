// Standalone media I/O for plumOS handhelds. stdin controls video, no external URLs.
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <string>
#include <sstream>
#include <vector>
#include <unistd.h>
#include <fcntl.h>
#include <poll.h>
#include <sys/mman.h>
#include <xf86drm.h>
#include <xf86drmMode.h>
#include <alsa/asoundlib.h>
extern "C" {
#include <libavformat/avformat.h>
#include <libavcodec/avcodec.h>
#include <libavutil/time.h>
#include <libswscale/swscale.h>
#include <libswresample/swresample.h>
}
using namespace std;
constexpr int W=720, H=720, SIDE=420;
using Color=uint32_t;
static Color screen[W*(SIDE+900)];
static bool quitting=false;
static string env(const char *key,const char *fallback) {
    return getenv(key) ? getenv(key) : fallback;
}
#include "display.h"

// DRM scanout adapted from ../music/panel.h
struct Panel {
  Display display;
  int fd = -1;
  uint32_t crtc = 0, connector = 0;
  drmModeModeInfo mode{};
  struct Buffer {
    drm_mode_create_dumb bo{};
    uint32_t id = 0;
    Color *pixels = nullptr;
  } buffers[2];
  int next=0;
  bool openPanel() {
    fd = open(env("PLUMOS_DRM_DEVICE", "/dev/dri/card0").c_str(), O_RDWR | O_CLOEXEC);
    if (fd < 0)
      return false;
    auto res = drmModeGetResources(fd);
    if (!res)
      return false;
    for (int i = 0; !connector && i < res->count_connectors; ++i) {
      auto c = drmModeGetConnector(fd, res->connectors[i]);
      if (!c)
        continue;
      if (c->connector_type == DRM_MODE_CONNECTOR_DSI &&
          c->connection == DRM_MODE_CONNECTED && c->count_modes) {
        connector = c->connector_id;
        mode = c->modes[0];
        for (int j = 0; j < c->count_modes; ++j)
          if (c->modes[j].type & DRM_MODE_TYPE_PREFERRED) {
            mode = c->modes[j];
            break;
          }
        uint32_t possible = 0;
        for (int j = 0; j < c->count_encoders; ++j) {
          auto enc = drmModeGetEncoder(fd, c->encoders[j]);
          if (!enc) continue;
          if (enc->encoder_id == c->encoder_id)
            crtc = enc->crtc_id;
          possible |= enc->possible_crtcs;
          drmModeFreeEncoder(enc);
        }
        for (int j = 0; !crtc && j < res->count_crtcs; ++j)
          if (possible & (1u << j)) crtc = res->crtcs[j];
      }
      drmModeFreeConnector(c);
    }
    drmModeFreeResources(res);
    ifstream modelFile("/proc/device-tree/model");
    string model;
    getline(modelFile,model,'\0');
    if (!crtc || !display.configure(mode.hdisplay,mode.vdisplay,model)) return false;
    for (auto &b : buffers) {
      b.bo.width = mode.hdisplay;
      b.bo.height = mode.vdisplay;
      b.bo.bpp = 32;
      if (drmIoctl(fd, DRM_IOCTL_MODE_CREATE_DUMB, &b.bo)) return false;
      drm_mode_map_dumb map{};
      map.handle = b.bo.handle;
      if (drmModeAddFB(fd, b.bo.width, b.bo.height, 24, 32, b.bo.pitch,
                       b.bo.handle, &b.id) ||
          drmIoctl(fd, DRM_IOCTL_MODE_MAP_DUMB, &map))
        return false;
      b.pixels = (Color *)mmap(nullptr, b.bo.size, PROT_WRITE | PROT_READ,
                               MAP_SHARED, fd, map.offset);
      if (b.pixels == MAP_FAILED) return false;
    }
    next = 1;
    return !drmModeSetCrtc(fd, crtc, buffers[0].id, 0, 0, &connector, 1, &mode);
  }

  void present() {
    auto &b = buffers[next];
    display.scanout(b.pixels,b.bo.pitch/sizeof(Color));
    if (drmModePageFlip(fd, crtc, b.id, DRM_MODE_PAGE_FLIP_EVENT, nullptr)) {
      if (drmModeSetCrtc(fd, crtc, b.id, 0, 0, &connector, 1, &mode))
        quitting = 1;
    } else {
      pollfd event{fd, POLLIN, 0};
      drmEventContext ctx{};
      ctx.version = 2;
      if (poll(&event, 1, 500) <= 0 || !(event.revents & POLLIN) ||
          drmHandleEvent(fd, &ctx) < 0)
        quitting = 1;
    }
    next ^= 1;
  }
  ~Panel() {
    for (auto &b : buffers) {
      if (b.pixels && b.pixels != MAP_FAILED) munmap(b.pixels, b.bo.size);
      if (b.id) drmModeRmFB(fd, b.id);
    }
    if (fd >= 0) close(fd);
  }
};

struct Decoder {
    AVFormatContext *fmt=nullptr;
    AVCodecContext *ctx=nullptr;
    AVFrame *frame=av_frame_alloc();
    AVPacket *pkt=av_packet_alloc();
    int index=-1;
    bool open(const char *file, AVMediaType type) {
        const AVCodec *codec=nullptr;
        if (!frame || !pkt || avformat_open_input(&fmt,file,nullptr,nullptr)<0 ||
            avformat_find_stream_info(fmt,nullptr)<0 ||
            (index=av_find_best_stream(fmt,type,-1,-1,&codec,0))<0 ||
            !(ctx=avcodec_alloc_context3(codec)) ||
            avcodec_parameters_to_context(ctx,fmt->streams[index]->codecpar)<0) return false;
        ctx->thread_count=2;
        ctx->max_pixels=2048*2048;
        return avcodec_open2(ctx,codec,nullptr)>=0;
    }
    bool read() {
        for (;;) {
            int rc=avcodec_receive_frame(ctx,frame);
            if (rc!=AVERROR(EAGAIN)) return rc==0;
            bool eof=av_read_frame(fmt,pkt)<0;
            if (eof || pkt->stream_index==index)
                rc=avcodec_send_packet(ctx,eof?nullptr:pkt);
            else rc=0;
            av_packet_unref(pkt);
            if (rc<0) return false;
        }
    }
    ~Decoder() {
        av_packet_free(&pkt); av_frame_free(&frame);
        avcodec_free_context(&ctx); avformat_close_input(&fmt);
    }
};

#include "matte.h"

static void text(int y, const char *line, Color ink, int left=-1) {
    // A single line of 12x13 glyphs, transmitted as hex by the UI.
    int n=strlen(line)/39;
    if (n>27) return;
    for (int i=0;i<n;i++) for(int j=0;j<13;j++) {
        unsigned bits=0;
        if (sscanf(line+(13*i+j)*3,"%3x",&bits)!=1) return;
        for(int k=0;k<12;k++) if(bits & (2048>>k)) {
            int pos=(y+j*2)*W+(left<0 ? (W-24*n)/2 : left)+i*24+k*2;
            screen[pos]=screen[pos+1]=screen[pos+W]=screen[pos+W+1]=ink;
        }
    }
}
struct Palette {
    Color panel=0x101928, title=0xf2f5ff, second=0xbad7ee, row=0x203250;
    Color ink=0xf5f8ff, focus=0x72ebd5, focusInk=0x0b2532, hint=0xa8d8ec;
};

struct View {
    Palette palette;
    Color samples[4][4]{};
    bool swatches=false;
    unsigned arrows=0;
    uint64_t serial=0;

    // A palette applies only to the controls. Keep the current video running.
    void readPalette(istringstream &input) {
        swatches=false;
        arrows=0;
        Palette p;
        if (!(input>>hex>>p.panel>>p.title>>p.second>>p.row>>p.ink
                   >>p.focus>>p.focusInk>>p.hint)) {
            palette={};
            return;
        }
        palette=p;
        input>>ws;
        if (input.eof()) return;
        if (input.peek()=='p') {
            input.get();
            input>>arrows;
            return;
        }
        for (auto &row:samples) for (Color &color:row)
            if (!(input>>color)) return;
        swatches=true;
    }

    string file, rows[7], pending, frontKey=".", wallKey=".";
    int selected=-1;
    unsigned confirm=0;

    // Coalesce queued navigation and meter changes. One command per line.
    bool update() {
        char block[8192];
        for (;;) {
            ssize_t n=read(0,block,sizeof(block));
            if(n<=0) {
                if (!n || (errno!=EAGAIN && errno!=EINTR)) quitting=true;
                break;
            }
            pending.append(block,n);
            if(pending.size()>262144) {quitting=true;break;}
        }
        string previous=file, prevFront=frontKey, prevWall=wallKey;
        for (;;) {
            auto end=pending.find('\n');
            if(end==string::npos) break;
            istringstream input(pending.substr(0,end));
            pending.erase(0,end+1);
            input>>file>>selected>>confirm;
            for(auto &row:rows) input>>row;
            if(!input) quitting=true;
            if(!(input>>frontKey>>wallKey))frontKey=wallKey=".";
            readPalette(input);
            ++serial;
        }
        return previous!=file || prevFront!=frontKey || prevWall!=wallKey;
    }

    // The 27-cell text area leaves a 36 px gutter at each side.
    // Pulse between 55% and 100% of the theme accent without extra frames.
    void drawArrows(int64_t now, int center=459) const {
        int phase=int((now/1000)%1600);
        unsigned mix=55+45*abs(phase-800)/800;
        Color ink=0;
        for(int shift=0;shift<24;shift+=8) {
            unsigned accent=(palette.focus>>shift)&255, panel=(palette.panel>>shift)&255;
            ink|=((accent*mix+panel*(100-mix))/100)<<shift;
        }
        for(int dy=-14;dy<=14;dy++) {
            int offset=9+abs(dy);
            Color *line=screen+(center+dy)*W;
            if(arrows&1) fill_n(line+offset,6,ink);
            if(arrows&2) fill_n(line+W-offset-6,6,ink);
        }
    }

    void draw(int height=H-SIDE) const {
        bool split=height>400;
        int rowStep=split ? height*14/100 : height==270 ? 39 : 43;
        int rowHeight=rowStep-(split ? 12 : 4);
        int first=split ? height*28/100 : height==270 ? 68 : 78;
        int header=SIDE+first/2;
        fill_n(screen+SIDE*W,height*W,palette.panel);
        int center=header-13;
        int gap=split?22:15;
        text(height!=H-SIDE && rows[1]=="-" ? center : center-gap,rows[0].c_str(),palette.title);
        text(center+gap+1,rows[1].c_str(),palette.second);
        if (arrows) drawArrows(av_gettime_relative(),header);
        for(int i=0;i<4;i++) {
            if(rows[i+2]=="-") continue;
            bool focus=i==selected;
            int y=SIDE+first+i*rowStep;
            for(int j=0;j<rowHeight;j++) {
                int edge=min(j,rowHeight-1-j);
                int r=split ? (edge<2?7:edge<5?3:edge<8?1:0) : (edge<3?4:0);
                fill_n(screen+(y+j)*W+24+r,W-48-2*r,focus?palette.focus:palette.row);
            }
            Color ink=focus?palette.focusInk:palette.ink;
            int mid=y+rowHeight/2;
            int cells=strlen(rows[i+2].c_str())/39;
            int margin=min(49,(W-24*cells)/2);
            text(mid-13,rows[i+2].c_str(),ink,margin);
            if (swatches && cells<=20) for (int k=0;k<4;k++) {
                int x=550+k*32;
                for (int j=0;j<25;j++) {
                    Color *line=screen+(mid-12+j)*W+x;
                    fill_n(line,25,ink);
                    if (j>0 && j<24) fill_n(line+1,23,samples[i][k]);
                }
            }
        }
        int hint=split ? height*92/100-13 : height==270 ? 230 : 261;
        text(SIDE+hint,rows[6].c_str(),palette.hint);
    }
};

// Continue only the scenery into the 4:3 margins. Fade to the theme colour
// before reaching the central movie, so the avatar can never be repeated.
static Color tint(Color pixel,Color base,unsigned weight) {
    constexpr unsigned rb=0x00ff00ff,g=0x0000ff00;
    unsigned inverse=256-weight;
    return ((((pixel&rb)*weight+(base&rb)*inverse)>>8)&rb)
          |((((pixel&g)*weight+(base&g)*inverse)>>8)&g);
}

static void sideMargins(Display &out, const Layout::Box &a, Color panel) {
    int span=a.w*(W-SIDE)/(2*W);
    for(int y=0;y<a.h;y++) {
        Color *line=out.frame.data()+y*out.width;
        for(int i=0;i<a.x;i++) {
            unsigned weight=200*(a.x-i)/a.x;
            int sample=i*span/a.x;
            line[a.x-1-i]=tint(line[a.x+sample],panel,weight);
            line[a.x+a.w+i]=tint(line[a.x+a.w-1-sample],panel,weight);
        }
    }
}

static bool compose(Display &out,Layout &layout,const View &view) {
    auto a=layout.art, m=layout.menu;
    int pitch=out.width;
    Color *frame=out.frame.data();
    // The menu is independent of the movie. Only navigation, status changes
    // and pulsing page arrows require repainting the controls.
    bool repaint=layout.menuSerial!=view.serial || view.arrows;
    if(repaint) view.draw(layout.menuHeight);
    if (a.x || a.y) {
        // The margins belong to the theme, not the avatar. Keep custom
        // foreground and background pixels registered to the same stage.
        for(int y=0;y<out.height && (layout.split || y<m.y);y++)
            fill_n(frame+y*pitch,layout.split?m.x:pitch,view.palette.panel);
    }
    if(!layout.picture.blit(screen+(W-layout.sourceWidth)/2,layout.sourceWidth,SIDE,
                            frame+a.y*pitch+a.x,a.w,a.h,pitch)) return false;
    if (!layout.split && a.x) sideMargins(out,a,view.palette.panel);
    if(!repaint) return true;
    layout.menuSerial=view.serial;
    if(!layout.controls.blit(screen+W*SIDE,W,layout.menuHeight,frame+m.y*pitch+m.x,m.w,m.h,pitch))
        return false;
    return true;
}

static int video() {
    Panel panel;
    if (!panel.openPanel()) return 2;
    if(fcntl(0,F_SETFL,O_NONBLOCK)<0) return 3;
    Layout layout;
    layout.arrange(panel.display.width,panel.display.height);
    View view;
    Wallpaper wall, front(true);
    while (!quitting) {
        Decoder d;
        bool good=!view.file.empty() && d.open(view.file.c_str(),AVMEDIA_TYPE_VIDEO);
        int64_t begin=0,pts=0,deadline=0;
        SwsContext *scale=nullptr;
        int frames=0;
        fill_n(screen,W*H,0x142137);
        Matte matte;
        const bool hasFront=good && front.selectImage(view.frontKey);
        bool overlay=good && view.wallKey!="-" && matte.open(view.file) && wall.selectImage(view.wallKey);
        if(overlay) copy(wall.bg.begin(),wall.bg.end(),screen);
        else if(good) fill_n(screen,W*SIDE,0xfcfcfc);
        for (;;) {
            if (good && d.read()) {
                AVFrame *f=d.frame;
                int size=max(f->width,f->height);
                int w=SIDE*f->width/size, h=SIDE*f->height/size;
                scale=sws_getCachedContext(scale,f->width,f->height,(AVPixelFormat)f->format,
                    w,h,AV_PIX_FMT_BGRA,SWS_BILINEAR,nullptr,nullptr,nullptr);
                // Repaint the margins too: blending a translucent foreground
                // on the previous frame would make it opaque after a few frames.
                if(hasFront){
                    if(overlay) copy(wall.bg.begin(),wall.bg.end(),screen);
                    else fill_n(screen,W*SIDE,0xfcfcfc);
                }
                uint8_t *out[]={(uint8_t*)(screen+(SIDE-h)/2*W+(W-w)/2),nullptr,nullptr,nullptr};
                int pitch[]={W*4,0,0,0};
                if (!scale || sws_scale(scale,f->data,f->linesize,0,f->height,out,pitch)!=h) break;
                if(overlay){
                    if(w==SIDE && h==SIDE && matte.next(stamp(d))) wall.composite(matte.mask);
                    else {
                        overlay=false;
                        for(int y=0;y<SIDE;y++){
                            fill_n(screen+y*W,(W-SIDE)/2,0xfcfcfc);
                            fill_n(screen+y*W+(W+SIDE)/2,(W-SIDE)/2,0xfcfcfc);
                        }
                    }
                }
                if(hasFront) front.drawFront();
                if (!frames++) {
                    begin=av_gettime_relative();
                    pts=f->best_effort_timestamp;
                }
                deadline=begin+av_rescale_q(f->best_effort_timestamp-pts,
                         d.fmt->streams[d.index]->time_base,AV_TIME_BASE_Q);
                if (deadline>av_gettime_relative()+500000) break;
            } else if(frames) break;
            if (!compose(panel.display,layout,view)) return 4;
            int64_t wait=deadline-av_gettime_relative();
            if (wait>0) av_usleep(wait);
            panel.present();
            if (quitting) break;
            // Confirm only after scanout took the new frame, never at decode time.
            if (view.confirm) {
                printf("%u %d\n",view.confirm,frames>0 || view.file=="-");
                fflush(stdout);
                view.confirm=0;
            }
            pollfd control{0,POLLIN,0};
            if (poll(&control,1,frames?0:150)>0 && view.update()) break;
        }
        sws_freeContext(scale);
    }
    return 0;
}

static int playback(const char *file) {
    Decoder d;
    if (!d.open(file,AVMEDIA_TYPE_AUDIO)) return 3;
    snd_pcm_t *pcm=nullptr;
    if (snd_pcm_open(&pcm,"plumos_output",SND_PCM_STREAM_PLAYBACK,0)<0 ||
        snd_pcm_set_params(pcm,SND_PCM_FORMAT_S16_LE,SND_PCM_ACCESS_RW_INTERLEAVED,2,48000,1,100000)<0) return 4;
    SwrContext *sw=nullptr;
    AVChannelLayout stereo=AV_CHANNEL_LAYOUT_STEREO;
    int frames=0;
    for (;;) {
        bool more=d.read();
        auto f=d.frame;
        if(!sw && (!more || swr_alloc_set_opts2(&sw,&stereo,AV_SAMPLE_FMT_S16,48000,
           &f->ch_layout,(AVSampleFormat)f->format,f->sample_rate,0,nullptr)<0 || swr_init(sw)<0)) return 5;
        int16_t samples[8192*2];
        uint8_t *buf=(uint8_t*)samples;
        int n=swr_convert(sw,&buf,8192,more?(const uint8_t**)f->extended_data:nullptr,more?f->nb_samples:0);
        if(n<0) return 5;
        for(int i=0;i<n;) {
            int rc=snd_pcm_writei(pcm,samples+i*2,n-i);
            if (rc<0) {
                if (snd_pcm_recover(pcm,rc,1)<0) return 6;
            } else i+=rc;
        }
        frames+=n;
        if(!more && !n) break;
    }
    swr_free(&sw);
    int rc=snd_pcm_drain(pcm);
    snd_pcm_close(pcm);
    return frames && rc>=0 ? 0 : 7;
}

static int capture(const char *device) {
    snd_pcm_t *pcm=nullptr;
    if(snd_pcm_open(&pcm,device,SND_PCM_STREAM_CAPTURE,0)<0 ||
       snd_pcm_set_params(pcm,SND_PCM_FORMAT_S16_LE,SND_PCM_ACCESS_RW_INTERLEAVED,1,24000,1,80000)<0) return 8;
    pollfd control{0,POLLIN,0};
    for(int i=0;i<1000 && !poll(&control,1,0);i++) {
        int16_t data[480];
        int n=snd_pcm_readi(pcm,data,480);
        if(n<0 || fwrite(data,2,n,stdout)!=(size_t)n) return 9;
    }
    snd_pcm_drop(pcm);
    snd_pcm_close(pcm);
    return 0;
}

int main(int argc,char **argv) {
    av_log_set_level(AV_LOG_QUIET);
    if(argc==2 && !strcmp(argv[1],"video")) return video();
    if(argc==5 && !strcmp(argv[1],"mask")) return makeMask(argv[2],argv[3],argv[4]);
    if(argc==3 && !strcmp(argv[1],"foreground")) return !Wallpaper(true).load(argv[2]);
    if(argc==3 && !strcmp(argv[1],"wallpaper")) return !Wallpaper().load(argv[2]);
    if(argc!=3) return 1;
    if(!strcmp(argv[1],"play")) return playback(argv[2]);
    if(!strcmp(argv[1],"capture")) return capture(argv[2]);
    Decoder d;
    return !(d.open(argv[2],AVMEDIA_TYPE_VIDEO) && d.read());
}
