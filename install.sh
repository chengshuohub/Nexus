#!/usr/bin/env bash
# Nexus one-line installer:
#   curl -fsSL https://raw.githubusercontent.com/chengshuohub/Nexus/main/install.sh | bash
# Options (env): NEXUS_DIR=~/nexus NEXUS_PORT=8000 NEXUS_SYSTEMD=1
set -euo pipefail

REPO_URL="https://github.com/chengshuohub/Nexus.git"
INSTALL_DIR="${NEXUS_DIR:-$HOME/nexus}"
PORT="${NEXUS_PORT:-8000}"

say() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m错误：\033[0m %s\n' "$*" >&2; exit 1; }

command -v python3 >/dev/null 2>&1 || die "未找到 python3，请先安装 Python 3.10+（如 apt install python3 python3-venv / brew install python3）"
PY_VER="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' \
  || die "Python 版本太旧（$PY_VER），需要 3.10+"
say "Python $PY_VER 就绪"

if [ -d "$INSTALL_DIR/.git" ]; then
  say "更新已有安装：$INSTALL_DIR"
  git -C "$INSTALL_DIR" pull --ff-only
elif [ -e "$INSTALL_DIR" ] && [ -n "$(ls -A "$INSTALL_DIR" 2>/dev/null)" ]; then
  die "$INSTALL_DIR 已存在且非空，请换目录：NEXUS_DIR=~/nexus2 bash install.sh"
else
  command -v git >/dev/null 2>&1 || die "未找到 git，请先安装 git"
  say "克隆 Nexus 到 $INSTALL_DIR"
  git clone --depth 1 "$REPO_URL" "$INSTALL_DIR"
fi

cd "$INSTALL_DIR"
if [ ! -x .venv/bin/python ]; then
  say "创建虚拟环境"
  python3 -m venv .venv || die "创建 venv 失败，Debian/Ubuntu 请先 apt install python3-venv"
fi
say "安装依赖"
.venv/bin/pip install --quiet --upgrade pip
.venv/bin/pip install --quiet -r requirements.txt
mkdir -p data

HOST_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"
[ -n "$HOST_IP" ] || HOST_IP="127.0.0.1"

if [ "${NEXUS_SYSTEMD:-0}" = "1" ] && command -v systemctl >/dev/null 2>&1; then
  SERVICE_FILE="/etc/systemd/system/nexus.service"
  say "生成 systemd 服务：$SERVICE_FILE"
  SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"
  $SUDO tee "$SERVICE_FILE" >/dev/null <<EOF
[Unit]
Description=Nexus server monitoring panel
After=network.target

[Service]
Type=simple
WorkingDirectory=$INSTALL_DIR
ExecStart=$INSTALL_DIR/.venv/bin/uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
  $SUDO systemctl daemon-reload
  $SUDO systemctl enable --now nexus
  say "已通过 systemd 启动（systemctl status nexus 查看状态）"
else
  if [ -f nexus.pid ] && kill -0 "$(cat nexus.pid)" 2>/dev/null; then
    say "停止旧进程 $(cat nexus.pid)"
    kill "$(cat nexus.pid)" || true
    sleep 2
  fi
  say "后台启动 Nexus（日志：$INSTALL_DIR/nexus.log）"
  nohup .venv/bin/uvicorn backend.app.main:app --host 0.0.0.0 --port "$PORT" \
    > nexus.log 2>&1 &
  echo $! > nexus.pid
fi

for _ in 1 2 3 4 5 6 7 8 9 10; do
  if python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:$PORT/health', timeout=2)" 2>/dev/null; then
    break
  fi
  sleep 1
done

say "安装完成 🎉"
echo "  本机访问：http://127.0.0.1:$PORT"
echo "  局域网/公网：http://$HOST_IP:$PORT"
echo "  首次打开进入部署向导，选择 SQLite 或 MySQL 后创建管理员账号。"
echo "  安装目录：$INSTALL_DIR"
