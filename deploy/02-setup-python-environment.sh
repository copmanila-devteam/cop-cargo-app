#!/bin/bash
# ============================================================
# 02-setup-python-environment.sh
# Set up Python virtual environment and install Python dependencies
# Run as the application user (not root)
# ============================================================

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Configuration
APP_USER="${APP_USER:-cargo}"
APP_DIR="${APP_DIR:-/opt/cop-cargo-app}"
VENV_DIR="${VENV_DIR:-$APP_DIR/venv}"
PYTHON_VERSION="${PYTHON_VERSION:-python3.11}"
REQUIREMENTS_FILE="${REQUIREMENTS_FILE:-$APP_DIR/requirements-final.txt}"

log_info "Setting up Python environment for COP CarGO app..."
log_info "App user: $APP_USER"
log_info "App directory: $APP_DIR"
log_info "Virtual environment: $VENV_DIR"
log_info "Python version: $PYTHON_VERSION"

# Check if running as the correct user
CURRENT_USER=$(whoami)
if [[ "$CURRENT_USER" == "root" ]]; then
    log_warn "Running as root. Switching to $APP_USER..."
    if id "$APP_USER" &>/dev/null; then
        exec sudo -u "$APP_USER" "$0" "$@"
    else
        log_error "User $APP_USER does not exist. Create it first or run as a non-root user."
        exit 1
    fi
fi

# Create application directory if it doesn't exist
if [[ ! -d "$APP_DIR" ]]; then
    log_info "Creating application directory: $APP_DIR"
    mkdir -p "$APP_DIR"
fi

# Create virtual environment
if [[ ! -d "$VENV_DIR" ]]; then
    log_info "Creating virtual environment at $VENV_DIR..."
    $PYTHON_VERSION -m venv "$VENV_DIR"
else
    log_warn "Virtual environment already exists at $VENV_DIR"
fi

# Activate virtual environment
log_info "Activating virtual environment..."
source "$VENV_DIR/bin/activate"

# Upgrade pip, setuptools, and wheel
log_info "Upgrading pip, setuptools, and wheel..."
pip install --upgrade pip setuptools wheel

# Install Python dependencies
if [[ -f "$REQUIREMENTS_FILE" ]]; then
    log_info "Installing Python dependencies from $REQUIREMENTS_FILE..."
    pip install -r "$REQUIREMENTS_FILE"
else
    log_error "Requirements file not found at $REQUIREMENTS_FILE"
    log_error "Please ensure the application code is deployed first."
    exit 1
fi

# Verify critical packages
log_info "Verifying critical package installations..."
CRITICAL_PACKAGES=("Django" "gunicorn" "psycopg2-binary" "pymongo" "pillow" "djangorestframework")
for package in "${CRITICAL_PACKAGES[@]}"; do
    if pip show "$package" &>/dev/null; then
        VERSION=$(pip show "$package" | grep Version | cut -d' ' -f2)
        log_info "  ✓ $package $VERSION"
    else
        log_warn "  ✗ $package not found"
    fi
done

# Create requirements freeze for reproducibility
log_info "Creating requirements freeze..."
pip freeze > "$APP_DIR/requirements-freeze.txt"

log_info "Python environment setup completed successfully!"
log_info "Virtual environment: $VENV_DIR"
log_info "To activate manually: source $VENV_DIR/bin/activate"