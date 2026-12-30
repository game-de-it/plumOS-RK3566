// Test the same parser and 720x720 renderer as the RGB30 without taking DRM.
#define main muse_player_main
#include "native.cpp"
#undef main
#include <cassert>
int main() {
    View view;
    view.update(); // one complete frame from a file on stdin
    unsigned mask = view.arrows;
    assert(mask <= 3 && !view.swatches);
    view.draw();
    vector<Color> original(screen,screen+W*H);
    for(int phase:{0,800000}) {
        view.drawArrows(phase);
        for(int y=SIDE;y<H;y++) for(int x=0;x<W;x++) {
            int i=y*W+x;
            if(y>=498 || (x>=36 && x<W-36)) assert(screen[i]==original[i]);
            else {
                bool right=x>=W-36;
                int delta=(right?W-1-x:x)-9-abs(y-459);
                bool lit=(mask&(right?2:1)) && abs(y-459)<=14 && delta>=0 && delta<6;
                assert((screen[i]!=view.palette.panel)==lit);
                if(lit) assert((screen[i]==view.palette.focus)==(phase==0));
            }
        }
    }
    printf("arrows %u OK\n",mask);
}
