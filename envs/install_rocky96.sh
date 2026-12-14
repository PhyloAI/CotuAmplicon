#!/usr/bin/env bash
# CotuAmplicon — Rocky Linux 9.6 environment installation (user-level, no root)
# ----------------------------------------------------------------------------
# Thin, auditable wrapper around the EXACT documented procedure
# (docs/01_installation_rocky96.md): it adds no dependency, no channel, and no
# version not already declared in envs/*.yml. Check the printed steps before
# letting them run; re-run in a fresh shell if anything looks wrong.
#
# Usage:
#   bash envs/install_rocky96.sh [--with-optional] [--download-miniforge]
#                                [--force-platform] [--dry-run]
#
#   --with-optional       also install envs/cotu_amplicon_optional_rocky96.yml
#   --download-miniforge  download + checksum-verify + install Miniforge to
#                         $HOME/miniforge3 first (pinned version/hash from
#                         docs/01 §1; skipped guidance if conda already exists)
#   --force-platform      proceed on a non-Rocky-9.6/x86_64 host (unsupported;
#                         explicit opt-in for debugging only)
#   --dry-run             print every command instead of executing it
#
# Exit codes: 0 success · 1 refusal/failure (nothing partially changed beyond
# what conda itself created) · 2 usage error
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_NAME="cotu_amplicon_v1"
REQUIRED_YML="$REPO_ROOT/envs/cotu_amplicon_rocky96.yml"
OPTIONAL_YML="$REPO_ROOT/envs/cotu_amplicon_optional_rocky96.yml"
# Pinned installer facts — kept identical to docs/01_installation_rocky96.md §1:
MAMBA_VER="26.9.4-2"
MAMBA_SHA="bbaf16b3897da24c4be50315934ba74848f617b4495982841d6a0a60e0edbbdf"

WITH_OPTIONAL=0; DOWNLOAD_MINIFORGE=0; FORCE_PLATFORM=0; DRY_RUN=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-optional)     WITH_OPTIONAL=1; shift ;;
    --download-miniforge) DOWNLOAD_MINIFORGE=1; shift ;;
    --force-platform)    FORCE_PLATFORM=1; shift ;;
    --dry-run)           DRY_RUN=1; shift ;;
    -h|--help)           sed -n '2,20p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) echo "[ERROR] Unknown argument: $1 (see --help)"; exit 2 ;;
  esac
done

run() {
  if [[ "$DRY_RUN" -eq 1 ]]; then echo "[DRY-RUN] $*"; else echo "[CMD] $*"; "$@"; fi
}

# ---- 0. platform guard (docs/01 §0) ----------------------------------------
OS_NAME="$( { grep -m1 '^PRETTY_NAME=' /etc/os-release || echo "PRETTY_NAME=unknown"; } | cut -d'"' -f2 )"
ARCH="$(uname -m)"
if [[ "$FORCE_PLATFORM" -eq 0 ]]; then
  if [[ "$OS_NAME" != Rocky\ Linux\ 9.6* || "$ARCH" != x86_64 ]]; then
    echo "[ERROR] This installer targets Rocky Linux 9.6 x86_64 (the single V1 reference platform)."
    echo "        Detected: '$OS_NAME' / $ARCH"
    echo "        The documented install path (docs/01) is for that platform; other platforms"
    echo "        are explicit non-scope. Debug opt-in: --force-platform (unsupported)."
    exit 1
  fi
fi
echo "[INFO] Platform: $OS_NAME / $ARCH"

# ---- 1. Miniforge (docs/01 §1) ----------------------------------------------
if ! command -v conda >/dev/null 2>&1; then
  if [[ "$DOWNLOAD_MINIFORGE" -eq 1 ]]; then
    echo "[INFO] conda not found — installing pinned Miniforge $MAMBA_VER to \$HOME/miniforge3"
    run curl -LO "https://github.com/conda-forge/miniforge/releases/download/${MAMBA_VER}/Miniforge3-${MAMBA_VER}-Linux-x86_64.sh"
    run curl -LO "https://github.com/conda-forge/miniforge/releases/download/${MAMBA_VER}/Miniforge3-${MAMBA_VER}-Linux-x86_64.sh.sha256"
    if [[ "$DRY_RUN" -eq 0 ]]; then
      sha256sum -c "Miniforge3-${MAMBA_VER}-Linux-x86_64.sh.sha256"
      # independent cross-check against the hash transcribed in docs/01 §1:
      echo "${MAMBA_SHA}  Miniforge3-${MAMBA_VER}-Linux-x86_64.sh" | sha256sum -c -
    fi
    run bash "Miniforge3-${MAMBA_VER}-Linux-x86_64.sh" -b -p "$HOME/miniforge3"
    # shellcheck disable=SC1091
    source "$HOME/miniforge3/etc/profile.d/conda.sh"
  else
    echo "[ERROR] conda not found. Either install Miniforge per docs/01_installation_rocky96.md §1"
    echo "        (recommended — review the checksum steps there), or re-run with"
    echo "        --download-miniforge to perform exactly those pinned steps automatically."
    exit 1
  fi
fi
echo "[INFO] conda: $(command -v conda) ($(conda --version 2>/dev/null || echo version-unknown))"

# ---- 2. environment creation (docs/01 §3; channels pinned inside the yml) --
if conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
  echo "[ERROR] conda environment '$ENV_NAME' already exists — refusing to modify it."
  echo "        Inspect it with:  conda activate $ENV_NAME && bash envs/verify_versions.sh"
  echo "        Or remove it deliberately:  conda env remove -n $ENV_NAME   (human decision)"
  exit 1
fi
run conda create -y --strict-channel-priority -f "$REQUIRED_YML" -n "$ENV_NAME"

if [[ "$WITH_OPTIONAL" -eq 1 ]]; then
  run conda install -y --strict-channel-priority -n "$ENV_NAME" -f "$OPTIONAL_YML"
fi

# ---- 3. verification (docs/01 §4) -------------------------------------------
echo ""
echo "[INFO] Done. Verify now (same shell, environment activated):"
echo "         conda activate $ENV_NAME"
echo "         bash envs/verify_versions.sh      # exact versions against envs/DEPENDENCIES.md"
echo "         bash workflow/00_check_env.sh     # the pipeline's own gate"
echo "       Record the resolved set on the reference machine per the LOCK procedure"
echo "       (envs/cotu_amplicon_rocky96.LOCK-PROCEDURE.md)."
if [[ "$DRY_RUN" -eq 0 ]]; then
  if [[ "$(basename "${CONDA_DEFAULT_ENV:-none}")" == "$ENV_NAME" ]]; then
    bash "$REPO_ROOT/envs/verify_versions.sh" || true
    bash "$REPO_ROOT/workflow/00_check_env.sh" || true
  else
    echo "[INFO] (auto-verify skipped: current shell is not in '$ENV_NAME')"
  fi
fi
