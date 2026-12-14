Name:           cmi-ffmpeg
Version:        8.1.3
Release:        4%{?dist}
Summary:        FFmpeg with Qualcomm Iris V4L2 support for cmi
%if 0%{?fedora}
License:        GPL-3.0-or-later AND BSD-2-Clause-Patent AND BSD-3-Clause
%else
License:        GPL-3.0-or-later
%endif
URL:            https://ffmpeg.org/
Source0:        https://ffmpeg.org/releases/ffmpeg-%{version}.tar.xz
%if 0%{?fedora}
%global vmaf_version 3.2.1
%global _lto_cflags %{nil}
Source1:        https://github.com/Netflix/vmaf/archive/refs/tags/v%{vmaf_version}.tar.gz
BuildRequires:  /usr/bin/xxd
BuildRequires:  bzip2-devel
BuildRequires:  gsm-devel
BuildRequires:  lame-devel
BuildRequires:  meson
BuildRequires:  ninja-build
BuildRequires:  openssl-devel
BuildRequires:  xvidcore-devel
Provides:       bundled(libvmaf) = %{vmaf_version}
%else
BuildRequires:  libbz2-devel
BuildRequires:  libgsm-devel
BuildRequires:  libopenssl-3-devel
BuildRequires:  libxvidcore-devel
BuildRequires:  pkgconfig(libmp3lame) >= 3.98.3
BuildRequires:  pkgconfig(libvmaf) >= 2.0.0
%endif
Patch0:         ffmpeg-v4l2-nv12.patch
Patch1:         ffmpeg-iris-mux.patch
Patch2:         0001-avcodec-liboapvenc-fix-build-with-openapv-1.1.patch
Patch3:         ffmpeg-codec-choice.diff
ExclusiveArch:  aarch64
BuildRequires:  gcc
BuildRequires:  gcc-c++
BuildRequires:  glslang-devel
BuildRequires:  ladspa-devel
BuildRequires:  make
BuildRequires:  perl(Pod::Man)
BuildRequires:  pkgconfig
BuildRequires:  pkgconfig(SvtAv1Enc) >= 0.9.0
BuildRequires:  pkgconfig(alsa)
BuildRequires:  pkgconfig(aom) >= 1.0.0
BuildRequires:  pkgconfig(codec2)
BuildRequires:  pkgconfig(dav1d) >= 0.5.0
BuildRequires:  pkgconfig(ffnvcodec) >= 8.1.24.15
BuildRequires:  pkgconfig(fontconfig) >= 2.4.2
BuildRequires:  pkgconfig(freetype2)
BuildRequires:  pkgconfig(fribidi) >= 0.19.0
BuildRequires:  pkgconfig(harfbuzz)
BuildRequires:  pkgconfig(jack)
BuildRequires:  pkgconfig(libass) >= 0.11.0
BuildRequires:  pkgconfig(libavc1394)
BuildRequires:  pkgconfig(libbluray)
BuildRequires:  pkgconfig(libbs2b)
BuildRequires:  pkgconfig(libcdio)
BuildRequires:  pkgconfig(libcdio_paranoia)
BuildRequires:  pkgconfig(libdc1394-2)
BuildRequires:  pkgconfig(libdrm)
BuildRequires:  pkgconfig(libgme)
BuildRequires:  pkgconfig(libiec61883)
BuildRequires:  pkgconfig(libjxl) >= 0.7.0
BuildRequires:  pkgconfig(libjxl_threads) >= 0.7.0
BuildRequires:  pkgconfig(liblzma)
BuildRequires:  pkgconfig(libmysofa)
BuildRequires:  pkgconfig(libopenjp2) >= 2.1.0
BuildRequires:  pkgconfig(libopenmpt) >= 0.2.6557
BuildRequires:  pkgconfig(libplacebo) >= 6.292.0
BuildRequires:  pkgconfig(libpng)
BuildRequires:  pkgconfig(libpulse)
BuildRequires:  pkgconfig(libraw1394)
BuildRequires:  pkgconfig(librist) >= 0.2.7
BuildRequires:  pkgconfig(libssh) >= 0.6.0
BuildRequires:  pkgconfig(libva) >= 0.35.0
BuildRequires:  pkgconfig(libva-drm)
BuildRequires:  pkgconfig(libva-x11)
BuildRequires:  pkgconfig(libwebp) >= 0.4
BuildRequires:  pkgconfig(libwebpmux) >= 0.4.0
BuildRequires:  pkgconfig(libxml-2.0)
BuildRequires:  pkgconfig(libzmq) >= 4.2.1
BuildRequires:  pkgconfig(lilv-0)
BuildRequires:  pkgconfig(oapv)
BuildRequires:  pkgconfig(ogg)
BuildRequires:  pkgconfig(opencore-amrnb)
BuildRequires:  pkgconfig(openh264)
BuildRequires:  pkgconfig(openssl) >= 3
BuildRequires:  pkgconfig(opus)
BuildRequires:  pkgconfig(rav1e) >= 0.5.0
BuildRequires:  pkgconfig(rubberband) >= 1.8.1
BuildRequires:  pkgconfig(sdl2) >= 2.0.1
BuildRequires:  pkgconfig(shaderc) >= 2019.1
BuildRequires:  pkgconfig(soxr)
BuildRequires:  pkgconfig(speex)
BuildRequires:  pkgconfig(srt) >= 1.3.0
BuildRequires:  pkgconfig(theora) >= 1.1
BuildRequires:  pkgconfig(twolame) >= 0.3.10
BuildRequires:  pkgconfig(vdpau)
BuildRequires:  pkgconfig(vidstab) >= 0.98
BuildRequires:  pkgconfig(vo-amrwbenc)
BuildRequires:  pkgconfig(vorbis)
BuildRequires:  pkgconfig(vpx) >= 1.4.0
BuildRequires:  pkgconfig(vulkan) >= 1.3.255
BuildRequires:  pkgconfig(x11)
BuildRequires:  pkgconfig(xcb)
BuildRequires:  pkgconfig(xcb-shape)
BuildRequires:  pkgconfig(xcb-shm)
BuildRequires:  pkgconfig(xcb-xfixes)
BuildRequires:  pkgconfig(xext)
BuildRequires:  pkgconfig(zimg) >= 2.7.0
BuildRequires:  pkgconfig(zlib)
BuildRequires:  pkgconfig(zvbi-0.2) >= 0.2.28
BuildRequires:  texinfo
Provides:       ffmpeg = %{version}
Provides:       ffmpeg-tools = %{version}
%if 0%{?fedora}
Conflicts:      ffmpeg-free
%else
Obsoletes:      ffmpeg-8 < 9
Conflicts:      ffmpeg-8
%endif

