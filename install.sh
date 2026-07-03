#!/bin/bash
#
# ccskill-omniflash - Installer
#
# clone → cd → ./install.sh だけで、どのプロジェクトからでも
# 人間にも AI (Claude Code) にも使える状態にする。
#
#   1. python3 (>= 3.10) チェック（Apple Silicon ではネイティブ arm64 を優先）
#   2. venv 構築 + 依存インストール(冪等)
#   3. ~/.local/bin/ccskill-omniflash symlink 配備(PATH コマンド化)
#   4. ~/.claude/skills/ccskill-omniflash symlink 登録(ユーザレベルスキル)
#   5. GEMINI_API_KEY 設定有無の診断表示(秘密の中身は読まない)
#
# Usage: ./install.sh
#
# 環境変数:
#   CCSKILL_OMNIFLASH_INSTALL_SKIP_DEPS=1  pip install をスキップ(テスト用)
#   CCSKILL_OMNIFLASH_PYTHON=/path/to/python3  使用する Python を明示指定
#

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# 自身の位置から repo ディレクトリを解決(symlink 経由でも辿る)
SCRIPT_PATH="$0"
while [ -L "$SCRIPT_PATH" ]; do
    LINK_TARGET=$(readlink "$SCRIPT_PATH")
    case "$LINK_TARGET" in
        /*) SCRIPT_PATH="$LINK_TARGET" ;;
        *)  SCRIPT_PATH="$(dirname "$SCRIPT_PATH")/$LINK_TARGET" ;;
    esac
done
REPO_DIR="$(cd "$(dirname "$SCRIPT_PATH")" && pwd)"

echo "================================================"
echo "  ccskill-omniflash - Installer"
echo "================================================"
echo ""
echo "Master: $REPO_DIR"
echo ""

# ========================================
# 1. python3 チェック (>= 3.10)
# ========================================

echo "Step 1: Checking prerequisites..."

_py_ok() {
    "$1" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null
}

# Apple Silicon で Rosetta(x86_64) の Python を使うと、ネイティブ wheel が無い
# 依存パッケージ(cryptography 等)のソースビルドに失敗することがある。
# uname と Python の machine が一致するものを「ネイティブ」とみなす。
HOST_ARCH="$(uname -m)"
_py_native() {
    PY_ARCH="$("$1" -c 'import platform; print(platform.machine())' 2>/dev/null)"
    [ "$PY_ARCH" = "$HOST_ARCH" ]
}

VENV_PYTHON="$REPO_DIR/venv/bin/python"

PYTHON_BIN=""
if [ -n "${CCSKILL_OMNIFLASH_PYTHON:-}" ]; then
    if _py_ok "$CCSKILL_OMNIFLASH_PYTHON"; then
        PYTHON_BIN="$CCSKILL_OMNIFLASH_PYTHON"
    else
        echo -e "${RED}Error: CCSKILL_OMNIFLASH_PYTHON is not a Python >= 3.10: $CCSKILL_OMNIFLASH_PYTHON${NC}"
        exit 1
    fi
elif [ -x "$VENV_PYTHON" ] && _py_ok "$VENV_PYTHON"; then
    # 既存 venv が有効ならそれを使う(システム Python は不問)
    PYTHON_BIN="$VENV_PYTHON"
else
    CANDIDATES="python3.14 python3.13 python3.12 python3.11 python3.10 python3"

    # 1st pass: ネイティブアーキテクチャの Python を優先
    for cand in $CANDIDATES; do
        if command -v "$cand" &> /dev/null && _py_ok "$cand" && _py_native "$cand"; then
            PYTHON_BIN="$cand"
            break
        fi
    done

    # 2nd pass: pyenv / miniconda / miniforge / Homebrew の定番配置からネイティブを探す
    if [ -z "$PYTHON_BIN" ]; then
        for cand in "$HOME"/.pyenv/versions/*/bin/python3 /opt/homebrew/bin/python3; do
            if [ -x "$cand" ] && _py_ok "$cand" && _py_native "$cand"; then
                PYTHON_BIN="$cand"
                break
            fi
        done
    fi

    # 3rd pass: アーキテクチャ不一致でも 3.10+ なら警告付きで採用
    if [ -z "$PYTHON_BIN" ]; then
        for cand in $CANDIDATES; do
            if command -v "$cand" &> /dev/null && _py_ok "$cand"; then
                PYTHON_BIN="$cand"
                echo -e "${YELLOW}Warning: $cand is not a native $HOST_ARCH build. Native-wheel"
                echo -e "dependencies may fail to install. If so, install a native Python and"
                echo -e "re-run with: CCSKILL_OMNIFLASH_PYTHON=/path/to/python3 ./install.sh${NC}"
                break
            fi
        done
    fi
fi

if [ -z "$PYTHON_BIN" ]; then
    echo -e "${RED}Error: Python 3.10+ is required but was not found${NC}"
    echo "Install it first (e.g. brew install python@3.13): https://www.python.org/"
    exit 1
fi

echo -e "${GREEN}✓ Python found: $PYTHON_BIN ($("$PYTHON_BIN" -c 'import sys, platform; print(".".join(map(str, sys.version_info[:3])), platform.machine())'))${NC}"
echo ""

# ========================================
# 2. venv 構築 + 依存インストール(冪等)
# ========================================

echo "Step 2: Setting up Python environment..."

if [ ! -x "$VENV_PYTHON" ]; then
    "$PYTHON_BIN" -m venv "$REPO_DIR/venv"
    echo -e "${GREEN}✓ venv created${NC}"
else
    echo -e "${GREEN}✓ venv already exists${NC}"
fi

if [ "${CCSKILL_OMNIFLASH_INSTALL_SKIP_DEPS:-}" = "1" ]; then
    echo -e "${YELLOW}(dependencies skipped: CCSKILL_OMNIFLASH_INSTALL_SKIP_DEPS=1)${NC}"
