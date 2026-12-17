#!/bin/sh
set -eu
work=$(mktemp -d)
cd "$work"
export PKG_CONFIG_PATH=/opt/ust/lib/pkgconfig LD_LIBRARY_PATH=/opt/ust/lib
export CPPFLAGS=-I/opt/ust/include LDFLAGS=-L/opt/ust/lib

build_release() {
    archive=$1
    checksum=$2
    shift 2
    curl -fsSL --retry 3 "https://lttng.org/files/$archive.tar.bz2" -o source.tar.bz2
    echo "$checksum  source.tar.bz2" | sha256sum -c -
    tar -xjf source.tar.bz2
    (
        cd "${archive#*/}"
        ./configure --prefix=/opt/ust --libdir=/opt/ust/lib --disable-static "$@"
        make -j2
        make install
    )
}

build_release urcu/userspace-rcu-0.15.5 b2f787a8a83512c32599e71cdabcc5131464947b82014896bd11413b2d782de1
build_release lttng-ust/lttng-ust-2.15.1 37c9b58ea7aa7bc47d6630b52ba1a48ebce095b9a196eab4ddd273d78301792d --disable-numa
pkg-config --exact-version=2.15.1 lttng-ust
mkdir /opt/runtime
cp -a /opt/ust/lib/*.so.* /opt/runtime/
cd /
rm -rf "$work"
