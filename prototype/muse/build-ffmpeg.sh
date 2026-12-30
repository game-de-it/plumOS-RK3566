set -e
mkdir -p /tmp/av
cd /tmp/av
curl -fsSL --retry 3 https://deb.debian.org/debian/pool/main/f/ffmpeg/ffmpeg_5.1.9.orig.tar.xz -o src.tar.xz
echo 'd9b593bb2ba93d4b50f74177e0cdcd41747e708596367deed0c30348a71dd176  src.tar.xz' | sha256sum -c -
tar xf src.tar.xz --strip-components=1
./configure --prefix=/out/ff --enable-shared --disable-static --disable-debug --disable-doc --disable-programs --disable-network --disable-autodetect --disable-avdevice --disable-avfilter --disable-postproc --disable-everything --enable-zlib --enable-protocol=file --enable-parser=h264,mpegaudio --enable-demuxer=mov,mp3 --enable-decoder=h264,mp3float --enable-swscale
make -j6 >/dev/null;make install >/dev/null;echo built