else
    "$VENV_PYTHON" -m pip install --quiet --disable-pip-version-check --upgrade pip
    "$VENV_PYTHON" -m pip install --quiet --disable-pip-version-check -r "$REPO_DIR/requirements.txt"
    echo -e "${GREEN}✓ Dependencies installed${NC}"
fi
echo ""

# ========================================
# 3. ~/.local/bin への symlink 配備
# ========================================

echo "Step 3: Installing 'ccskill-omniflash' command..."

BIN_DIR="$HOME/.local/bin"
BIN_LINK="$BIN_DIR/ccskill-omniflash"
DISPATCHER="$REPO_DIR/ccskill-omniflash"

mkdir -p "$BIN_DIR"

if [ -L "$BIN_LINK" ] || [ ! -e "$BIN_LINK" ]; then
    ln -sf "$DISPATCHER" "$BIN_LINK"
    echo -e "${GREEN}✓ Command installed: $BIN_LINK${NC}"
else
    echo -e "${RED}Error: $BIN_LINK exists and is not a symlink${NC}"
    echo "Remove it manually and re-run ./install.sh"
    exit 1
fi

# PATH チェック
if echo "$PATH" | tr ':' '\n' | grep -qx "$BIN_DIR"; then
    echo -e "${GREEN}✓ $BIN_DIR is in PATH${NC}"
else
    echo ""
    echo -e "${YELLOW}$BIN_DIR is not in your PATH.${NC}"
    SHELL_NAME=$(basename "${SHELL:-sh}")
    case "$SHELL_NAME" in
        zsh)  RC_FILE="~/.zshrc" ;;
        bash) RC_FILE="~/.bashrc" ;;
        *)    RC_FILE="your shell config" ;;
    esac
    echo "Add this to $RC_FILE and reload your shell:"
    echo ""
    echo -e "  ${BLUE}export PATH=\"\$HOME/.local/bin:\$PATH\"${NC}"
fi
echo ""

# ========================================
# 4. ユーザレベルスキル登録 (~/.claude/skills)
# ========================================

echo "Step 4: Registering user-level skill for Claude Code..."

SKILL_SRC="$REPO_DIR/.claude/skills/ccskill-omniflash"
SKILL_PARENT="$HOME/.claude/skills"
SKILL_LINK="$SKILL_PARENT/ccskill-omniflash"

if [ ! -f "$SKILL_SRC/SKILL.md" ]; then
    echo -e "${RED}Error: skill source not found: $SKILL_SRC${NC}"
    exit 1
fi

mkdir -p "$SKILL_PARENT"

if [ -L "$SKILL_LINK" ]; then
    /bin/rm -f "$SKILL_LINK"
elif [ -d "$SKILL_LINK" ]; then
    if [ -f "$SKILL_LINK/SKILL.md" ]; then
        # 過去の手動コピーとみなして symlink に置換
        /bin/rm -rf "$SKILL_LINK"
    else
        echo -e "${RED}Error: $SKILL_LINK exists but does not look like ccskill-omniflash (no SKILL.md).${NC}"
        echo "Remove it manually and re-run ./install.sh"
        exit 1
    fi
elif [ -e "$SKILL_LINK" ]; then
    echo -e "${RED}Error: $SKILL_LINK exists and is not a directory/symlink.${NC}"
    echo "Remove it manually and re-run ./install.sh"
    exit 1
fi

ln -s "$SKILL_SRC" "$SKILL_LINK"

if [ ! -f "$SKILL_LINK/SKILL.md" ]; then
    /bin/rm -f "$SKILL_LINK"
    echo -e "${RED}Error: symlink could not be resolved on this filesystem.${NC}"
    exit 1
fi

echo -e "${GREEN}✓ User skill registered: $SKILL_LINK${NC}"
echo "  -> $SKILL_SRC"
echo "  (available in every Claude Code project; auto-updates via git pull)"
echo ""

# ========================================
# 5. APIキー設定の診断(presence ベース。秘密ファイルの中身は読まない)
# ========================================

echo "Step 5: Checking Gemini API key (presence-based; secrets not read)..."

API_OK=false
if [ -n "${GEMINI_API_KEY:-}" ]; then
    API_OK=true
    echo -e "${GREEN}✓ GEMINI_API_KEY is set in environment${NC}"
elif [ -f "$REPO_DIR/.env" ]; then
    API_OK=true
    echo -e "${GREEN}✓ .env present (contents not inspected)${NC}"
fi

if [ "$API_OK" != true ]; then
    echo -e "${YELLOW}- Gemini API key not configured yet${NC}"
    echo ""
    echo "  Get an API key at https://aistudio.google.com/apikey then:"
    echo ""
    echo -e "  ${BLUE}echo 'GEMINI_API_KEY=your-api-key' > $REPO_DIR/.env${NC}"
fi
echo ""

# ========================================
# 完了
# ========================================

echo "================================================"
echo -e "${GREEN}  Installation Complete!${NC}"
echo "================================================"
echo ""
echo "Try it from any directory (mind the cost: ~\$1 per 10-second video):"
echo ""
echo -e "  ${BLUE}ccskill-omniflash generate \"a red paper crane unfolding on a desk, no dialogue\"${NC}"
echo ""
echo "Browse everything you have generated:"
echo ""
echo -e "  ${BLUE}ccskill-omniflash browse${NC}"
echo ""
echo "Or in any Claude Code project, just ask:"
echo ""
echo "  \"Generate a video of ... with Omni Flash\""
echo ""
echo "To update later:  cd $REPO_DIR && git pull"
echo "To uninstall:     ccskill-omniflash uninstall"
echo ""
