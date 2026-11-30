#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
{
  printf '%s\n' 'task=R14-T037'
  zsh --version
  python3 --version
  zsh -n plugins/nmap/nmap.plugin.zsh
  python3 work/R14-T037/check.py
} 2>&1 | tee work/R14-T037/evidence.txt
