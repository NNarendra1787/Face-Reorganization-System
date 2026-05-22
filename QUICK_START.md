# Quick Start Guide - Face Authentication Docker Deployment

## ✅ Current Status: DEPLOYED & RUNNING

**Container**: `face_auth_docker`  
**Status**: Healthy  
**Access**: http://localhost:5000  
**Platform**: WSL Ubuntu 22.04  

---

## 🚀 Quick Commands

### Start the Application
```powershell
wsl -d Ubuntu-22.04 -- bash -c "cd '/mnt/d/Nilesh/Download Folder Nilesh/MFA Updated' && docker-compose up -d"
```

### Stop the Application
```powershell
wsl -d Ubuntu-22.04 -- bash -c "cd '/mnt/d/Nilesh/Download Folder Nilesh/MFA Updated' && docker-compose down"
```

### View Live Logs
```powershell
wsl -d Ubuntu-22.04 -- docker logs -f face_auth_docker
```

### Check Status
```powershell
wsl -d Ubuntu-22.04 -- docker ps
```

### Rebuild Image (after code changes)
```powershell
wsl -d Ubuntu-22.04 -- bash -c "cd '/mnt/d/Nilesh/Download Folder Nilesh/MFA Updated' && docker-compose build --no-cache"
```

---

## 📊 System Information

| Component | Details |
|-----------|---------|
| **Docker Version** | 29.0.1 |
| **Docker Compose** | 1.29.2 |
| **Python** | 3.10-slim |
| **Base Image** | python:3.10-slim |
| **App Port** | 5000 |
| **WSL Distribution** | Ubuntu-22.04 |
| **Gunicorn Workers** | 2 |

---

## 📁 Key Files

| File | Purpose |
|------|---------|
| **Dockerfile** | Container build configuration (multi-stage) |
| **docker-compose.yml** | Service orchestration |
| **.dockerignore** | Build optimization |
| **app.py** | Flask application entry point |
| **db.py** | Database connectivity (PyMySQL) |
| **requirements.txt** | Python dependencies |

---

## 🔍 Health Monitoring

### Container Health
```powershell
wsl -d Ubuntu-22.04 -- docker inspect face_auth_docker --format='{{.State.Health.Status}}'
```

### Resource Usage
```powershell
wsl -d Ubuntu-22.04 -- docker stats face_auth_docker
```

### Container Details
```powershell
wsl -d Ubuntu-22.04 -- docker inspect face_auth_docker
```

---

## 📦 Installed ML Models

The application includes the following pre-trained models:
- **arcface.onnx** - Face embedding extraction
- **fasnet.onnx** - Face anti-spoofing detection
- **modelrgb.onnx** - RGB image processing

All models are loaded automatically on startup.

---

## 🛠️ Troubleshooting

### Container won't start
1. **Check logs**: `docker logs face_auth_docker`
2. **Review errors**: Look for missing files or dependencies
3. **Verify models**: Ensure `/models/*.onnx` files exist

### Port already in use
Change port mapping in `docker-compose.yml`:
```yaml
ports:
  - "5001:5000"  # Change 5000 to any available port
```

### Memory issues
Increase Docker memory allocation in WSL config and restart.

### Database connection issues  
The current setup doesn't require external MySQL. To add MySQL:
1. Uncomment `mysql-db` service in `docker-compose.yml`
2. Set environment variables for `DB_HOST`, `DB_USER`, `DB_PASSWORD`

---

## 📝 Important Notes

1. **First Run**: Initial startup takes 30-45 seconds as models are loaded
2. **Workers**: Two Gunicorn workers are configured for balanced performance
3. **Persistence**: Database volume is at `./database/`
4. **Models**: Located in `./models/` and mounted read-only
5. **Logs**: Accessible via `docker logs face_auth_docker`

---

## 🔗 Next Steps

1. **Monitor Application**: `docker logs -f face_auth_docker`
2. **Test Endpoints**: Visit http://localhost:5000
3. **Update Code**: Make changes, rebuild with `docker-compose build --no-cache`
4. **Production Setup**: See [DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md) for production notes

---

## 📞 Support

For detailed information, see:
- **Deployment Guide**: [DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md)
- **Docker Logs**: `wsl -d Ubuntu-22.04 -- docker logs face_auth_docker`
- **Container Inspect**: `wsl -d Ubuntu-22.04 -- docker inspect face_auth_docker`

---

**Last Updated**: 2026-02-26  
**Status**: ✅ Production Ready
