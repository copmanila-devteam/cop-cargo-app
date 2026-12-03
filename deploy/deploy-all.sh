#!/bin/bash
# ============================================================
# deploy-all.sh
# Master deployment script for COP CarGO Django app on Debian 11
# Run as root or with sudo privileges
# ============================================================

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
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

log_step() {
    echo -e "${BLUE}[STEP]${NC} $1"
}

# Configuration (override with environment variables)
APP_USER="${APP_USER:-cargo}"
APP_DIR="${APP_DIR:-/opt/cop-cargo-app}"
REPO_URL="${REPO_URL:-https://github.com/your-org/cop-cargo-app.git}"
BRANCH="${BRANCH:-main}"
DOMAIN="${DOMAIN:-cop-cargo.com}"
EMAIL="${EMAIL:-admin@cop-cargo.com}"
DB_NAME="${DB_NAME:-cop_cargo_db}"
DB_USER="${DB_USER:-cargo_user}"
DB_PASSWORD="${DB_PASSWORD:-}"  # Empty = auto-generate
WORKERS="${WORKERS:-4}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Check if running as root
if [[ $EUID -ne 0 ]]; then
   log_error "This script must be run as root or with sudo"
   exit 1
fi

log_info "=========================================="
log_info "COP CarGO Full Deployment Script"
log_info "=========================================="
log_info "Target: Debian 11 (Bullseye)"
log_info "Domain: $DOMAIN"
log_info "App User: $APP_USER"
log_info "App Dir: $APP_DIR"
log_info "Repo: $REPO_URL ($BRANCH)"
log_info "Workers: $WORKERS"
log_info ""

# Confirm before proceeding
if [[ "${AUTO_YES:-false}" != "true" ]]; then
    log_warn "This script will install packages, configure services, and deploy the application."
    log_warn "Make sure you have:"
    log_warn "  1. A fresh Debian 11 server"
    log_warn "  2. Domain DNS pointing to this server"
    log_warn "  3. Root/sudo access"
    echo ""
    read -p "Continue? (y/N): " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        log_info "Deployment cancelled."
        exit 0
    fi
fi

# ============================================================
# Phase 1: System Dependencies
# ============================================================
log_step "Phase 1/8: Installing system dependencies..."
if [[ -f "$SCRIPT_DIR/01-install-system-dependencies.sh" ]]; then
    bash "$SCRIPT_DIR/01-install-system-dependencies.sh"
else
    log_error "Script 01-install-system-dependencies.sh not found!"
    exit 1
fi

# ============================================================
# Phase 2: Create Application User
# ============================================================
log_step "Phase 2/8: Creating application user..."
if ! id "$APP_USER" &>/dev/null; then
    log_info "Creating user $APP_USER..."
    useradd -r -s /bin/bash -d "$APP_DIR" -m "$APP_USER"
    log_info "User $APP_USER created."
else
    log_info "User $APP_USER already exists."
fi

# ============================================================
# Phase 3: Database Configuration
# ============================================================
log_step "Phase 3/8: Configuring database..."
if [[ -f "$SCRIPT_DIR/03-configure-database.sh" ]]; then
    export DB_NAME DB_USER DB_PASSWORD
    bash "$SCRIPT_DIR/03-configure-database.sh"
else
    log_error "Script 03-configure-database.sh not found!"
    exit 1
fi

# ============================================================
# Phase 4: Python Environment
# ============================================================
log_step "Phase 4/8: Setting up Python environment..."
if [[ -f "$SCRIPT_DIR/02-setup-python-environment.sh" ]]; then
    export APP_USER APP_DIR VENV_DIR
    bash "$SCRIPT_DIR/02-setup-python-environment.sh"
else
    log_error "Script 02-setup-python-environment.sh not found!"
    exit 1
fi

# ============================================================
# Phase 5: Application Deployment
# ============================================================
log_step "Phase 5/8: Deploying application..."
if [[ -f "$SCRIPT_DIR/04-setup-application.sh" ]]; then
    export APP_USER APP_DIR VENV_DIR REPO_URL BRANCH
    bash "$SCRIPT_DIR/04-setup-application.sh"
else
    log_error "Script 04-setup-application.sh not found!"
    exit 1
fi

# ============================================================
# Phase 6: Services Configuration
# ============================================================
log_step "Phase 6/8: Configuring services (Nginx, Gunicorn, Supervisor)..."
if [[ -f "$SCRIPT_DIR/05-configure-services.sh" ]]; then
    export APP_USER APP_DIR VENV_DIR DOMAIN WORKERS
    bash "$SCRIPT_DIR/05-configure-services.sh"
else
    log_error "Script 05-configure-services.sh not found!"
    exit 1
fi

# ============================================================
# Phase 7: SSL Configuration
# ============================================================
log_step "Phase 7/8: Configuring SSL certificates..."
if [[ -f "$SCRIPT_DIR/06-configure-ssl.sh" ]]; then
    export DOMAIN EMAIL
    bash "$SCRIPT_DIR/06-configure-ssl.sh"
else
    log_error "Script 06-configure-ssl.sh not found!"
    exit 1
fi

# ============================================================
# Phase 8: Post-Deployment Verification
# ============================================================
log_step "Phase 8/8: Running post-deployment checks..."
if [[ -f "$SCRIPT_DIR/07-post-deployment-checks.sh" ]]; then
    export APP_USER APP_DIR VENV_DIR DOMAIN
    bash "$SCRIPT_DIR/07-post-deployment-checks.sh"
else
    log_error "Script 07-post-deployment-checks.sh not found!"
    exit 1
fi

# ============================================================
# Final Summary
# ============================================================
log_info ""
log_info "=========================================="
log_info "🎉 DEPLOYMENT COMPLETED SUCCESSFULLY!"
log_info "=========================================="
log_info ""
log_info "Application URL: https://$DOMAIN"
log_info "Admin URL: https://$DOMAIN/admin/"
log_info ""
log_info "Important files:"
log_info "  - Application: $APP_DIR"
log_info "  - Virtual env: $VENV_DIR"
log_info "  - Environment: $APP_DIR/.env.production"
log_info "  - Logs: /var/log/cop-cargo/"
log_info "  - Backups: /var/backups/cop-cargo/"
log_info "  - DB Config: /etc/cop-cargo-db.conf (root only)"
log_info ""
log_info "Service management:"
log_info "  - systemctl status cop-cargo-gunicorn"
log_info "  - systemctl restart cop-cargo-gunicorn"
log_info "  - journalctl -u cop-cargo-gunicorn -f"
log_info ""
log_info "Maintenance:"
log_info "  - $SCRIPT_DIR/08-backup-and-maintenance.sh backup"
log_info "  - $SCRIPT_DIR/08-backup-and-maintenance.sh health"
log_info ""
log_warn "NEXT STEPS:"
log_warn "1. Update $APP_DIR/.env.production with real credentials"
log_warn "2. Configure email settings in .env.production"
log_warn "3. Set up monitoring (Prometheus, Grafana, etc.)"
log_warn "4. Configure automated backups (cron job)"
log_warn "5. Test all application functionality"
log_warn "6. Set up staging environment for future deployments"