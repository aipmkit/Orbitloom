#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
for dep in npm cargo; do
  command -v "$dep" >/dev/null || { echo "缺少 $dep，请先按 README 安装工具。"; exit 1; }
done
if [ ! -f node_modules/.package-lock.json ] || ! cmp -s package-lock.json target/orbitloom-npm.lock; then
  npm ci --no-fund --no-audit
  mkdir -p target
  cp package-lock.json target/orbitloom-npm.lock
fi
npm run build
cargo build --release --locked
echo "打开 http://127.0.0.1:${PORT:-18862}/fusion?page=0  ·  按 Ctrl+C 停止"
exec ./target/release/zhixu
