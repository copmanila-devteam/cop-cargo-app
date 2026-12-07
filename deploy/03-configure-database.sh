#!/bin/bash
# ============================================================
# 03-configure-database.sh
# Configure PostgreSQL database for COP CarGO Django app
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
DB_NAME="${DB_NAME:-cop_cargo_db}"
DB_USER="${DB_USER:-cargo_user}"
DB_PASSWORD="${DB_PASSWORD:-}"
DB_HOST="${DB_HOST:-localhost}"
DB_PORT="${DB_PORT:-5432}"
POSTGRES_VERSION="${POSTGRES_VERSION:-13}"

# Check if running as root
if [[ $EUID -ne 0 ]]; then
   log_error "This script must be run as root or with sudo"
   exit 1
fi

# Generate secure password if not provided
if [[ -z "$DB_PASSWORD" ]]; then
    DB_PASSWORD=$(openssl rand -base64 32 | tr -d "=+/" | cut -c1-32)
    log_warn "Generated secure database password: $DB_PASSWORD"
    log_warn "SAVE THIS PASSWORD! It will not be shown again."
fi

log_info "Configuring PostgreSQL database for COP CarGO app..."
log_info "Database: $DB_NAME"
log_info "User: $DB_USER"
log_info "Host: $DB_HOST"
log_info "Port: $DB_PORT"

# Start and enable PostgreSQL
log_info "Starting PostgreSQL service..."
systemctl start postgresql
systemctl enable postgresql

# Wait for PostgreSQL to be ready
log_info "Waiting for PostgreSQL to be ready..."
sleep 3

# Create database and user
log_info "Creating database and user..."
sudo -u postgres psql -c "CREATE DATABASE $DB_NAME WITH ENCODING 'UTF8' LC_COLLATE 'en_US.utf8' LC_CTYPE 'en_US.utf8' TEMPLATE template0;" || log_warn "Database may already exist"

sudo -u postgres psql -c "CREATE USER $DB_USER WITH PASSWORD '$DB_PASSWORD';" || log_warn "User may already exist"

sudo -u postgres psql -c "ALTER ROLE $DB_USER SET client_encoding TO 'utf8';"
sudo -u postgres psql -c "ALTER ROLE $DB_USER SET default_transaction_isolation TO 'read committed';"
sudo -u postgres psql -c "ALTER ROLE $DB_USER SET timezone TO 'Asia/Manila';"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE $DB_NAME TO $DB_USER;"

# Grant additional privileges for Django migrations
sudo -u postgres psql -d "$DB_NAME" -c "GRANT ALL ON SCHEMA public TO $DB_USER;"
sudo -u postgres psql -d "$DB_NAME" -c "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO $DB_USER;"
sudo -u postgres psql -d "$DB_NAME" -c "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO $DB_USER;"

# Configure PostgreSQL for better performance
log_info "Configuring PostgreSQL performance settings..."
POSTGRES_CONF="/etc/postgresql/$POSTGRES_VERSION/main/postgresql.conf"

# Backup original config
cp "$POSTGRES_CONF" "$POSTGRES_CONF.backup.$(date +%Y%m%d_%H%M%S)"

# Update key settings (adjust based on your server RAM)
cat >> "$POSTGRES_CONF" << EOF

# COP CarGO Custom Settings
# Adjust based on your server resources (assuming 2GB+ RAM)
shared_buffers = 256MB
effective_cache_size = 1GB
maintenance_work_mem = 64MB
checkpoint_completion_target = 0.9
wal_buffers = 16MB
default_statistics_target = 100
random_page_cost = 1.1
effective_io_concurrency = 200
work_mem = 4MB
min_wal_size = 1GB
max_wal_size = 4GB
max_worker_processes = 4
max_parallel_workers_per_gather = 2
max_parallel_workers = 4
max_parallel_maintenance_workers = 2
EOF

# Configure pg_hba.conf for local connections
log_info "Configuring PostgreSQL authentication..."
PG_HBA="/etc/postgresql/$POSTGRES_VERSION/main/pg_hba.conf"
cp "$PG_HBA" "$PG_HBA.backup.$(date +%Y%m%d_%H%M%S)"

# Ensure local connections use md5 authentication
sed -i "s/^local\s\+all\s\+all\s\+peer/local all all md5/" "$PG_HBA"

# Restart PostgreSQL to apply changes
log_info "Restarting PostgreSQL to apply configuration..."
systemctl restart postgresql

# Test connection
log_info "Testing database connection..."
sleep 2
if PGPASSWORD="$DB_PASSWORD" psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" -c "SELECT version();" > /dev/null 2>&1; then
    log_info "Database connection test: SUCCESS"
else
    log_error "Database connection test: FAILED"
    exit 1
fi

# Save database configuration for application
log_info "Saving database configuration..."
cat > /etc/cop-cargo-db.conf << EOF
# COP CarGO Database Configuration
# Generated on $(date)
DB_NAME=$DB_NAME
DB_USER=$DB_USER
DB_PASSWORD=$DB_PASSWORD
DB_HOST=$DB_HOST
DB_PORT=$DB_PORT
EOF
chmod 600 /etc/cop-cargo-db.conf

log_info "Database configuration completed successfully!"
log_info "Database credentials saved to /etc/cop-cargo-db.conf (readable only by root)"
log_info ""
log_info "Next steps:"
log_info "  1. Update your Django settings to use PostgreSQL (see 04-setup-application.sh)"
log_info "  2. Run Django migrations after application deployment"