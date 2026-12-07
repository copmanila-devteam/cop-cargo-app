#!/bin/bash
# ============================================================
# 06-configure-ssl.sh
# Configure SSL certificates using Let's Encrypt (certbot)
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
DOMAIN="${DOMAIN:-cop-cargo.com}"
EMAIL="${EMAIL:-admin@cop-cargo.com}"
NGINX_CONFIG="/etc/nginx/sites-available/cop-cargo"

# Check if running as root
if [[ $EUID -ne 0 ]]; then
   log_error "This script must be run as root or with sudo"
   exit 1
fi

log_info "Configuring SSL certificates for $DOMAIN..."

# Check if domain is provided
if [[ -z "$DOMAIN" ]] || [[ "$DOMAIN" == "cop-cargo.com" ]]; then
    log_warn "Using default domain: cop-cargo.com"
    log_warn "Override with: DOMAIN=your-domain.com $0"
fi

# Ensure Nginx is running and configured
log_info "Checking Nginx configuration..."
if ! nginx -t 2>/dev/null; then
    log_error "Nginx configuration test failed. Run 05-configure-services.sh first."
    exit 1
fi

# Obtain SSL certificate using certbot
log_info "Obtaining SSL certificate from Let's Encrypt..."
certbot --nginx \
    -d "$DOMAIN" \
    -d "www.$DOMAIN" \
    --email "$EMAIL" \
    --agree-tos \
    --non-interactive \
    --redirect \
    --hsts \
    --staple-ocsp \
    --must-staple \
    || {
        log_error "Certbot failed. Common issues:"
        log_error "  1. Domain doesn't point to this server's IP"
        log_error "  2. Port 80/443 blocked by firewall"
        log_error "  3. Nginx not configured correctly"
        log_error "  4. Rate limited by Let's Encrypt"
        exit 1
    }

# Verify certificate
log_info "Verifying SSL certificate..."
CERT_PATH="/etc/letsencrypt/live/$DOMAIN/fullchain.pem"
KEY_PATH="/etc/letsencrypt/live/$DOMAIN/privkey.pem"

if [[ -f "$CERT_PATH" ]] && [[ -f "$KEY_PATH" ]]; then
    log_info "Certificate files found:"
    log_info "  Certificate: $CERT_PATH"
    log_info "  Private key: $KEY_PATH"

    # Check certificate expiry
    EXPIRY=$(openssl x509 -enddate -noout -in "$CERT_PATH" | cut -d= -f2)
    log_info "  Expires: $EXPIRY"
else
    log_error "Certificate files not found after certbot run!"
    exit 1
fi

# Update Nginx configuration with enhanced SSL settings
log_info "Enhancing Nginx SSL configuration..."
cat > "$NGINX_CONFIG" << EOF
# COP CarGO Nginx Configuration with SSL
# Generated on $(date)

upstream cop_cargo_backend {
    server unix:/var/run/cop-cargo/gunicorn.sock fail_timeout=0;
}

# Rate limiting
limit_req_zone \$binary_remote_addr zone=api:10m rate=10r/s;
limit_req_zone \$binary_remote_addr zone=login:10m rate=5r/m;

# HTTP to HTTPS redirect
server {
    listen 80;
    listen [::]:80;
    server_name $DOMAIN www.$DOMAIN;

    # Allow Let's Encrypt challenges
    location /.well-known/acme-challenge/ {
        root /var/www/html;
    }

    # Redirect all other traffic to HTTPS
    location / {
        return 301 https://\$server_name\$request_uri;
    }
}

# HTTPS server
server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name $DOMAIN www.$DOMAIN;

    # SSL Configuration
    ssl_certificate /etc/letsencrypt/live/$DOMAIN/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/$DOMAIN/privkey.pem;
    ssl_trusted_certificate /etc/letsencrypt/live/$DOMAIN/chain.pem;

    # SSL Security Settings
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305:DHE-RSA-AES128-GCM-SHA256:DHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;
    ssl_session_tickets off;

    # OCSP Stapling
    ssl_stapling on;
    ssl_stapling_verify on;
    resolver 8.8.8.8 8.8.4.4 valid=300s;
    resolver_timeout 5s;

    # HSTS
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;

    # Security headers
    add_header X-Frame-Options "DENY" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Permissions-Policy "geolocation=(), microphone=(), camera=()" always;

    # Rate limiting for login
    location /accounts/login/ {
        limit_req zone=login burst=3 nodelay;
        proxy_pass http://cop_cargo_backend;
        include proxy_params;
    }

    # Rate limiting for API
    location /api/ {
        limit_req zone=api burst=20 nodelay;
        proxy_pass http://cop_cargo_backend;
        include proxy_params;
    }

    # Main application
    location / {
        proxy_pass http://cop_cargo_backend;
        include proxy_params;

        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 120s;
        proxy_read_timeout 120s;

        # Buffer settings
        proxy_buffering on;
        proxy_buffer_size 4k;
        proxy_buffers 8 4k;
        proxy_busy_buffers_size 8k;
    }

    # Static files
    location /static/ {
        alias /opt/cop-cargo-app/staticfiles/;
        expires 1y;
        add_header Cache-Control "public, immutable";
        access_log off;
    }

    # Media files
    location /media/ {
        alias /opt/cop-cargo-app/media/;
        expires 1M;
        add_header Cache-Control "public";
        access_log off;
    }

    # Health check endpoint (no rate limiting)
    location /health/ {
        proxy_pass http://cop_cargo_backend;
        include proxy_params;
        access_log off;
    }
}

# Proxy parameters
# Place this in /etc/nginx/proxy_params or include inline
EOF

# Create proxy_params if not exists
if [[ ! -f /etc/nginx/proxy_params ]]; then
    cat > /etc/nginx/proxy_params << 'EOF'
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Host $host;
proxy_set_header X-Forwarded-Port $server_port;
proxy_redirect off;
proxy_http_version 1.1;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection "upgrade";
proxy_cache_bypass $http_upgrade;
EOF
fi

# Test and reload Nginx
log_info "Testing Nginx configuration..."
nginx -t

log_info "Reloading Nginx..."
systemctl reload nginx

# Set up automatic certificate renewal
log_info "Setting up automatic certificate renewal..."
systemctl enable certbot.timer
systemctl start certbot.timer

# Test renewal (dry run)
log_info "Testing certificate renewal (dry run)..."
certbot renew --dry-run

# Verify HTTPS is working
log_info "Verifying HTTPS configuration..."
sleep 2
if curl -sSf -I "https://$DOMAIN" --max-time 10 > /dev/null 2>&1; then
    log_info "HTTPS is working correctly!"
else
    log_warn "HTTPS verification failed. Check manually: curl -I https://$DOMAIN"
fi

log_info ""
log_info "SSL configuration completed successfully!"
log_info ""
log_info "Certificate details:"
log_info "  Domain: $DOMAIN"
log_info "  Certificate: /etc/letsencrypt/live/$DOMAIN/fullchain.pem"
log_info "  Private key: /etc/letsencrypt/live/$DOMAIN/privkey.pem"
log_info "  Auto-renewal: Enabled (certbot.timer)"
log_info ""
log_info "Next steps:"
log_info "  1. Test the application: https://$DOMAIN"
log_info "  2. Run 07-post-deployment-checks.sh to verify deployment"
log_info "  3. Set up monitoring and backups"