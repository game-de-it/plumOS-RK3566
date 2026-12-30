// Input pairs are the two official renders. Store background visibility (1-alpha)
// only; the ordinary player still decodes just the light movie at runtime.
#pragma once
#include <zlib.h>
#include <png.h>
#include <jpeglib.h>
#include <setjmp.h>
#include <sys/stat.h>
#include <memory>

using File = unique_ptr<FILE, decltype(&fclose)>;
static constexpr int PIXELS = SIDE*SIDE;
static constexpr uint32_t MATTE_V1 = 0x314D4752;
static constexpr int MAX_FRAMES = 600;
static int64_t stamp(Decoder &d) {
    return av_rescale_q(d.frame->best_effort_timestamp,
                        d.fmt->streams[d.index]->time_base, AV_TIME_BASE_Q);
}

static int makeMask(const char *light, const char *dark, const char *out) {
    Decoder a,b;
    if (!a.open(light,AVMEDIA_TYPE_VIDEO) || !b.open(dark,AVMEDIA_TYPE_VIDEO)) return 10;
    File fp(fopen(out,"wb"),fclose);
    if (!fp) return 11;
    uint32_t header[]={MATTE_V1,SIDE,0};
    if (fwrite(header,sizeof header,1,fp.get())!=1) return 11;
    vector<uint8_t> diff(480*480), mask(PIXELS+64), packed(compressBound(PIXELS));
    unique_ptr<SwsContext,decltype(&sws_freeContext)> scale(
        sws_getContext(480,480,AV_PIX_FMT_GRAY8,SIDE,SIDE,AV_PIX_FMT_GRAY8,
                       SWS_BILINEAR,nullptr,nullptr,nullptr),sws_freeContext);
    if (!scale) return 12;
    int64_t last=-1;
    // Limited-range H.264: Y(white)-Y(black)=219. Suppress codec noise
    // at the endpoints, not bright foreground pixels like fur and eye glints.
    uint8_t lut[511];
    for(int i=-255;i<=255;i++)
        lut[i+255]=i<=5?0:i>=214?255:(i*255+109)/219;
    while (a.read()) {
        if (!b.read() || ++header[2]>MAX_FRAMES) return 13;
        int64_t t=stamp(a);
        if (t<=last || t!=stamp(b)) return 13;
        last=t;
        for (auto f:{a.frame,b.frame})
            if (f->width!=480 || f->height!=480 || f->format!=AV_PIX_FMT_YUV420P ||
                f->color_range==AVCOL_RANGE_JPEG || f->decode_error_flags) return 14;
        // Changing the neutral backdrop does not change the chroma of the
        // character. Reject misaligned poses instead of displaying a ghost.
        int chroma=0, negative=0, clear=0;
        for(int k=1;k<=2;k++) for(int y=0;y<240;y++){
            auto l=a.frame->data[k]+a.frame->linesize[k]*y;
            auto d=b.frame->data[k]+b.frame->linesize[k]*y;
            for(int x=0;x<240;x++) chroma+=abs(l[x]-d[x]);
        }
        for(int y=0;y<480;y++){
            auto l=a.frame->data[0]+a.frame->linesize[0]*y;
            auto d=b.frame->data[0]+b.frame->linesize[0]*y;
            for(int x=0;x<480;x++){
                int v=l[x]-d[x];
                negative+=v < -16;
                clear+=l[x]>=230 && d[x]<=21;
                diff[y*480+x]=lut[v+255];
            }
        }
        if (chroma>240*240*2*3 || negative>480*480/100 || clear<480*480/100) return 15;
        const uint8_t *src[]={diff.data()}; int stride[]={480};
        uint8_t *dst[]={mask.data()}; int pitch[]={SIDE};
        if (sws_scale(scale.get(),src,stride,0,480,dst,pitch)!=SIDE) return 16;
        uLongf len=packed.size();
        if(compress2(packed.data(),&len,mask.data(),PIXELS,1)!=Z_OK) return 17;
        uint32_t n=len;
        if(fwrite(&t,sizeof t,1,fp.get())!=1 || fwrite(&n,sizeof n,1,fp.get())!=1 ||
           fwrite(packed.data(),1,n,fp.get())!=n || ftell(fp.get())>16*1024*1024) return 18;
    }
    if(!header[2] || b.read()) return 19;
    for(auto f:{&a,&b}){
        auto count=f->fmt->streams[f->index]->nb_frames;
        if(count && count!=header[2]) return 19;
    }
    if(fseek(fp.get(),0,SEEK_SET) || fwrite(header,sizeof header,1,fp.get())!=1 ||
       fflush(fp.get())) return 18;
    return 0;
}

