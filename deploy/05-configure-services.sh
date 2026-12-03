#!/bin/bash
# ============================================================
# 05-configure-services.sh
# Configure Nginx, Gunicorn, and Supervisor for COP CarGO app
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
DOMAIN="${DOMAIN:-cop-cargo.com}"
WORKERS="${WORKERS:-4}"
WORKER_CLASS="${WORKER_CLASS:-sync}"
WORKER_CONNECTIONS="${WORKER_CONNECTIONS:-1000}"
TIMEOUT="${TIMEOUT:-120}"
KEEPALIVE="${KEEPALIVE:-5}"

# Check if running as root
if [[ $EUID -ne 0 ]]; then
   log_error "This script must be run as root or with sudo"
   exit 1
fi

log_info "Configuring services for COP CarGO app..."
log_info "App user: $APP_USER"
log_info "App directory: $APP_DIR"
log_info "Domain: $DOMAIN"
log_info "Workers: $WORKERS"

# Create application user if it doesn't exist
if ! id "$APP_USER" &>/dev/null; then
    log_info "Creating application user: $APP_USER"
    useradd -r -s /bin/bash -d "$APP_DIR" -m "$APP_USER"
else
    log_info "User $APP_USER already exists"
fi

# Set ownership of application directory
log_info "Setting ownership of application directory..."
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
chown -R "$APP_USER:$APP_USER" /var/log/cop-cargo
chown -R "$APP_USER:$APP_USER" /var/run/cop-cargo

# ============================================================
# Configure Gunicorn
# ============================================================
log_info "Configuring Gunicorn..."

cat > /etc/systemd/system/cop-cargo-gunicorn.service << EOF
[Unit]
Description=COP CarGO Gunicorn Application Server
After=network.target postgresql.service redis.service mongodb.service
Requires=postgresql.service redis.service mongodb.service

[Service]
Type=notify
User=$APP_USER
Group=$APP_USER
RuntimeDirectory=cop-cargo
WorkingDirectory=$APP_DIR
Environment=PATH=$VENV_DIR/bin
EnvironmentFile=$APP_DIR/.env.production
ExecStart=$VENV_DIR/bin/gunicorn \\
    --workers $WORKERS \\
    --worker-class $WORKER_CLASS \\
    --worker-connections $WORKER_CONNECTIONS \\
    --timeout $TIMEOUT \\
    --keep-alive $KEEPALIVE \\
    --bind unix:/var/run/cop-cargo/gunicorn.sock \\
    --access-logfile /var/log/cop-cargo/gunicorn-access.log \\
    --error-logfile /var/log/cop-cargo/gunicorn-error.log \\
    --log-level info \\
    --capture-output \\
    --enable-stdio-inheritance \\
    cargo_reports.wsgi:application
ExecReload=/bin/kill -s HUP \$MAINPID
KillMode=mixed
TimeoutStopSec=5
PrivateTmp=true
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

# Create gunicorn configuration file for more complex setups
cat > "$APP_DIR/gunicorn.conf.py" << EOF
"""
Gunicorn configuration for COP CarGO production deployment.
"""

import os
import multiprocessing

# Server socket
bind = "unix:/var/run/cop-cargo/gunicorn.sock"
backlog = 2048

# Worker processes
workers = int(os.environ.get('GUNICORN_WORKERS', '4'))
worker_class = os.environ.get('GUNICORN_WORKER_CLASS', 'sync')
worker_connections = int(os.environ.get('GUNICORN_WORKER_CONNECTIONS', '1000'))
timeout = int(os.environ.get('GUNICORN_TIMEOUT', '120'))
keepalive = int(os.environ.get('GUNICORN_KEEPALIVE', '5'))

# Restart workers after this many requests (helps with memory leaks)
max_requests = 1000
max_requests_jitter = 50

# Logging
accesslog = "/var/log/cop-cargo/gunicorn-access.log"
errorlog = "/var/log/cop-cargo/gunicorn-error.log"
loglevel = "info"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s'

