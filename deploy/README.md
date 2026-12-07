# COP CarGO Deployment Scripts for Debian 11

This directory contains a complete set of deployment scripts for deploying the COP CarGO Django application on a fresh Debian 11 (Bullseye) server.

## Scripts Overview

| Script | Description | Run As |
|--------|-------------|--------|
| `01-install-system-dependencies.sh` | Installs all system packages (Python, PostgreSQL, Redis, MongoDB, Nginx, etc.) | root |
| `02-setup-python-environment.sh` | Creates virtual environment and installs Python dependencies | app user |
| `03-configure-database.sh` | Sets up PostgreSQL database and user | root |
| `04-setup-application.sh` | Deploys Django app, runs migrations, collects static files | app user |
| `05-configure-services.sh` | Configures Nginx, Gunicorn (systemd), Supervisor | root |
| `06-configure-ssl.sh` | Obtains and configures Let's Encrypt SSL certificates | root |
| `07-post-deployment-checks.sh` | Comprehensive verification of deployment | root/app user |
| `08-backup-and-maintenance.sh` | Backup, restore, maintenance, and health check utilities | root |
| `deploy-all.sh` | Master script that runs all phases in sequence | root |

## Quick Start

### 1. Prepare the Server

```bash
# On a fresh Debian 11 server as root:
apt-get update && apt-get install -y git curl

# Clone the repository (or copy deploy folder)
git clone https://github.com/your-org/cop-cargo-app.git /opt/cop-cargo-app
cd /opt/cop-cargo-app/deploy
```

### 2. Configure Deployment Variables

```bash
# Set required environment variables
export DOMAIN="cop-cargo.com"
export EMAIL="admin@cop-cargo.com"
export REPO_URL="https://github.com/your-org/cop-cargo-app.git"
export BRANCH="main"
export APP_USER="cargo"
export APP_DIR="/opt/cop-cargo-app"

# Optional: Set database password (auto-generated if not set)
export DB_PASSWORD="your-secure-password"
```

### 3. Run Full Deployment

```bash
# Run the master deployment script
chmod +x deploy-all.sh
./deploy-all.sh
```

For unattended deployment:
```bash
AUTO_YES=true ./deploy-all.sh
```

## Manual Step-by-Step Deployment

If you prefer to run each phase manually:

```bash
# Phase 1: System dependencies (as root)
./01-install-system-dependencies.sh

# Phase 2: Database (as root)
./03-configure-database.sh

# Phase 3: Python environment (as app user)
sudo -u cargo ./02-setup-python-environment.sh

# Phase 4: Application (as app user)
sudo -u cargo ./04-setup-application.sh

# Phase 5: Services (as root)
./05-configure-services.sh

# Phase 6: SSL (as root)
./06-configure-ssl.sh

# Phase 7: Verification (as root)
./07-post-deployment-checks.sh
```

## Post-Deployment

### Environment Configuration

Edit the production environment file:
```bash
vim /opt/cop-cargo-app/.env.production
```

Required updates:
- `DJANGO_SECRET_KEY` - Generate with: `python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`
- `BREVO_API_KEY` - Brevo v3 API key; `DEFAULT_FROM_EMAIL` - a sender verified in Brevo (password reset and notification emails)
- Any other service-specific credentials

### Service Management

```bash
# Check service status
systemctl status cop-cargo-gunicorn
systemctl status nginx
systemctl status postgresql
systemctl status redis
systemctl status mongod

# Restart application
systemctl restart cop-cargo-gunicorn

# View logs
journalctl -u cop-cargo-gunicorn -f
tail -f /var/log/cop-cargo/gunicorn-error.log
tail -f /var/log/nginx/error.log
```

### Backup and Maintenance

```bash
# Run full backup
/opt/cop-cargo-app/deploy/08-backup-and-maintenance.sh backup

# Health check
/opt/cop-cargo-app/deploy/08-backup-and-maintenance.sh health

# Run maintenance tasks
/opt/cop-cargo-app/deploy/08-backup-and-maintenance.sh maintenance

# Renew SSL certificates
/opt/cop-cargo-app/deploy/08-backup-and-maintenance.sh renew-ssl
```

