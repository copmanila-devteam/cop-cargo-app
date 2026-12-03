#!/bin/bash
# ============================================================
# 07-post-deployment-checks.sh
# Comprehensive post-deployment verification for COP CarGO app
# Run as root or application user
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

log_check() {
    echo -e "${BLUE}[CHECK]${NC} $1"
}

log_pass() {
    echo -e "${GREEN}[PASS]${NC} $1"
}

log_fail() {
    echo -e "${RED}[FAIL]${NC} $1"
}

# Configuration
APP_USER="${APP_USER:-cargo}"
APP_DIR="${APP_DIR:-/opt/cop-cargo-app}"
VENV_DIR="${VENV_DIR:-$APP_DIR/venv}"
DOMAIN="${DOMAIN:-cop-cargo.com}"
DB_CONFIG_FILE="${DB_CONFIG_FILE:-/etc/cop-cargo-db.conf}"

# Results tracking
CHECKS_PASSED=0
CHECKS_FAILED=0
CHECKS_WARNED=0

run_check() {
    local name="$1"
    local cmd="$2"
    local required="${3:-true}"

    log_check "$name"
    if eval "$cmd" > /dev/null 2>&1; then
        log_pass "$name"
        ((CHECKS_PASSED++))
        return 0
    else
        if [[ "$required" == "true" ]]; then
            log_fail "$name (REQUIRED)"
            ((CHECKS_FAILED++))
        else
            log_warn "$name (OPTIONAL)"
            ((CHECKS_WARNED++))
        fi
        return 1
    fi
}

run_check_output() {
    local name="$1"
    local cmd="$2"
    local expected_pattern="$3"
    local required="${4:-true}"

    log_check "$name"
    output=$(eval "$cmd" 2>&1)
    if echo "$output" | grep -q "$expected_pattern"; then
        log_pass "$name"
        ((CHECKS_PASSED++))
        return 0
    else
        if [[ "$required" == "true" ]]; then
            log_fail "$name (REQUIRED)"
            echo "  Output: $output"
            ((CHECKS_FAILED++))
        else
            log_warn "$name (OPTIONAL)"
            echo "  Output: $output"
            ((CHECKS_WARNED++))
        fi
        return 1
    fi
}

log_info "=========================================="
log_info "COP CarGO Post-Deployment Verification"
log_info "=========================================="
log_info "Domain: $DOMAIN"
log_info "App directory: $APP_DIR"
log_info ""

# ============================================================
# System Checks
# ============================================================
log_info "--- System Checks ---"

run_check "Root privileges" "test \$EUID -eq 0"
run_check "Application user exists" "id $APP_USER"
run_check "Application directory exists" "test -d $APP_DIR"
run_check "Virtual environment exists" "test -d $VENV_DIR"

# ============================================================
# Service Checks
# ============================================================
log_info ""
log_info "--- Service Checks ---"

run_check "PostgreSQL running" "systemctl is-active --quiet postgresql"
run_check "Redis running" "systemctl is-active --quiet redis"
run_check "MongoDB running" "systemctl is-active --quiet mongod"
run_check "Nginx running" "systemctl is-active --quiet nginx"
run_check "Gunicorn (systemd) running" "systemctl is-active --quiet cop-cargo-gunicorn"
run_check "Supervisor running" "systemctl is-active --quiet supervisor"

# ============================================================
# Network/Port Checks
# ============================================================
log_info ""
log_info "--- Network Checks ---"

run_check "Port 80 (HTTP) listening" "ss -ltn | grep -q ':80 '"
run_check "Port 443 (HTTPS) listening" "ss -ltn | grep -q ':443 '"
run_check "Port 5432 (PostgreSQL) listening" "ss -ltn | grep -q ':5432 '"
run_check "Port 6379 (Redis) listening" "ss -ltn | grep -q ':6379 '"
run_check "Port 27017 (MongoDB) listening" "ss -ltn | grep -q ':27017 '"
run_check "Gunicorn socket exists" "test -S /var/run/cop-cargo/gunicorn.sock"

# ============================================================
# Application Checks
# ============================================================
log_info ""
log_info "--- Application Checks ---"

run_check "Django project exists" "test -f $APP_DIR/manage.py"
run_check "Production settings exist" "test -f $APP_DIR/cargo_reports/settings_production.py"
run_check "Environment file exists" "test -f $APP_DIR/.env.production"
run_check "Static files collected" "test -d $APP_DIR/staticfiles && test -n \"\$(ls -A $APP_DIR/staticfiles)\""
run_check "Media directory exists" "test -d $APP_DIR/media"
run_check "Log directory exists" "test -d /var/log/cop-cargo"
run_check "Run directory exists" "test -d /var/run/cop-cargo"

# ============================================================
# Database Checks
# ============================================================
log_info ""
log_info "--- Database Checks ---"

if [[ -f "$DB_CONFIG_FILE" ]]; then
    source "$DB_CONFIG_FILE"
    run_check "Database connection" "PGPASSWORD=\$DB_PASSWORD psql -h \$DB_HOST -p \$DB_PORT -U \$DB_USER -d \$DB_NAME -c 'SELECT 1;'"
    run_check "Django migrations applied" "cd $APP_DIR && source $VENV_DIR/bin/activate && DJANGO_SETTINGS_MODULE=cargo_reports.settings_production python manage.py showmigrations --plan | grep -q '^\\[X\\]'"