# Process naming
proc_name = "cop-cargo-gunicorn"

# Server mechanics
daemon = False
pidfile = "/var/run/cop-cargo/gunicorn.pid"
user = os.environ.get('APP_USER', 'cargo')
group = os.environ.get('APP_USER', 'cargo')
umask = 0o007
tmp_upload_dir = None

# SSL (if not using Nginx SSL termination)
# keyfile = "/etc/ssl/private/cop-cargo.key"
# certfile = "/etc/ssl/certs/cop-cargo.crt"

# Environment
raw_env = [
    'DJANGO_SETTINGS_MODULE=cargo_reports.settings_production',
]

# Preload application for better memory usage
preload_app = True

# Worker lifecycle
def on_starting(server):
    server.log.info("Starting COP CarGO Gunicorn server")

def on_reload(server):
    server.log.info("Reloading COP CarGO Gunicorn server")

def worker_int(worker):
    worker.log.info("Worker received INT or QUIT signal")

def pre_fork(server, worker):
    server.log.info("Worker spawned (pid: %s)", worker.pid)

def post_fork(server, worker):
    server.log.info("Worker spawned (pid: %s)", worker.pid)

def post_worker_init(worker):
    worker.log.info("Worker initialized (pid: %s)", worker.pid)

def worker_abort(worker):
    worker.log.info("Worker aborted (pid: %s)", worker.pid)
EOF

chown "$APP_USER:$APP_USER" "$APP_DIR/gunicorn.conf.py"

# ============================================================
# Configure Nginx
# ============================================================
log_info "Configuring Nginx..."

cat > /etc/nginx/sites-available/cop-cargo << EOF
# COP CarGO Nginx Configuration
# Generated on $(date)

upstream cop_cargo_backend {
    server unix:/var/run/cop-cargo/gunicorn.sock fail_timeout=0;
}

# Rate limiting
limit_req_zone \$binary_remote_addr zone=api:10m rate=10r/s;
limit_req_zone \$binary_remote_addr zone=login:10m rate=5r/m;

server {
    listen 80;
    listen [::]:80;
    server_name $DOMAIN www.$DOMAIN;

    # Redirect all HTTP to HTTPS (will be configured by certbot)
    # return 301 https://\$server_name\$request_uri;

    # Allow Let's Encrypt challenges
    location /.well-known/acme-challenge/ {
        root /var/www/html;
    }

    # Temporary: serve the app on HTTP until SSL is configured
    location / {
        proxy_pass http://cop_cargo_backend;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_redirect off;

        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 120s;
        proxy_read_timeout 120s;
    }

    # Static files
    location /static/ {
        alias $APP_DIR/staticfiles/;
        expires 1y;
        add_header Cache-Control "public, immutable";
        access_log off;
    }

    # Media files
    location /media/ {
        alias $APP_DIR/media/;
        expires 1M;
        add_header Cache-Control "public";
        access_log off;
    }

    # Security headers
    add_header X-Frame-Options "DENY" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
}

# HTTPS server (will be configured by certbot)
# server {
#     listen 443 ssl http2;
#     listen [::]:443 ssl http2;
#     server_name $DOMAIN www.$DOMAIN;
#
#     ssl_certificate /etc/letsencrypt/live/$DOMAIN/fullchain.pem;
#     ssl_certificate_key /etc/letsencrypt/live/$DOMAIN/privkey.pem;
#
#     # ... rest of config
# }
EOF

# Enable site
ln -sf /etc/nginx/sites-available/cop-cargo /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

# Test Nginx configuration
log_info "Testing Nginx configuration..."
nginx -t

# ============================================================
# Configure Supervisor (alternative to systemd for gunicorn)
# ============================================================
log_info "Configuring Supervisor..."

