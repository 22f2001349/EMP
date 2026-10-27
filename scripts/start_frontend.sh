#!/bin/zsh
cd "$(dirname "$0")/../frontend"
export PATH="$(dirname "$0")/../.local-tools/node/bin:$PATH"
npm run dev