struct Matte {
    File fp{nullptr,fclose};
    vector<uint8_t> packed, mask;
    uint32_t remaining=0;
    bool open(const string &movie){
        fp.reset(fopen((movie+".mask").c_str(),"rb"));
        uint32_t header[3];
        if(!fp || fread(header,sizeof header,1,fp.get())!=1 ||
           header[0]!=MATTE_V1 || header[1]!=SIDE || !header[2] || header[2]>MAX_FRAMES)
            return false;
        remaining=header[2];
        packed.resize(compressBound(PIXELS));
        mask.resize(PIXELS);
        return true;
    }
    bool next(int64_t pts){
        int64_t t;
        uint32_t n;
        uLongf len=PIXELS;
        if(!remaining) return false;
        --remaining;
        return fread(&t,sizeof t,1,fp.get())==1 && t==pts &&
               fread(&n,sizeof n,1,fp.get())==1 && n<=packed.size() &&
               fread(packed.data(),1,n,fp.get())==n &&
               uncompress(mask.data(),&len,packed.data(),n)==Z_OK && len==PIXELS;
    }
};

struct ImageError { jpeg_error_mgr base; jmp_buf jump; };
static bool dimensions(unsigned w,unsigned h) {
    return w && h && w<=4096 && h<=4096 && uint64_t(w)*h<=12000000;
}
static bool readJpeg(FILE *file,vector<Color> &pixels,int &w,int &h){
    jpeg_decompress_struct c{};
    ImageError error{};
    c.err=jpeg_std_error(&error.base);
    error.base.error_exit=[](j_common_ptr p){longjmp(((ImageError*)p->err)->jump,1);};
    if(setjmp(error.jump)){jpeg_destroy_decompress(&c);return false;}
    jpeg_create_decompress(&c);
    jpeg_stdio_src(&c,file);
    jpeg_read_header(&c,TRUE);
    if(!dimensions(c.image_width,c.image_height)){jpeg_destroy_decompress(&c);return false;}
    c.out_color_space=JCS_EXT_BGRA;
    jpeg_start_decompress(&c);
    w=c.output_width;h=c.output_height;
    pixels.resize(w*h);
    while(c.output_scanline<c.output_height){
        JSAMPROW row=(JSAMPROW)(pixels.data()+w*c.output_scanline);
        jpeg_read_scanlines(&c,&row,1);
    }
    jpeg_finish_decompress(&c);
    jpeg_destroy_decompress(&c);
    return !error.base.num_warnings;
}
// Keep the color channels premultiplied while filtering a transparent PNG.
// A layer without a transparent opening must not obscure the entire avatar.
static bool prepareFront(vector<Color> &pixels){
    bool hasOpening=false, hasArt=false;
    for(Color &c:pixels){
        unsigned a=c>>24;
        if(!a) hasOpening=true;
        if(a) hasArt=true;
        if(a==255) continue;
        Color src=c;
        c=a<<24;
        for(int shift=0;shift<24;shift+=8)
            c|=((((src>>shift)&255)*a+127)/255)<<shift;
    }
    return hasOpening && hasArt;
}
static inline Color over(Color top,Color bottom){
    unsigned a=top>>24;
    if(!a)return bottom;
    if(a==255)return top;
    Color out=0xff000000;
    for(int shift=0;shift<24;shift+=8){
        unsigned channel=((top>>shift)&255)+(((bottom>>shift)&255)*(255-a)+127)/255;
        out|=min(channel,255u)<<shift;
    }
    return out;
}

static bool readStill(const string &path,vector<Color> &pixels,int &w,int &h,bool pngOnly=false){
        File file(fopen(path.c_str(),"rb"),fclose);
        if(!file) return false;
        if(path.size()>=4 && !strcasecmp(path.c_str()+path.size()-4,".png")){
            png_image im{};
            im.version=PNG_IMAGE_VERSION;
            if(!png_image_begin_read_from_stdio(&im,file.get())) return false;
            if(!dimensions(im.width,im.height)){png_image_free(&im);return false;}
            im.format=PNG_FORMAT_BGRA;
            w=im.width;h=im.height;
            pixels.resize(w*h);
            bool ok=png_image_finish_read(&im,nullptr,pixels.data(),0,nullptr);
            png_image_free(&im);
            if(!ok)return false;
        }else if(pngOnly || !readJpeg(file.get(),pixels,w,h))return false;
        return true;
}