### Automated Backups (Cron)

Add to root's crontab:
```bash
# Daily backup at 2 AM
0 2 * * * /opt/cop-cargo-app/deploy/08-backup-and-maintenance.sh backup

# Weekly maintenance at 3 AM Sunday
0 3 * * 0 /opt/cop-cargo-app/deploy/08-backup-and-maintenance.sh maintenance

# Health check every 15 minutes
*/15 * * * * /opt/cop-cargo-app/deploy/08-backup-and-maintenance.sh health || echo "Health check failed" | mail -s "COP CarGO Health Alert" admin@cop-cargo.com
```

## Architecture

```
Internet → Nginx (80/443) → Gunicorn (unix socket) → Django App
                    ↓
              Static/Media Files
                    ↓
            PostgreSQL (primary DB)
            Redis (cache/sessions)
            MongoDB (sessions/logs)
```

## Security Features

- **SSL/TLS**: Let's Encrypt certificates with auto-renewal
- **HSTS**: Strict Transport Security headers
- **Security Headers**: X-Frame-Options, CSP, Referrer-Policy, etc.
- **Rate Limiting**: Login and API endpoint protection
- **Database**: Dedicated user with minimal privileges
- **File Permissions**: Proper ownership and permissions
- **Firewall**: Configure UFW (not included, see below)

## Firewall Configuration (Recommended)

```bash
# Install UFW
apt-get install -y ufw

# Configure rules
ufw default deny incoming
ufw default allow outgoing
ufw allow ssh
ufw allow 80/tcp
ufw allow 443/tcp

# Enable
ufw enable
```

## Monitoring Recommendations

1. **Prometheus + Grafana** for metrics
2. **Sentry** for error tracking
3. **Uptime monitoring** (UptimeRobot, Pingdom)
4. **Log aggregation** (ELK stack, Loki)
5. **Database monitoring** (pg_stat_statements)

## Troubleshooting

### Common Issues

1. **Gunicorn won't start**
   ```bash
   journalctl -u cop-cargo-gunicorn -n 50
   # Check: permissions, virtual env, settings module, database connection
   ```

2. **Nginx 502 Bad Gateway**
   ```bash
   # Check if Gunicorn socket exists
   ls -la /var/run/cop-cargo/gunicorn.sock
   # Check Gunicorn logs
   journalctl -u cop-cargo-gunicorn -f
   ```

3. **Database connection failed**
   ```bash
   # Test connection
   PGPASSWORD=$DB_PASSWORD psql -h localhost -U cargo_user -d cop_cargo_db
   # Check PostgreSQL logs
   tail -f /var/log/postgresql/postgresql-13-main.log
   ```

4. **SSL certificate issues**
   ```bash
   # Test renewal
   certbot renew --dry-run
   # Check certificate
   openssl x509 -in /etc/letsencrypt/live/cop-cargo.com/fullchain.pem -text -noout
   ```

### Log Locations

- Application: `/var/log/cop-cargo/`
- Nginx: `/var/log/nginx/`
- PostgreSQL: `/var/log/postgresql/`
- Redis: `/var/log/redis/`
- MongoDB: `/var/log/mongodb/`
- Systemd: `journalctl -u <service-name>`

## Customization

### Changing Python Version

Edit `02-setup-python-environment.sh`:
```bash
PYTHON_VERSION="python3.11"  # or python3.12
```

### Changing Worker Count

Edit `05-configure-services.sh` or set environment variable:
```bash
export WORKERS=8
./05-configure-services.sh
```

### Using Different Database

Modify `03-configure-database.sh` and `04-setup-application.sh` for MySQL/MariaDB.

## Requirements

- Fresh Debian 11 (Bullseye) server
- Root/sudo access
- Domain name with DNS A record pointing to server
- Minimum 2GB RAM (4GB+ recommended)
- Minimum 20GB disk space
- Ports 80, 443, 22 open

## Support

For issues with these deployment scripts, check:
1. Script logs and error messages
2. Service logs (journalctl, /var/log/)
3. Django check output: `python manage.py check --deploy`
4. This README troubleshooting section