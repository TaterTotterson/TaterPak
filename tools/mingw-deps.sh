#!/bin/sh
# Build static Windows x64 dependencies from local Debian 12 source trees.
# Arguments are a source parent directory and an empty build directory.
set -eu
src=$(cd "$1" && pwd)
mkdir -p "$2"
build=$(cd "$2" && pwd)
toolchain=$(cd "$(dirname "$0")/../cmake" && pwd)/mingw-x64.cmake
export TATERPAK_MINGW_PREFIX="$build/prefix"
prefix=$TATERPAK_MINGW_PREFIX
mkdir -p "$prefix/include" "$prefix/lib" "$build/zlib"

build_library() {
    name=$1
    path=$2
    shift 2
    cmake -G Ninja -S "$path" -B "$build/$name" \
        -DCMAKE_TOOLCHAIN_FILE="$toolchain" -DCMAKE_INSTALL_PREFIX="$prefix" \
        -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF "$@"
    cmake --build "$build/$name" --parallel "${JOBS:-4}"
    cmake --install "$build/$name"
}

# Debian omits the win32 resources used by zlib's DLL target. Compile its
# static C sources directly, leaving the original source tree untouched.
(
    cd "$build/zlib"
    set -- "$src"/zlib-*/
    zlib=$1
    for file in adler32 compress crc32 deflate gzclose gzlib gzread gzwrite \
                infback inffast inflate inftrees trees uncompr zutil; do
        x86_64-w64-mingw32-gcc-posix -O2 -c "$zlib/$file.c" -o "$file.o"
    done
    x86_64-w64-mingw32-ar rcs "$prefix/lib/libz.a" ./*.o
    cp "$zlib/zlib.h" "$zlib/zconf.h" "$prefix/include/"
)
build_library ogg "$src"/libogg-*/ -DBUILD_TESTING=OFF -DINSTALL_DOCS=OFF
build_library flac "$src"/flac-*/ -DBUILD_CXXLIBS=OFF -DBUILD_PROGRAMS=OFF \
    -DBUILD_EXAMPLES=OFF -DBUILD_TESTING=OFF -DBUILD_DOCS=OFF -DINSTALL_MANPAGES=OFF \
    -DWITH_OGG=ON
build_library lz4 "$src"/lz4-*/build/cmake -DLZ4_BUILD_CLI=OFF -DLZ4_BUILD_LEGACY_LZ4C=OFF
build_library zstd "$src"/libzstd-*/build/cmake -DZSTD_BUILD_PROGRAMS=OFF \
    -DZSTD_BUILD_SHARED=OFF -DZSTD_BUILD_STATIC=ON -DZSTD_MULTITHREAD_SUPPORT=OFF
