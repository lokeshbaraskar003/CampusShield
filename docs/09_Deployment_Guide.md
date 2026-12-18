# Production Deployment Guide
## CampusShield - Smart Campus Visitor & Entry Portal

**Course:** Master of Computer Applications (MCA) Major Project  
**Department:** School of Computer and Information Sciences (SCIS)  
**Organisation:** University of Hyderabad  
**Authors:** Rishabh Omar (25MCMC27) & Lokesh Baraskar (25MCMC38)  
**Project Guide & Supervisor:** Dr. Naveen Nekuri Sir  
**Document Version:** 2.0 (Post-Execution & Verified)  
**Date:** November 2026  

---

## 1. Production Architecture Overview

The production deployment environment utilizes an Ubuntu Linux Server with Nginx acting as the front-facing reverse proxy handling HTTPS/SSL termination and serving static assets. Gunicorn acts as the WSGI server running Flask application workers, communicating with PostgreSQL.

```
[ User Browser ] ---> (HTTPS :443) ---> [ Nginx Reverse Proxy ]
                                                |
                                        (Unix Socket / Localhost :8000)
                                                v
                                        [ Gunicorn WSGI Server ]
                                                |
                                        (Python WSGI Call)
                                                v
                                        [ CampusShield Flask App ]
                                                |
                                        (SQLAlchemy Connection Pool)
                                                v
                                        [ PostgreSQL 14 Database ]
```

---

## 2. Server Provisioning & Package Installation

Run the following commands on your Ubuntu 22.04 LTS Server:

```bash
# Update System Packages
sudo apt update && sudo apt upgrade -y

# Install Core Dependencies
sudo apt install -y python3-pip python3-venv postgresql postgresql-contrib nginx git certbot python3-certbot-nginx
```

---

## 3. Database Setup (PostgreSQL)

```bash
# Switch to postgres user
sudo -u postgres psql

# Create Database and Security User
CREATE DATABASE campusshield_prod;
CREATE USER campus_admin WITH PASSWORD 'SecureProdPassword123!';
GRANT ALL PRIVILEGES ON DATABASE campusshield_prod TO campus_admin;
\q
```

---

## 4. Application Setup & Virtual Environment

```bash
# Clone Repository into Production Directory
cd /var/www
sudo git clone https://github.com/YOUR_USERNAME/CampusShield.git
cd CampusShield

# Create Virtual Environment & Install Dependencies
sudo python3 -m venv venv
sudo ./venv/bin/pip install --upgrade pip
sudo ./venv/bin/pip install -r requirements.txt

# Create Static Upload Directories with Correct Permissions
sudo mkdir -p app/static/uploads/photos app/static/uploads/id_cards app/static/uploads/qr_codes
sudo chown -R www-data:www-data app/static/uploads
sudo chmod -R 775 app/static/uploads
```

---

## 5. Environment Configuration (`.env`)

Create a production `.env` file inside `/var/www/CampusShield/`:

```env
FLASK_ENV=production
SECRET_KEY=9f8a3b7c2d1e5f0a8b4c6d2e1f3a5b7c
DATABASE_URL=postgresql://campus_admin:SecureProdPassword123!@localhost:5432/campusshield_prod
MAIL_SERVER=smtp.uohyd.ac.in
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=security-noreply@uohyd.ac.in
MAIL_PASSWORD=ProductionMailSecretKey
```

Initialize database tables and sample University data:
```bash
sudo ./venv/bin/python seed.py
```

---

## 6. Systemd Service Configuration (`campusshield.service`)

Create systemd service file `/etc/systemd/system/campusshield.service`:

```ini
[Unit]
Description=CampusShield Gunicorn Daemon
After=network.target postgresql.service

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/CampusShield
Environment="PATH=/var/www/CampusShield/venv/bin"
ExecStart=/var/www/CampusShield/venv/bin/gunicorn --workers 4 --bind 127.0.0.1:5000 run:app

[Install]
WantedBy=multi-user.target
```

Enable and start the service:
```bash
sudo systemctl daemon-reload
sudo systemctl start campusshield
sudo systemctl enable campusshield
```

---

## 7. Nginx Web Server Configuration

Create Nginx site configuration `/etc/nginx/sites-available/campusshield`:

```nginx
server {
    listen 80;
    server_name campusshield.uohyd.ac.in;

    location /static/ {
        alias /var/www/CampusShield/app/static/;
        expires 30d;
    }

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable site and restart Nginx:
```bash
sudo ln -s /etc/nginx/sites-available/campusshield /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

SSL Encryption with Let's Encrypt:
```bash
sudo certbot --nginx -d campusshield.uohyd.ac.in
```

---

## 8. Automated Data Archival Cron Job

To run the automated data retention engine daily at midnight:
```bash
sudo crontab -e
```
Add cron entry:
```cron
0 0 * * * /var/www/CampusShield/venv/bin/python -c "from app import create_app; app=create_app(); ctx=app.app_context(); ctx.push(); from app.services.archive_service import run_archival; run_archival()" >> /var/log/campusshield_archival.log 2>&1
```
