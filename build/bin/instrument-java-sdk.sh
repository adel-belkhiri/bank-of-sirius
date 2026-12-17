#!/bin/bash
# Use the checked-in SDK sources, never the user's Maven cache. Keep Maven's
# application JAR intact and replace SdkSpan only in the copy used by Docker.
set -euo pipefail
root=$(pwd)
sdk=opentelemetry-sdk-trace
version=1.22.0
sources="$root/repo/io/opentelemetry/$sdk/$version/$sdk-$version-sources.jar"
class=io/opentelemetry/sdk/trace/SdkSpan
lib=BOOT-INF/lib/$sdk-$version.jar
if [[ -n ${JAVA_HOME:-} ]]; then
    PATH="$JAVA_HOME/bin:$PATH"
fi
for project in "$@"; do
    target="$root/src/$project/target"
    work=$(mktemp -d "$target/otel.XXXXXXXX")
    trap 'rm -rf "$work"' EXIT
    (
        cd "$work"
        jar xf "$sources" "$class.java"
        patch --batch --fuzz=0 -p1 < "$root/base-images/java/patch/lttng-instrumentation.patch"
        jar xf "$target/$project.jar" BOOT-INF/lib
        test -s "$lib" || { echo "Expected $lib in $project.jar" >&2; exit 1; }
        javac --release 8 -proc:none -cp 'BOOT-INF/lib/*' "$class.java"
        jar uf "$lib" "$class.class"
        cp "$target/$project.jar" "$project.jar"
        # Spring Boot requires nested libraries to use the STORED ZIP method.
        jar u0f "$project.jar" "$lib"
        mkdir -p "$target/lttng"
        mv "$project.jar" "$target/lttng/"
    )
    rm -rf "$work"
    trap - EXIT
done
