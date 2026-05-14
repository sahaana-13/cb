#!/bin/bash

# AWS EC2 Setup Script for CL-Main-Backend
# Run this script on your EC2 instance after connecting via SSH

set -e

echo "=========================================="
echo "CL-Main-Backend AWS Deployment Setup"
echo "=========================================="

# Update system
echo "Updating system packages..."
sudo apt update && sudo apt upgrade -y

# Install Python 3.11
echo "Installing Python 3.11..."
sudo apt install -y software-properties-common
sudo add-apt-repository ppa:deadsnakes/ppa -y
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3.11-dev python3-pip

# Install dependencies
echo "Installing system dependencies..."
sudo apt install -y \
    gcc \
    build-essential \
    libpq-dev \
    postgresql-client \
    nginx \
    git \
    supervisor

# Clone repository (if not already done)
echo "Setting up application directory..."
cd /home/ubuntu
if [ ! -d "CL-Main-Backend" ]; then
    echo "Enter your GitHub repository URL (or press Enter to skip if already cloned):"
    read REPO_URL
    if [ ! -z "$REPO_URL" ]; then
        git clone $REPO_URL
    fi
fi

cd CL-Main-Backend

# Create virtual environment
echo "Creating virtual environment..."
python3.11 -m venv venv
source venv/bin/activate

# Install Python packages
echo "Installing Python dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Create .env file
echo ""
echo "=========================================="
echo "Environment Configuration"
echo "=========================================="
echo "Creating .env file..."

if [ ! -f .env ]; then
    cat > .env << 'EOL'
# Database Configuration
DATABASE_URL=postgresql+asyncpg://username:password@your-rds-endpoint:5432/dbname

# Google OAuth
GOOGLE_CLIENT_ID=your_google_client_id
GOOGLE_CLIENT_SECRET=your_google_client_secret

# JWT Configuration
SECRET_KEY=your_secret_key_here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Frontend URLs
FRONTEND_URL=https://your-frontend-domain.com
CL_ADMIN_URL=https://your-admin-domain.com

# Mailjet (if used)
MAILJET_API_KEY=your_mailjet_api_key
MAILJET_SECRET_KEY=your_mailjet_secret_key

# Environment
ENVIRONMENT=production
EOL
    echo "⚠️  Please edit /home/ubuntu/CL-Main-Backend/.env with your actual credentials"
else
    echo "✓ .env file already exists"
fi

# Create systemd service
echo "Creating systemd service..."
sudo tee /etc/systemd/system/cl-backend.service > /dev/null << 'EOL'
[Unit]
Description=CL Main Backend API
After=network.target

[Service]
Type=notify
User=ubuntu
Group=ubuntu
WorkingDirectory=/home/ubuntu/CL-Main-Backend
Environment="PATH=/home/ubuntu/CL-Main-Backend/venv/bin"
ExecStart=/home/ubuntu/CL-Main-Backend/venv/bin/gunicorn api.main:app \
    --workers 4 \
    --worker-class uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8000 \
    --timeout 120 \
    --graceful-timeout 30 \
    --access-logfile - \
    --error-logfile - \
    --log-level info
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOL

# Configure Nginx
echo "Configuring Nginx..."
sudo tee /etc/nginx/sites-available/cl-backend > /dev/null << 'EOL'
upstream backend {
    server 127.0.0.1:8000;
}

server {
    listen 80;
    server_name _;
    client_max_body_size 10M;

    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;

    # Gzip compression
    gzip on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_types text/plain text/css text/xml text/javascript application/json application/javascript application/xml+rss;

    location / {
        proxy_pass http://backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    location /health {
        access_log off;
        proxy_pass http://backend;
    }
}
EOL

# Enable Nginx site
sudo ln -sf /etc/nginx/sites-available/cl-backend /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t

echo ""
echo "=========================================="
echo "Setup Complete!"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Edit .env file: nano /home/ubuntu/CL-Main-Backend/.env"
echo "2. Run migrations: source venv/bin/activate && alembic upgrade head"
echo "3. Start services:"
echo "   sudo systemctl daemon-reload"
echo "   sudo systemctl enable cl-backend"
echo "   sudo systemctl start cl-backend"
echo "   sudo systemctl restart nginx"
echo "4. Check status: sudo systemctl status cl-backend"
echo "5. View logs: sudo journalctl -u cl-backend -f"
echo ""
echo "For SSL (after setting up domain):"
echo "   sudo apt install certbot python3-certbot-nginx"
echo "   sudo certbot --nginx -d your-domain.com"
echo ""
