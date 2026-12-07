#!/bin/bash
# ============================================================
# 01-install-system-dependencies.sh
# Install all system-level dependencies for COP CarGO Django app on Debian 11
# Run as root or with sudo privileges
# ============================================================

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running as root
if [[ $EUID -ne 0 ]]; then
   log_error "This script must be run as root or with sudo"
   exit 1
fi

log_info "Starting system dependency installation for Debian 11..."

# Update package lists
log_info "Updating package lists..."
apt-get update -y

# Install essential build tools and dependencies
log_info "Installing essential build tools..."
apt-get install -y \
    build-essential \
    curl \
    wget \
    git \
    vim \
    htop \
    net-tools \
    iputils-ping \
    dnsutils \
    ca-certificates \
    gnupg \
    lsb-release \
    software-properties-common \
    apt-transport-https

# Install Python 3.11+ and development headers
log_info "Installing Python 3.11 and development packages..."
apt-get install -y \
    python3.11 \
    python3.11-venv \
    python3.11-dev \
    python3-pip \
    python3-wheel \
    python3-setuptools

# Install PostgreSQL client and development libraries (for psycopg2)
log_info "Installing PostgreSQL client and development libraries..."
apt-get install -y \
    postgresql-client-13 \
    libpq-dev \
    postgresql-13 \
    postgresql-contrib-13

# Install Redis server (for caching/sessions if needed)
log_info "Installing Redis server..."
apt-get install -y redis-server

# Install Nginx (reverse proxy)
log_info "Installing Nginx..."
apt-get install -y nginx

# Install certbot for SSL certificates
log_info "Installing certbot for Let's Encrypt SSL..."
apt-get install -y certbot python3-certbot-nginx

# Install supervisor (process management)
log_info "Installing supervisor..."
apt-get install -y supervisor

# Install MongoDB (required by django-mongo-sessions and mongoengine)
log_info "Installing MongoDB..."
wget -qO - https://www.mongodb.org/static/pgp/server-6.0.asc | apt-key add -
echo "deb [ arch=amd64,arm64 ] https://repo.mongodb.org/apt/debian bullseye/mongodb-org/6.0 main" | tee /etc/apt/sources.list.d/mongodb-org-6.0.list
apt-get update -y
apt-get install -y mongodb-org

# Install Python imaging library dependencies (for Pillow)
log_info "Installing imaging library dependencies..."
apt-get install -y \
    libjpeg-dev \
    zlib1g-dev \
    libfreetype6-dev \
    liblcms2-dev \
    libopenjp2-7-dev \
    libtiff5-dev \
    libwebp-dev \
    libxcb1-dev

# Install additional Python package build dependencies
log_info "Installing additional Python build dependencies..."
apt-get install -y \
    pkg-config \
    libffi-dev \
    libssl-dev \
    libxml2-dev \
    libxslt1-dev \
    libldap2-dev \
    libsasl2-dev

# Clean up apt cache
log_info "Cleaning up apt cache..."
apt-get autoremove -y
apt-get autoclean -y
rm -rf /var/lib/apt/lists/*

log_info "System dependencies installation completed successfully!"
log_info "Next steps:"
log_info "  1. Run 02-setup-python-environment.sh to create virtual environment"
log_info "  2. Run 03-configure-database.sh to set up PostgreSQL"
log_info "  3. Run 04-setup-application.sh to deploy the Django application"
log_info "  4. Run 05-configure-services.sh to set up Nginx, Gunicorn, and Supervisor"