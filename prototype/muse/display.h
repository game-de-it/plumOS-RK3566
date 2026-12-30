// Logical dimensions and scanout for handheld displays.
// Match the panel orientations used by Music Player and System Update.
#pragma once
#include <strings.h>
#include <fstream>

struct Display {
    int width=0, height=0, rotation=0;
    vector<Color> frame;
    bool configure(int physicalWidth, int physicalHeight, const string &model) {
        rotation=0;
        if (physicalWidth<physicalHeight) {
            if (model=="Anbernic RG ARC" || model=="GameMT E5 Plus")
                rotation=90;
            else if (!strcasecmp(model.c_str(),"Powkiddy RGB10 Max 3") ||
                     !strcasecmp(model.c_str(),"Powkiddy RGB10MAX3"))
                rotation=270;
            else return false;
        }
        width=rotation ? physicalHeight : physicalWidth;
        height=rotation ? physicalWidth : physicalHeight;
        if (width<640 || height<480 || width>1920 || height>1080 ||
            width<height || width>height*2) return false;
        frame.resize(width*height);
        return true;
    }

    void scanout(Color *out, int pitch) const {
        if (!rotation) {
            for (int y=0;y<height;y++)
                memcpy(out+y*pitch,frame.data()+y*width,width*sizeof(Color));
            return;
        }
        // Tile the transpose so the CPU reads short runs and writes contiguous
        // pixels into the mapped framebuffer. Pitch includes any DRM padding.
        for (int col=0;col<height;col+=32) {
            for (int row=0;row<width;row++) {
                int x=rotation==90 ? row : width-1-row;
                Color *dst=out+row*pitch;
                for (int i=col;i<min(col+32,height);i++) {
                    int y=rotation==90 ? height-1-i : i;
                    dst[i]=frame[y*width+x];
                }
            }
        }
    }
};

// Both the avatar matte and custom overlays live on a fixed 720x420 stage.
// Scale the finished stage separately from the text, never the entire square UI.
// The final two surfaces are already in scanout RGB. Avoid converting
// them through swscale a second time. Sample at pixel centres, retaining
// the two horizontally filtered rows shared between output scanlines.
struct Scale {
    struct Tap { int lo, hi; unsigned weight; };
    struct Axis {
        int length=0;
        vector<Tap> taps;
        void prepare(int src,int dst) {
            if(length==src && int(taps.size())==dst) return;
            length=src;
            taps.resize(dst);
            for(int i=0;i<dst;i++) {
                int pos=clamp(((2*i+1)*src*128+dst/2)/dst-128,0,(src-1)*256);
                taps[i]={pos/256,min(pos/256+1,src-1),unsigned(pos%256)};
            }
        }
    } x,y;
    vector<Color> rows[2];

    // XRGB8888: red and blue occupy independent 16-bit lanes.
    static Color blend(Color a,Color b,unsigned n) {
        constexpr unsigned rb=0x00ff00ff, g=0x0000ff00;
        return (((((a&rb)*(256-n)+(b&rb)*n)+0x00800080)>>8)&rb)
             | (((((a&g)*(256-n)+(b&g)*n)+0x00008000)>>8)&g);
    }

    bool blit(const Color *source,int sw,int sh,Color *target,int dw,int dh,int stride) {
        if(sw==dw && sh==dh) {
            for(int j=0;j<dh;j++)
                copy_n(source+j*W,sw,target+j*stride);
            return true;
        }
        x.prepare(sw,dw);
        y.prepare(sh,dh);
        for(auto &row:rows) row.resize(dw);
        int loaded[2]={-1,-1};
        auto filter=[&](int j) {
            int slot=j&1;
            Color *row=rows[slot].data();
            if(loaded[slot]!=j) {
                const Color *line=source+j*W;
                for(int i=0;i<dw;i++) {
                    auto t=x.taps[i];
                    row[i]=blend(line[t.lo],line[t.hi],t.weight);
                }
                loaded[slot]=j;
            }
            return row;
        };
        for(auto tap:y.taps) {
            const Color *a=filter(tap.lo), *b=filter(tap.hi);
            for(int i=0;i<dw;i++) target[i]=blend(a[i],b[i],tap.weight);
            target+=stride;
        }
        return true;
    }
};

struct Layout {
    struct Box { int x,y,w,h; };
    Box art{}, menu{};
    int sourceWidth=W, menuHeight=H-SIDE;
    bool split=false;
    Scale picture, controls;
    uint64_t menuSerial=UINT64_MAX;
    int menuOffset=0, menuMinute=-1;

    void arrange(int w, int h) {
        menuSerial=UINT64_MAX;
        split=w*2>=h*3;
        if(split) {
            int column=(w*7/16)&~1;
            // Preserve the full 420x420 movie plus the foreground seams.
            sourceWidth=464;
            int size=column-((h/20)&~1);
            int high=(size*SIDE/sourceWidth)&~1;
            art={(column-size)/2,(h-high)/2,size,high};
            menu={column,0,w-column,h};
            menuHeight=(W*h+menu.w/2)/menu.w;
        } else {
            sourceWidth=W;
            menuHeight=w==h ? H-SIDE : 270;
            int high=(w*menuHeight+W/2)/W;
            int size=min(w,((h-high)*W/SIDE)&~1);
            if (size==w) high=h-w*SIDE/W;
            menu={0,h-high,w,high};
            art={(w-size)/2,0,size,h-high};
        }
    }
};
