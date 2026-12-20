#!/usr/bin/env bash
# Build the React frontend into frontend/dist, which FastAPI serves.
set -euo pipefail
cd "$(dirname "$0")/frontend"
npm ci
npm run build
