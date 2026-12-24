#!/usr/bin/env bash
# Install just the pinned Blood compiler locally. No SDK, GCC or system changes.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $(uname -sm) != "Linux x86_64" ]]; then
    echo 'Automatic setup supports Linux x86-64 only.' >&2
    exit 1
fi
mkdir -p .tools
cd .tools
name=blood-0.0.21-linux-x86_64.tar.gz
digest=d04da5052614a835d88a8b8f8e6a49d1a0351bdb8d20b0428f71d397247ab53c
if [[ ! -f $name ]]; then
    gh release download v0.0.21 -R anomalyco/blood -p "$name"
fi
echo "$digest  $name" | sha256sum -c -
tar -xzf "$name"
./blood --version