cat > /etc/supervisor/conf.d/cop-cargo.conf << EOF
[program:cop-cargo-gunicorn]
command=$VENV_DIR/bin/gunicorn -c $APP_DIR/gunicorn.conf.py cargo_reports.wsgi:application
directory=$APP_DIR
user=$APP_USER
autostart=true
autorestart=true
redirect_stderr=true
stdout_logfile=/var/log/cop-cargo/supervisor-gunicorn.log
stdout_logfile_maxbytes=10MB
stdout_logfile_backups=5
environment=PATH="$VENV_DIR/bin",DJANGO_SETTINGS_MODULE="cargo_reports.settings_production"
stopasgroup=true
killasgroup=true

[program:cop-cargo-daphne]
; For ASGI/WebSocket support if needed in future
; command=$VENV_DIR/bin/daphne -b 127.0.0.1 -p 8001 cargo_reports.asgi:application
; directory=$APP_DIR
; user=$APP_USER
; autostart=false
; autorestart=true
; redirect_stderr=true
; stdout_logfile=/var/log/cop-cargo/supervisor-daphne.log
EOF

# ============================================================
# Configure logrotate
# ============================================================
log_info "Configuring log rotation..."

cat > /etc/logrotate.d/cop-cargo << EOF
/var/log/cop-cargo/*.log {
    daily
    missingok
    rotate 14
    compress
    delaycompress
    notifempty
    create 0640 $APP_USER $APP_USER
    sharedscripts
    postrotate
        systemctl reload cop-cargo-gunicorn > /dev/null 2>&1 || true
        supervisorctl reload cop-cargo-gunicorn > /dev/null 2>&1 || true
        nginx -s reload > /dev/null 2>&1 || true
    endscript
}

/var/log/nginx/cop-cargo-*.log {
    daily
    missingok
    rotate 14
    compress
    delaycompress
    notifempty
    create 0640 www-data adm
    sharedscripts
    postrotate
        nginx -s reload > /dev/null 2>&1 || true
    endscript
}
EOF

# ============================================================
# Start and enable services
# ============================================================
log_info "Starting and enabling services..."

# Reload systemd
systemctl daemon-reload

# Start and enable Gunicorn (using systemd)
systemctl enable cop-cargo-gunicorn
systemctl start cop-cargo-gunicorn

# Start and enable Nginx
systemctl enable nginx
systemctl restart nginx

# Start and enable Supervisor (alternative)
systemctl enable supervisor
systemctl restart supervisor

# Wait a moment for services to start
sleep 3

# Check service status
log_info "Checking service status..."
systemctl is-active --quiet cop-cargo-gunicorn && log_info "  ✓ Gunicorn: ACTIVE" || log_warn "  ✗ Gunicorn: INACTIVE"
systemctl is-active --quiet nginx && log_info "  ✓ Nginx: ACTIVE" || log_warn "  ✗ Nginx: INACTIVE"
systemctl is-active --quiet supervisor && log_info "  ✓ Supervisor: ACTIVE" || log_warn "  ✗ Supervisor: INACTIVE"
systemctl is-active --quiet postgresql && log_info "  ✓ PostgreSQL: ACTIVE" || log_warn "  ✗ PostgreSQL: INACTIVE"
systemctl is-active --quiet redis && log_info "  ✓ Redis: ACTIVE" || log_warn "  ✗ Redis: INACTIVE"
systemctl is-active --quiet mongod && log_info "  ✓ MongoDB: ACTIVE" || log_warn "  ✗ MongoDB: INACTIVE"

log_info ""
log_info "Services configuration completed!"
log_info ""
log_info "Next steps:"
log_info "  1. Configure SSL certificates: certbot --nginx -d $DOMAIN -d www.$DOMAIN"
log_info "  2. Test the application: curl -I http://$DOMAIN"
log_info "  3. Check logs: journalctl -u cop-cargo-gunicorn -f"
log_info "  4. Run 06-configure-ssl.sh to set up HTTPS"