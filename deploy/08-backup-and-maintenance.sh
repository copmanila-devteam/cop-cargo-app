#!/bin/bash
# ============================================================
# 08-backup-and-maintenance.sh
# Backup and maintenance scripts for COP CarGO app
# Run as root or with sudo privileges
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
DB_CONFIG_FILE="${DB_CONFIG_FILE:-/etc/cop-cargo-db.conf}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/cop-cargo}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"

# Check if running as root
if [[ $EUID -ne 0 ]]; then
   log_error "This script must be run as root or with sudo"
   exit 1
fi

# Create backup directory
mkdir -p "$BACKUP_DIR"
chown "$APP_USER:$APP_USER" "$BACKUP_DIR"

# Load database config
if [[ -f "$DB_CONFIG_FILE" ]]; then
    source "$DB_CONFIG_FILE"
else
    log_error "Database config not found at $DB_CONFIG_FILE"
    exit 1
fi

# ============================================================
# Database Backup Function
# ============================================================
backup_database() {
    local timestamp=$(date +%Y%m%d_%H%M%S)
    local backup_file="$BACKUP_DIR/db_backup_$timestamp.sql.gz"

    log_info "Starting database backup..."
    log_info "Backup file: $backup_file"

    PGPASSWORD="$DB_PASSWORD" pg_dump \
        -h "$DB_HOST" \
        -p "$DB_PORT" \
        -U "$DB_USER" \
        -d "$DB_NAME" \
        --no-owner \
        --no-privileges \
        --clean \
        --if-exists \
        | gzip > "$backup_file"

    if [[ -f "$backup_file" ]] && [[ -s "$backup_file" ]]; then
        local size=$(du -h "$backup_file" | cut -f1)
        log_info "Database backup completed: $backup_file ($size)"
    else
        log_error "Database backup failed or empty!"
        return 1
    fi
}

# ============================================================
# Media Files Backup Function
# ============================================================
backup_media() {
    local timestamp=$(date +%Y%m%d_%H%M%S)
    local backup_file="$BACKUP_DIR/media_backup_$timestamp.tar.gz"

    log_info "Starting media files backup..."
    log_info "Backup file: $backup_file"

    if [[ -d "$APP_DIR/media" ]] && [[ -n "$(ls -A $APP_DIR/media)" ]]; then
        tar -czf "$backup_file" -C "$APP_DIR" media/
        local size=$(du -h "$backup_file" | cut -f1)
        log_info "Media backup completed: $backup_file ($size)"
    else
        log_warn "Media directory is empty or doesn't exist, skipping media backup"
        return 0
    fi
}

# ============================================================
# Configuration Backup Function
# ============================================================
backup_config() {
    local timestamp=$(date +%Y%m%d_%H%M%S)
    local backup_file="$BACKUP_DIR/config_backup_$timestamp.tar.gz"

    log_info "Starting configuration backup..."
    log_info "Backup file: $backup_file"

    tar -czf "$backup_file" \
        -C / \
        etc/nginx/sites-available/cop-cargo \
        etc/nginx/sites-enabled/cop-cargo \
        etc/supervisor/conf.d/cop-cargo.conf \
        etc/systemd/system/cop-cargo-gunicorn.service \
        etc/cop-cargo-db.conf \
        etc/letsencrypt/live/ \
        opt/cop-cargo-app/.env.production \
        opt/cop-cargo-app/gunicorn.conf.py \
        2>/dev/null || true

    if [[ -f "$backup_file" ]] && [[ -s "$backup_file" ]]; then
        local size=$(du -h "$backup_file" | cut -f1)
        log_info "Config backup completed: $backup_file ($size)"
    else
        log_warn "Config backup may be incomplete"
    fi
}

# ============================================================
# Full Backup Function
# ============================================================
full_backup() {
    log_info "=========================================="
    log_info "Starting FULL BACKUP at $(date)"
    log_info "=========================================="

    backup_database
    backup_media
    backup_config

    log_info "=========================================="
    log_info "FULL BACKUP COMPLETED at $(date)"
    log_info "=========================================="
}

# ============================================================
# Cleanup Old Backups
# ============================================================
cleanup_old_backups() {
    log_info "Cleaning up backups older than $RETENTION_DAYS days..."

    find "$BACKUP_DIR" -type f -name "*.sql.gz" -mtime +$RETENTION_DAYS -delete
    find "$BACKUP_DIR" -type f -name "*.tar.gz" -mtime +$RETENTION_DAYS -delete

    local remaining=$(find "$BACKUP_DIR" -type f | wc -l)
    local total_size=$(du -sh "$BACKUP_DIR" | cut -f1)
    log_info "Cleanup complete. Remaining backups: $remaining ($total_size)"
}

# ============================================================
# Restore Database Function
# ============================================================
restore_database() {
    local backup_file="$1"

    if [[ -z "$backup_file" ]] || [[ ! -f "$backup_file" ]]; then
        log_error "Usage: $0 restore <backup_file.sql.gz>"
        log_error "Available backups:"
        ls -lh "$BACKUP_DIR"/db_backup_*.sql.gz 2>/dev/null || echo "  No database backups found"
        return 1
    fi

    log_warn "This will REPLACE the current database!"
    log_warn "Backup file: $backup_file"
    read -p "Are you sure? Type 'YES' to confirm: " confirm

    if [[ "$confirm" != "YES" ]]; then
        log_info "Restore cancelled."
        return 0
    fi

    log_info "Restoring database from $backup_file..."

    # Terminate existing connections
    PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -c "
        SELECT pg_terminate_backend(pid)
        FROM pg_stat_activity
        WHERE datname = '$DB_NAME' AND pid <> pg_backend_pid();
    " || true

    # Drop and recreate database
    PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -c "DROP DATABASE IF EXISTS $DB_NAME;"
    PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d postgres -c "CREATE DATABASE $DB_NAME WITH OWNER $DB_USER;"

    # Restore
    gunzip -c "$backup_file" | PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME"

    log_info "Database restored successfully!"
    log_info "Run Django migrations to ensure schema is up to date:"
    log_info "  cd $APP_DIR && source $VENV_DIR/bin/activate && python manage.py migrate"
}

