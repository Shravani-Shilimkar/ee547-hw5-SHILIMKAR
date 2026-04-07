#!/bin/bash
# EC2 User Data script — run once on first boot
# Installs Docker and starts the arxiv-api container

set -e

# Update and install Docker
apt-get update -y
apt-get install -y docker.io

# Enable and start Docker service
systemctl enable docker
systemctl start docker

# Add ubuntu user to docker group (avoids needing sudo)
usermod -aG docker ubuntu

echo "Bootstrap complete. Docker is ready."