else
    log_warn "Database config file not found, skipping database checks"
    ((CHECKS_WARNED++))
fi

# ============================================================
# HTTP/HTTPS Checks
# ============================================================
log_info ""
log_info "--- HTTP/HTTPS Checks ---"

run_check_output "HTTP responds" "curl -s -o /dev/null -w '%{http_code}' http://$DOMAIN --max-time 10" "301|302|200"
run_check_output "HTTPS responds" "curl -s -o /dev/null -w '%{http_code}' https://$DOMAIN --max-time 10" "200"
run_check_output "HTTPS has valid cert" "curl -s -I https://$DOMAIN --max-time 10" "HTTP/2 200|HTTP/1.1 200"
run_check_output "Security headers present" "curl -s -I https://$DOMAIN --max-time 10" "Strict-Transport-Security"
run_check_output "HSTS header" "curl -s -I https://$DOMAIN --max-time 10" "max-age=31536000"
run_check_output "X-Frame-Options header" "curl -s -I https://$DOMAIN --max-time 10" "X-Frame-Options: DENY"
run_check_output "Content-Type-Options header" "curl -s -I https://$DOMAIN --max-time 10" "X-Content-Type-Options: nosniff"

# ============================================================
# Django Application Checks
# ============================================================
log_info ""
log_info "--- Django Application Checks ---"

run_check "Django check passes" "cd $APP_DIR && source $VENV_DIR/bin/activate && DJANGO_SETTINGS_MODULE=cargo_reports.settings_production python manage.py check --deploy"
run_check "Django admin accessible" "curl -s -o /dev/null -w '%{http_code}' https://$DOMAIN/admin/ --max-time 10" "200|302"
run_check "Login page accessible" "curl -s -o /dev/null -w '%{http_code}' https://$DOMAIN/accounts/login/ --max-time 10" "200"

# ============================================================
# Static/Media Files Checks
# ============================================================
log_info ""
log_info "--- Static/Media Files Checks ---"

run_check_output "Static files served" "curl -s -o /dev/null -w '%{http_code}' https://$DOMAIN/static/admin/css/base.css --max-time 10" "200"
run_check "Media directory writable" "test -w $APP_DIR/media"

# ============================================================
# SSL Certificate Checks
# ============================================================
log_info ""
log_info "--- SSL Certificate Checks ---"

CERT_PATH="/etc/letsencrypt/live/$DOMAIN/fullchain.pem"
if [[ -f "$CERT_PATH" ]]; then
    run_check "SSL certificate exists" "test -f $CERT_PATH"
    run_check "SSL certificate not expired" "openssl x509 -checkend 2592000 -noout -in $CERT_PATH"  # 30 days
    run_check_output "SSL certificate valid for domain" "openssl x509 -noout -subject -in $CERT_PATH" "$DOMAIN"
else
    log_fail "SSL certificate not found at $CERT_PATH (REQUIRED)"
    ((CHECKS_FAILED++))
fi

# ============================================================
# Log Checks
# ============================================================
log_info ""
log_info "--- Log Checks ---"

run_check "Gunicorn access log exists" "test -f /var/log/cop-cargo/gunicorn-access.log"
run_check "Gunicorn error log exists" "test -f /var/log/cop-cargo/gunicorn-error.log"
run_check "Nginx access log exists" "test -f /var/log/nginx/access.log"
run_check "Nginx error log exists" "test -f /var/log/nginx/error.log"
run_check "No recent Gunicorn errors" "! grep -i 'error\\|exception\\|traceback' /var/log/cop-cargo/gunicorn-error.log 2>/dev/null | tail -5 | grep -q ."
run_check "No recent Nginx errors" "! grep -i 'error\\|emerg\\|alert' /var/log/nginx/error.log 2>/dev/null | tail -5 | grep -q ."

# ============================================================
# Performance Checks
# ============================================================
log_info ""
log_info "--- Performance Checks ---"

run_check "Disk space OK (>10%)" "df /opt | awk 'NR==2 {print \$5}' | sed 's/%//' | xargs test 10 -gt"
run_check "Memory OK (>10% free)" "free | awk '/Mem:/ {print int(\$7/\$2*100)}' | xargs test 10 -lt"
run_check "CPU load OK (<2.0)" "uptime | awk -F'load average:' '{print \$2}' | awk '{print \$1}' | sed 's/,//' | xargs -I{} bash -c 'test $(echo "{} < 2.0" | bc -l) -eq 1'"

# ============================================================
# Summary
# ============================================================
log_info ""
log_info "=========================================="
log_info "DEPLOYMENT VERIFICATION SUMMARY"
log_info "=========================================="
log_info "Passed:  $CHECKS_PASSED"
log_warn "Warnings: $CHECKS_WARNED"
log_error "Failed:  $CHECKS_FAILED"
log_info "Total:   $((CHECKS_PASSED + CHECKS_WARNED + CHECKS_FAILED))"
log_info ""

if [[ $CHECKS_FAILED -eq 0 ]]; then
    log_info "🎉 ALL REQUIRED CHECKS PASSED!"
    log_info "Deployment appears successful."
    exit 0
else
    log_error "❌ $CHECKS_FAILED REQUIRED CHECK(S) FAILED"
    log_error "Please review and fix the failed checks before going live."
    exit 1
fi