struct Wallpaper {
    const bool foreground;
    explicit Wallpaper(bool front=false):foreground(front){}
    vector<Color> bg;
    string source;
    timespec modified{};
    off_t size=0;
    bool selectImage(const string &token) {
        if(token=="-" || token.empty()) return false;
        string base=string("/storage/user/Images/Muse/")+(foreground?"foreground":"background");
        if(token=="."){
            if(load(base+".png")) return true;
            return !foreground && (load(base+".jpg") || load(base+".jpeg"));
        }
        // @ previews one filename from the local gallery. Never accept a path.
        const bool gallery=!foreground && token[0]=='@';
        if(gallery) base="/storage/user/Roms/MUSE/Downloads/Images";
        size_t start=gallery ? 1 : 0;
        size_t length=token.size()-start;
        if(!length || length>510 || length%2)return false;
        string name;
        const string digits="0123456789abcdef";
        for(size_t i=start;i<token.size();i+=2) {
            auto hi=digits.find(token[i]),lo=digits.find(token[i+1]);
            if(hi==string::npos || lo==string::npos)return false;
            char c=char(hi*16+lo);
            if(c=='/' || c=='\\' || !c)return false;
            name+=c;
        }
        struct stat st{};
        if(name[0]=='.' || lstat(base.c_str(),&st) || !S_ISDIR(st.st_mode))return false;
        auto dot=name.find_last_of('.');
        if(dot==string::npos)return false;
        string ext=name.substr(dot);
        for(char &c:ext) if(c>='A' && c<='Z')c+='a'-'A';
        if(ext!=".png" && (foreground || (ext!=".jpg" && ext!=".jpeg"))) return false;
        return load(base+"/"+name);
    }
    bool load(const string &path){
        struct stat st{};
        if(lstat(path.c_str(),&st) || !S_ISREG(st.st_mode) || st.st_size<8 ||
           st.st_size>16*1024*1024) return false;
        if(source==path && modified.tv_sec==st.st_mtim.tv_sec &&
           modified.tv_nsec==st.st_mtim.tv_nsec && size==st.st_size) return true;
        vector<Color> pixels;
        int w,h;
        if(!readStill(path,pixels,w,h,foreground))return false;
        if(foreground && !prepareFront(pixels)) return false;
        int cw=min(w,max(1,h*W/SIDE)), ch=min(h,max(1,w*SIDE/W));
        auto scale=sws_getContext(cw,ch,AV_PIX_FMT_BGRA,W,SIDE,AV_PIX_FMT_BGRA,
                                 SWS_BILINEAR,nullptr,nullptr,nullptr);
        if(!scale)return false;
        vector<Color> result(W*SIDE);
        const uint8_t *in[]={(uint8_t*)(pixels.data()+(h-ch)/2*w+(w-cw)/2)};
        int stride[]={w*4}, pitch[]={W*4};
        uint8_t *out[]={(uint8_t*)result.data()};
        int height=sws_scale(scale,in,stride,0,ch,out,pitch);
        sws_freeContext(scale);
        if(height!=SIDE)return false;
        if(foreground){
            // swscale can turn a solid PNG alpha of 255 into 252..254
            // while downsampling. Keep opaque posts opaque at video seams.
            for(Color &c:result){
                unsigned a=c>>24;
                if(a>=250) c|=0xff000000;
                else if(a<=2) c=0;
            }
            // An opaque center crop of an otherwise transparent image also
            // blocks the animation. Check the actual 420x420 viewport.
            bool visible=false;
            for(int y=0;y<SIDE && !visible;y++)
                for(int x=(W-SIDE)/2;x<(W+SIDE)/2;x++)
                    if((result[y*W+x]>>24)<250){visible=true;break;}
            if(!visible)return false;
        }
        bg.swap(result);
        source=path;modified=st.st_mtim;size=st.st_size;
        return true;
    }
    void drawFront() const {
        for(int i=0;i<W*SIDE;i++) screen[i]=over(bg[i],screen[i]);
    }
    void composite(const vector<uint8_t> &mask) const {
        // Light contains the foreground plus the white contribution. Replace
        // that contribution directly; never divide by near-zero alpha.
        for(int y=0;y<SIDE;y++){
            int base=y*W+(W-SIDE)/2;
            for(int x=0;x<SIDE;x++){
                int m=mask[y*SIDE+x];
                if(!m)continue;
                Color &pixel=screen[base+x], wall=bg[base+x];
                if(m==255){pixel=wall;continue;}
                Color result=0;
                for(int shift=0;shift<24;shift+=8){
                    int v=(pixel>>shift)&255, b=(wall>>shift)&255;
                    result|=unsigned(clamp(v-((253-b)*m+127)/255,0,255))<<shift;
                }
                pixel=result;
            }
        }
    }
};