%description
FFmpeg, ffprobe and ffplay with common media formats, TLS and V4L2
hardware encoding and decoding. The FFmpeg libraries use a separate
name so applications linked to openSUSE libraries keep their own ABI.

%prep
%setup -q -n ffmpeg-%{version} %{?fedora:-a 1}
%patch -P 0 -p1
%patch -P 1 -p1
%patch -P 2 -p1
%patch -P 3 -p1

%build
%if 0%{?fedora}
meson setup vmaf-build vmaf-%{vmaf_version}/libvmaf \
    --prefix="$PWD/vmaf-stage" --libdir=lib --buildtype=release --default-library=static \
    -Denable_tests=false -Denable_docs=false -Denable_tools=false \
    -Dbuilt_in_models=true -Denable_float=true -Db_staticpic=true
meson compile -C vmaf-build %{?_smp_mflags}
meson install -C vmaf-build
export PKG_CONFIG_PATH="$PWD/vmaf-stage/lib/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
%endif
./configure --prefix=%{_prefix} --libdir=%{_libdir} \
    --build-suffix=-cmi \
    --enable-shared --disable-static --disable-debug --disable-htmlpages --enable-manpages \
    --enable-alsa --enable-sdl2 --enable-v4l2-m2m --enable-encoder=sonic,sonic_ls \
    --enable-gpl --enable-version3 --enable-openssl --enable-ladspa \
    --enable-libshaderc --enable-vulkan --enable-libplacebo --enable-libaom \
    --enable-libass --enable-libbluray --enable-libbs2b --enable-libcdio \
    --enable-libcodec2 --enable-libdav1d --enable-libdc1394 --enable-libdrm \
    --enable-libfontconfig --enable-libfreetype --enable-libfribidi --enable-libgsm \
    --enable-libharfbuzz --enable-libiec61883 --enable-libjack --enable-libjxl \
    --enable-librist --enable-libmp3lame --enable-libmysofa --enable-liboapv \
    --enable-libopenjpeg --enable-libopenmpt --enable-libopenh264 --enable-libopus \
    --enable-libpulse --enable-librav1e --enable-librubberband --enable-libsvtav1 \
    --enable-libsoxr --enable-libspeex --enable-libssh --enable-libsrt \
    --enable-libtheora --enable-libtwolame --enable-libvidstab --enable-libvmaf \
    --enable-libvorbis --enable-libvpx --enable-libwebp --enable-libxml2 \
    --enable-libzimg --enable-libzmq --enable-libzvbi --enable-lv2 \
    --enable-vaapi --enable-vdpau --enable-libopencore-amrnb --enable-libopencore-amrwb \
    --enable-libvo-amrwbenc --enable-libxvid \
    %{?fedora:--extra-libs="-lstdc++ -lm"} \
    --extra-cflags="%{optflags}"
%make_build ffmpeg ffprobe ffplay
%global cmi_tools aviocat cws2fws ffescape ffeval ffhash fourcc2pixfmt graph2dot ismindex pktdumper probetest qt-faststart seek_print sidxindex trasher
%make_build TOOLS-yes="%{cmi_tools}" ELIBS='$(FF_EXTRALIBS)' $(printf 'tools/%%s ' %{cmi_tools})

%install
make DESTDIR=%{buildroot} install-progs install-man install-data
mv %{buildroot}%{_bindir}/ffmpeg %{buildroot}%{_bindir}/cmi-ffmpeg
ln -s cmi-ffmpeg %{buildroot}%{_bindir}/ffmpeg
for tool in %{cmi_tools}; do
    install -m 0755 tools/$tool %{buildroot}%{_bindir}/$tool
done

%files
%license COPYING.GPLv3 LICENSE.md
%if 0%{?fedora}
%license vmaf-%{vmaf_version}/LICENSE
%endif
%doc CREDITS Changelog README.md
%{_bindir}/*
%{_datadir}/ffmpeg/
%{_mandir}/man1/*.1*
%exclude %{_mandir}/man3/*.3*
%{_libdir}/lib*-cmi.so*
