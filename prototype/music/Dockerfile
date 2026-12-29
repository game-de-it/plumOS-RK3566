ARG BASE=plumos-rk3566-bubble-tools:ec81d42
FROM ${BASE}
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources && \
    apt-get update && apt-get install -y --no-install-recommends libgme-dev libopenmpt-dev && \
    rm -rf /var/lib/apt/lists/*
# Keep libav shared. Only audio and local files are needed on the SD.
RUN mkdir -p /tmp/av && cd /tmp/av && \
    curl -fsSL --retry 3 https://deb.debian.org/debian/pool/main/f/ffmpeg/ffmpeg_5.1.9.orig.tar.xz -o src.tar.xz && \
    echo 'd9b593bb2ba93d4b50f74177e0cdcd41747e708596367deed0c30348a71dd176  src.tar.xz' | sha256sum -c - && \
    tar xf src.tar.xz --strip-components=1 && \
    ./configure --prefix=/opt/music --enable-shared --disable-static --disable-debug --disable-doc \
      --disable-programs --disable-network --disable-autodetect --disable-avdevice --disable-avfilter \
      --disable-swscale --disable-postproc --disable-everything --enable-zlib --enable-libgme --enable-libopenmpt \
      --enable-protocol=file --enable-parsers --enable-demuxer=aac,ac3,aiff,amr,ape,asf,au,caf,dsf,dts,flac,iff,libgme,libopenmpt,matroska,mov,mp3,mpc,mpc8,ogg,oma,rm,tta,wav,wv,adx \
      --enable-decoder=aac,aac_latm,ac3,alac,amrnb,amrwb,ape,atrac3,atrac3p,atrac9,cook,dca,dsd_lsbf,dsd_msbf,dsd_lsbf_planar,dsd_msbf_planar,eac3,flac,mp1float,mp2float,mp3float,mpc7,mpc8,opus,ra_144,ra_288,tta,vorbis,wavpack,wmalossless,wmapro,wmav1,wmav2,wmavoice,'pcm_*','adpcm_*' && \
    make -j6 >/dev/null && make install >/dev/null && \
    cp COPYING.LGPLv2.1 /opt/music/ && cd / && rm -rf /tmp/av
ENV PKG_CONFIG_PATH=/opt/music/lib/pkgconfig LD_LIBRARY_PATH=/opt/music/lib
