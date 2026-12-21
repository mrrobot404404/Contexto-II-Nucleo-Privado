#!/bin/sh
set -eu
cd "$(dirname "$0")"
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
javac -encoding UTF-8 -d "$out" app/src/main/java/mx/conde/freepad/Commands.java tests/CommandsTest.java
java -cp "$out" mx.conde.freepad.CommandsTest