# ============================================================
# Maintenance Functions
# ============================================================
run_django_maintenance() {
    log_info "Running Django maintenance tasks..."

    cd "$APP_DIR"
    source "$VENV_DIR/bin/activate"
    export DJANGO_SETTINGS_MODULE=cargo_reports.settings_production

    # Clear expired sessions
    log_info "Clearing expired sessions..."
    python manage.py clearsessions

    # Update search index (if using search)
    # python manage.py update_index

    # Collect static files (in case any changed)
    log_info "Collecting static files..."
    python manage.py collectstatic --noinput

    # Check for security issues
    log_info "Running security check..."
    python manage.py check --deploy

    log_info "Django maintenance completed."
}

vacuum_database() {
    log_info "Running PostgreSQL VACUUM ANALYZE..."

    PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -c "VACUUM ANALYZE;"

    log_info "Database vacuum completed."
}

renew_ssl() {
    log_info "Renewing SSL certificates..."
    certbot renew --quiet --nginx
    systemctl reload nginx
    log_info "SSL renewal completed."
}

# ============================================================
# Monitoring/Health Check
# ============================================================
health_check() {
    log_info "Running health checks..."

    local all_ok=true

    # Check services
    for service in postgresql redis mongod nginx cop-cargo-gunicorn; do
        if systemctl is-active --quiet "$service"; then
            log_info "  ✓ $service: RUNNING"
        else
            log_error "  ✗ $service: NOT RUNNING"
            all_ok=false
        fi
    done

    # Check disk space
    local disk_usage=$(df /opt | awk 'NR==2 {print $5}' | sed 's/%//')
    if [[ $disk_usage -lt 90 ]]; then
        log_info "  ✓ Disk usage: ${disk_usage}%"
    else
        log_warn "  ⚠ Disk usage: ${disk_usage}% (high)"
        all_ok=false
    fi

    # Check memory
    local mem_free=$(free | awk '/Mem:/ {print int($7/$2*100)}')
    if [[ $mem_free -gt 10 ]]; then
        log_info "  ✓ Free memory: ${mem_free}%"
    else
        log_warn "  ⚠ Free memory: ${mem_free}% (low)"
        all_ok=false
    fi

    # Check HTTP/HTTPS
    if curl -s -o /dev/null -w "%{http_code}" "https://cop-cargo.com" --max-time 10 | grep -q "200"; then
        log_info "  ✓ HTTPS: RESPONDING"
    else
        log_error "  ✗ HTTPS: NOT RESPONDING"
        all_ok=false
    fi

    # Check database
    if PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -c "SELECT 1;" > /dev/null 2>&1; then
        log_info "  ✓ Database: CONNECTED"
    else
        log_error "  ✗ Database: CONNECTION FAILED"
        all_ok=false
    fi

    if [[ "$all_ok" == "true" ]]; then
        log_info "All health checks passed!"
        return 0
    else
        log_error "Some health checks failed!"
        return 1
    fi
}

# ============================================================
# Log Rotation Manual Trigger
# ============================================================
rotate_logs() {
    log_info "Rotating logs..."
    logrotate -f /etc/logrotate.d/cop-cargo
    log_info "Log rotation completed."
}

# ============================================================
# Main Script Logic
# ============================================================
case "${1:-}" in
    backup)
        full_backup
        cleanup_old_backups
        ;;
    restore)
        restore_database "$2"
        ;;
    maintenance)
        run_django_maintenance
        vacuum_database
        ;;
    health)
        health_check
        ;;
    renew-ssl)
        renew_ssl
        ;;
    rotate-logs)
        rotate_logs
        ;;
    cleanup)
        cleanup_old_backups
        ;;
    *)
        echo "COP CarGO Backup and Maintenance Script"
        echo ""
        echo "Usage: $0 {backup|restore|maintenance|health|renew-ssl|rotate-logs|cleanup}"
        echo ""
        echo "Commands:"
        echo "  backup       - Run full backup (database + media + config)"
        echo "  restore      - Restore database from backup file"
        echo "  maintenance  - Run Django maintenance tasks"
        echo "  health       - Run health checks on all services"
        echo "  renew-ssl    - Renew Let's Encrypt SSL certificates"
        echo "  rotate-logs  - Force log rotation"
        echo "  cleanup      - Remove old backups (older than $RETENTION_DAYS days)"
        echo ""
        echo "Environment variables:"
        echo "  APP_USER       - Application user (default: cargo)"
        echo "  APP_DIR        - Application directory (default: /opt/cop-cargo-app)"
        echo "  BACKUP_DIR     - Backup directory (default: /var/backups/cop-cargo)"
        echo "  RETENTION_DAYS - Backup retention in days (default: 30)"
        exit 1
        ;;
esac