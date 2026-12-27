#!/bin/bash
set -e
cd "$(dirname "$0")"
export CUTROOM_RUN=1
exec bash Start.command
