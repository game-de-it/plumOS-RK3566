// Standalone media I/O for plumOS handhelds. stdin controls video, no external URLs.
#include <algorithm>
#include <atomic>
#include <thread>
#include <ctime>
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
  drmModeCrtc *paused=nullptr;
  bool openPanel(bool inGame=false) {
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
    if (inGame) {
      paused=drmModeGetCrtc(fd,crtc);
      if (!paused || !paused->mode_valid || !paused->buffer_id ||
          paused->mode.hdisplay!=mode.hdisplay || paused->mode.vdisplay!=mode.vdisplay)
        return false;
    }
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
    if (paused) {
      if (paused->mode_valid && paused->buffer_id)
        drmModeSetCrtc(fd,crtc,paused->buffer_id,paused->x,paused->y,&connector,1,&paused->mode);
      drmModeFreeCrtc(paused);
    }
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
        const AVInputFormat *input=nullptr;
        if(!file) {
            // All spoken replies use this pipe. Its input is a
            // non-seekable MP3, so there is no need for multi-second probing.
            input=av_find_input_format("mp3");
            fmt=avformat_alloc_context();
            if(!input || !fmt) return false;
            fmt->probesize=2048;
            fmt->max_analyze_duration=80000;
            file="/proc/self/fd/0";
        }
        if (!frame || !pkt || avformat_open_input(&fmt,file,input,nullptr)<0 ||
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

static void text(int y, const char *line, Color ink, int left=-1, int offset=0) {
    // A single line of 12x13 glyphs, transmitted as hex by the UI.
    int n=strlen(line)/39;
    string window;
    if (n>27) {
        // Decode just the visible cells, including a partially visible edge.
        int first=offset/24;
        window.assign(line+first*39,min(28,n-first)*39);
        line=window.c_str();
        n=window.size()/39;
        left=36-offset%24;
    }
    if(left<0) left=(W-24*n)/2;
    for (int i=0;i<n;i++) for(int j=0;j<13;j++) {
        unsigned bits=0;
        if (sscanf(line+(13*i+j)*3,"%3x",&bits)!=1) return;
        for(int k=0;k<12;k++) if(bits & (2048>>k)) {
            int x=left+i*24+k*2;
            if (x<36 || x+1>=W-36) continue;
            int pos=(y+j*2)*W+x;
            screen[pos]=screen[pos+1]=screen[pos+W]=screen[pos+W+1]=ink;
        }
    }
}
struct Palette {
    Color panel=0x101928, title=0xf2f5ff, second=0xbad7ee, row=0x203250;
    Color ink=0xf5f8ff, focus=0x72ebd5, focusInk=0x0b2532, hint=0xa8d8ec;
};

#include "dashboard.h"

struct View {
    char dashboardMode=0;
    bool connected=false;
    Palette palette;
    Color samples[4][4]{};
    bool swatches=false;
    unsigned arrows=0;
    uint64_t serial=0;

    // A palette applies only to the controls. Keep the current video running.
    void readPalette(istringstream &input) {
        swatches=false;
        dashboardMode=0;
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
        if (input.peek()=='h' || input.peek()=='d') {
            input>>dashboardMode>>connected;
            return;
        }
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

    // Only a selected filename or the second line during audio playback
    // can exceed the 27-cell viewport. Retain progress across tip updates.
    int scrollRow=-1;
    int64_t scrollStart=0;
    string scrollText;
    void trackFilename(int64_t now) {
        int row=(selected>=0 && selected<4) ? selected+2 : 1;
        // The game title must remain readable while a question is selected.
        if(rows[1].size()>27*39) row=1;
        if(rows[row].size()<=27*39) {
            scrollRow=-1;
            scrollText.clear();
        } else if(scrollRow!=row || scrollText!=rows[row]) {
            scrollRow=row;
            scrollText=rows[row];
            scrollStart=now;
        }
    }
    int scrollOffset(int64_t now) const {
        if(scrollRow<0) return 0;
        int distance=(int(scrollText.size()/39)-27)*24;
        // Move three cells per second and pause at both ends.
        int travel=(distance*1000+71)/72;
        int elapsed=int(((now-scrollStart)/1000)%(900+travel+1500));
        return clamp((elapsed-900)*72/1000,0,distance);
    }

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
            trackFilename(av_gettime_relative());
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

    void draw(int height=H-SIDE, int offset=0) const {
        bool split=height>400;
        int rowStep=split ? height*14/100 : height==270 ? 39 : 43;
        int rowHeight=rowStep-(split ? 12 : 4);
        int first=split ? height*28/100 : height==270 ? 68 : 78;
        int header=SIDE+first/2;
        fill_n(screen+SIDE*W,height*W,palette.panel);
        if(dashboardMode){
            dashboard::draw(height,palette,rows,selected,dashboardMode,connected);
            return;
        }
        int center=header-13;
        int gap=split?22:15;
        text(height!=H-SIDE && rows[1]=="-" ? center : center-gap,rows[0].c_str(),palette.title);
        text(center+gap+1,rows[1].c_str(),palette.second,-1,scrollRow==1?offset:0);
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
            text(mid-13,rows[i+2].c_str(),ink,margin,scrollRow==i+2?offset:0);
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

static bool compose(Display &out,Layout &layout,const View &view,bool extendArt=true) {
    auto a=layout.art, m=layout.menu;
    int pitch=out.width;
    Color *frame=out.frame.data();
    // Keep reusing the menu during the pauses at either end of a long name.
    int offset=view.scrollOffset(av_gettime_relative());
    int minute=view.dashboardMode?dashboard::minute():-1;
    bool repaint=minute!=layout.menuMinute || layout.menuSerial!=view.serial || view.arrows || layout.menuOffset!=offset;
    if(repaint) view.draw(layout.menuHeight,offset);
    if (a.x || a.y) {
        // The margins belong to the theme, not the avatar. Keep custom
        // foreground and background pixels registered to the same stage.
        for(int y=0;y<out.height && (layout.split || y<m.y);y++)
            fill_n(frame+y*pitch,layout.split?m.x:pitch,view.palette.panel);
    }
    if(!layout.picture.blit(screen+(W-layout.sourceWidth)/2,layout.sourceWidth,SIDE,
                            frame+a.y*pitch+a.x,a.w,a.h,pitch)) return false;
    if (extendArt && !layout.split && a.x) sideMargins(out,a,view.palette.panel);
    if(!repaint) return true;
    layout.menuSerial=view.serial;
    layout.menuOffset=offset;
    layout.menuMinute=minute;
    if(!layout.controls.blit(screen+W*SIDE,W,layout.menuHeight,frame+m.y*pitch+m.x,m.w,m.h,pitch))
        return false;
    return true;
}

#include "game-screen.h"

// Separate demuxer keeps full ALSA buffers even when a video frame is slow.
// Only the audio worker accesses ALSA. The display follows its playback head.
struct Sound {
    atomic<bool> cancel{false};
    atomic<int> result{-1};
    atomic<int64_t> origin{0};
    thread worker;
    snd_pcm_t *pcm=nullptr;
    SwrContext *sw=nullptr;
    int64_t written=0;
    int recoveries=0;
    int peak=0;
    ~Sound() {
        cancel=true;
        if(worker.joinable()) worker.join();
        if(pcm) { snd_pcm_drop(pcm); snd_pcm_close(pcm); }
        swr_free(&sw);
    }

    int write(const int16_t *samples,int n) {
        for(int i=0;i<n && !cancel;) {
            int rc=snd_pcm_writei(pcm,samples+i*2,n-i);
            if(rc<0) {
                if(++recoveries>8 || snd_pcm_recover(pcm,rc,1)<0) return 6;
                continue;
            }
            if(!rc) return 6;
            i+=rc;
            written+=rc;
            snd_pcm_sframes_t pending=0;
            if(snd_pcm_state(pcm)==SND_PCM_STATE_RUNNING && snd_pcm_delay(pcm,&pending)>=0 &&
               pending>=0 && pending<=written)
                origin=av_gettime_relative()-av_rescale(written-pending,1000000,48000);
        }
        return 0;
    }

    int play(const char *file,int64_t videoStart=AV_NOPTS_VALUE) {
        Decoder d;
        if(!d.open(file,AVMEDIA_TYPE_AUDIO)) return 3;
        if(snd_pcm_open(&pcm,"plumos_output",SND_PCM_STREAM_PLAYBACK,0)<0 ||
           snd_pcm_set_params(pcm,SND_PCM_FORMAT_S16_LE,SND_PCM_ACCESS_RW_INTERLEAVED,2,48000,1,100000)<0) return 4;
        AVChannelLayout stereo=AV_CHANNEL_LAYOUT_STEREO;
        int16_t samples[8192*2]{};
        bool notify=!file;
        for(;;) {
            if(cancel) return 0;
            bool more=d.read();
            AVFrame *f=d.frame;
            if(!sw) {
                if(!more || swr_alloc_set_opts2(&sw,&stereo,AV_SAMPLE_FMT_S16,48000,
                   &f->ch_layout,(AVSampleFormat)f->format,f->sample_rate,0,nullptr)<0 || swr_init(sw)<0) return 5;
                // Preserve a delayed audio start rather than pulling speech forward.
                if(videoStart!=AV_NOPTS_VALUE && f->best_effort_timestamp!=AV_NOPTS_VALUE) {
                    int64_t offset=av_sat_sub64(av_rescale_q(f->best_effort_timestamp,
                        d.fmt->streams[d.index]->time_base,AV_TIME_BASE_Q),videoStart);
                    int gap=av_rescale(clamp<int64_t>(offset,0,30000000),48000,1000000);
                    while(gap>0 && !cancel) {
                        int n=min(gap,8192);
                        if(write(samples,n))return 6;
                        gap-=n;
                    }
                }
            }
            uint8_t *buf=(uint8_t*)samples;
            int n=swr_convert(sw,&buf,8192,more?(const uint8_t**)f->extended_data:nullptr,more?f->nb_samples:0);
            if(n<0) return 5;
            if(!more && !n) break;
            if(videoStart!=AV_NOPTS_VALUE)
                for(int i=0;i<2*n;i++) peak=max(peak,abs(int(samples[i])));
            if(write(samples,n))return 6;
            if(notify && written>=4800) {
                puts("primed");
                fflush(stdout);
                notify=false;
            }
        }
        return !cancel && written && snd_pcm_drain(pcm)>=0 ? 0 : 7;
    }
};

// Present conversation attachments through the existing DRM owner. Keep the
// whole frame visible, including on rotated, square and widescreen panels.
static void attachment(Panel &panel,View &view) {
    const string command=view.file;
    const string path=command.substr(6);
    const unsigned ticket=view.confirm;
    Sound audio;
    bool movie=path.size()>=4 && path.substr(path.size()-4)==".mp4";
    Decoder d;
    vector<Color> pixels, scaled;
    int w=0,h=0;
    bool ok=movie ? d.open(path.c_str(),AVMEDIA_TYPE_VIDEO) && d.ctx->codec_id==AV_CODEC_ID_H264
                  : readStill(path,pixels,w,h);
    bool sound=ok && movie && av_find_best_stream(d.fmt,AVMEDIA_TYPE_AUDIO,-1,-1,nullptr,0)>=0;
    if(sound) {
        static const string autoConfig=env("ALSA_CONFIG_PATH","");
        string config=command[0]=='s' ? env("PLUMOS_MUSE_INTERNAL","") : autoConfig;
        snd_config_update_free_global();
        if(config.empty()) unsetenv("ALSA_CONFIG_PATH");
        else setenv("ALSA_CONFIG_PATH",config.c_str(),1);
    }
    Display &out=panel.display;
    SwsContext *scale=nullptr;
    int64_t start=0,first=0,deadline=0;
    int frames=0;
    pollfd control{0,POLLIN,0};
    auto changed=[&](int wait){
        return poll(&control,1,wait)>0 && view.update();
    };
    while(!quitting && ok && (!movie || d.read())) {
        AVFrame *f=d.frame;
        if(movie) { w=f->width; h=f->height; }
        if(!dimensions(w,h)) break;
        int dw=min(out.width,max(1,out.height*w/h));
        int dh=min(out.height,max(1,out.width*h/w));
        scale=sws_getCachedContext(scale,w,h,movie?(AVPixelFormat)f->format:AV_PIX_FMT_BGRA,
                    dw,dh,AV_PIX_FMT_BGRA,SWS_BILINEAR,nullptr,nullptr,nullptr);
        scaled.resize(dw*dh+32);
        uint8_t *dst[]={(uint8_t*)scaled.data()};
        int pitch[]={dw*4};
        const uint8_t *still[]={(uint8_t*)pixels.data()};
        int stride[]={w*4};
        if(!scale || sws_scale(scale,movie?f->data:still,movie?f->linesize:stride,
                              0,h,dst,pitch)!=dh)break;
        if(movie) {
            int64_t pts=f->best_effort_timestamp;
            if(!frames) {
                start=av_gettime_relative();
                first=pts;
                if(sound) {
                    int64_t videoStart=pts==AV_NOPTS_VALUE ? 0 :
                        av_rescale_q(pts,d.fmt->streams[d.index]->time_base,AV_TIME_BASE_Q);
                    audio.worker=thread([&,videoStart]{ audio.result=audio.play(path.c_str(),videoStart); });
                }
            }
            if(audio.result>0) break;
            int64_t clock=audio.origin.load();
            if(clock) start=clock;
            int64_t next=pts==AV_NOPTS_VALUE || first==AV_NOPTS_VALUE ? start+frames*33333LL :
                av_sat_add64(start,av_rescale_q(av_sat_sub64(pts,first),d.fmt->streams[d.index]->time_base,AV_TIME_BASE_Q));
            int64_t now=av_gettime_relative();
            deadline=clamp(next,frames?deadline:start,now+int64_t(500000));
            if(frames && sound && deadline<now-65000) {
                if(changed(0)) break;
                continue;
            }
        }
        if(changed(max<int64_t>(0,(deadline-av_gettime_relative())/1000))) break;
        fill(out.frame.begin(),out.frame.end(),0);
        for(int y=0;y<dh;y++)
            copy_n(scaled.data()+y*dw,dw,out.frame.data()+((out.height-dh)/2+y)*out.width+(out.width-dw)/2);
        panel.present();
        if(quitting) break;
        ++frames;
        if(view.confirm) {
            printf("%u %d\n",view.confirm,sound?2:1);
            fflush(stdout);
            view.confirm=0;
        }
        if(!movie) break;
    }
    sws_freeContext(scale);
    if(view.file!=command || quitting) return;
    if(sound && frames) {
        while(!quitting && audio.result<0)
            if(changed(15)) return;
        if(quitting) return;
        audio.worker.join();
        // A second acknowledgement ends a voiced clip without looping speech.
        printf("%u %d %lld %d %d %d\n",ticket,audio.result==0,(long long)audio.written,
               audio.peak,audio.recoveries,frames);
        fflush(stdout);
        while(!quitting && !changed(200)) {}
        return;
    }
    if(!frames && view.confirm) {
        printf("%u 0\n",view.confirm);
        fflush(stdout);
        view.confirm=0;
    }
    if(!movie || !frames) {
        while(!quitting && !changed(200)) {}
    } else {
        changed(frames==1?500:33);
    }
}

static int video() {
    Panel panel;
    if (!panel.openPanel()) return 2;
    if(fcntl(0,F_SETFL,O_NONBLOCK)<0) return 3;
    Layout layout;
    layout.arrange(panel.display.width,panel.display.height);
    printf("layout %d\n",layout.split);
    fflush(stdout);
    View view;
    Wallpaper wall, front(true);
    while (!quitting) {
        if (view.file.rfind("media:",0)==0 || view.file.rfind("sound:",0)==0) {
            attachment(panel,view);
            layout.menuSerial=0;
            continue;
        }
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
                bool gallery=view.wallKey.rfind("@",0)==0;
                bool ready=gallery ? frames>0 && overlay : frames>0 || view.file=="-";
                printf("%u %d\n",view.confirm,ready);
                fflush(stdout);
                view.confirm=0;
            }
            pollfd control{0,POLLIN,0};
            if (poll(&control,1,frames?0:(view.scrollRow>=0?33:150))>0 && view.update()) break;
        }
        sws_freeContext(scale);
    }
    return 0;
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
    if(argc==2 && !strcmp(argv[1],"speech")) {
        Sound sound;
        int rc=sound.play(nullptr);
        if(!rc) printf("%lld %d\n",(long long)sound.written,sound.recoveries);
        return rc;
    }
    if(argc==2 && !strcmp(argv[1],"guide")) return game_screen::run();
    if(argc==2 && !strcmp(argv[1],"video")) return video();
    if(argc==5 && !strcmp(argv[1],"mask")) return makeMask(argv[2],argv[3],argv[4]);
    if(argc==3 && !strcmp(argv[1],"foreground")) return !Wallpaper(true).load(argv[2]);
    if(argc==3 && !strcmp(argv[1],"wallpaper")) return !Wallpaper().load(argv[2]);
    if(argc!=3) return 1;
    if(!strcmp(argv[1],"play")) return Sound().play(argv[2]);
    if(!strcmp(argv[1],"capture")) return capture(argv[2]);
    Decoder d;
    return !(d.open(argv[2],AVMEDIA_TYPE_VIDEO) && d.read());
}
