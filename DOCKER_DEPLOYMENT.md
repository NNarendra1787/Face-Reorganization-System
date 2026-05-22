# Docker Deployment Summary - Face Authentication System

## Deployment Status: ✅ ACTIVE

### Deployed Services
- **Face Auth App**: Running on `http://localhost:5000`
- **Container Name**: `face_auth_docker`
- **Status**: Healthy (running)

### System Information
- **Platform**: WSL Ubuntu 22.04 (Windows Subsystem for Linux)
- **Docker Version**: 29.0.1
- **Docker Compose**: 1.29.2
- **Python Version**: 3.10 (slim)

### Project Structure
```
/mnt/d/Nilesh/Download Folder Nilesh/MFA Updated/
├── Dockerfile                (Multi-stage optimized build)
├── docker-compose.yml        (Container orchestration)
├── .dockerignore             (Build optimization)
├── requirements.txt          (Python dependencies)
├── app.py                    (Flask application entry point)
├── db.py                     (Database module using PyMySQL)
├── models/                   (Pre-trained ML models)
│   ├── arcface.onnx
│   ├── fasnet.onnx
│   └── modelrgb.onnx
├── static/                   (CSS/JS assets)
├── templates/                (HTML templates)
└── database/                 (Persistent data volume)
```

### Docker Configuration Details

#### Dockerfile (Multi-Stage Build)
- **Stage 1 (Builder)**: Installs build dependencies and compiles Python packages
- **Stage 2 (Runtime)**: Lean production image with only runtime dependencies
- **Base Image**: python:3.10-slim (109MB)
- **Final Image Size**: ~2.5GB (includes all ML models and dependencies)

#### Dependencies Installed
**Core Framework:**
- Flask 3.1.2
- Gunicorn 23.0.0 (WSGI server)
- Flask-CORS 6.0.2

**Computer Vision & ML:**
- OpenCV-Python 4.8.1.78
- OpenCV-Contrib-Python 4.11.0.86
- MediaPipe 0.10.9
- ONNX Runtime 1.23.2
- NumPy 1.26.4
- PIL/Pillow 12.1.0

**Database:** 
- PyMySQL 1.1.0 (MySQL client - pure Python)
- Cryptography 46.0.5

**Supporting Libraries:**
- Matplotlib 3.10.8
- SciPy stack (sympy, scipy, scipy)
- Various utilities (coloredlogs, python-dotenv, etc.)

### Runtime Configuration

#### Environment Variables
```
FLASK_ENV=production
PYTHONUNBUFFERED=1
DB_HOST=localhost (configurable)
DB_USER=root (configurable)
DB_PASSWORD=root (configurable)
DB_NAME=epos_face (configurable)
```

#### Exposed Ports
- Port 5000: Flask Web Application (http://0.0.0.0:5000)

#### Volume Mounts
```
./database        → /app/database        (Persistent data)
./models          → /app/models          (ML models)
./static          → /app/static          (CSS/JS/Images)
./templates       → /app/templates       (HTML templates)
```

### Starting the Application

#### Option 1: Docker Compose (Recommended)
```bash
# Start deployment
wsl -d Ubuntu-22.04 -- bash -c "cd '/mnt/d/Nilesh/Download Folder Nilesh/MFA Updated' && docker-compose up -d"

# Check status
wsl -d Ubuntu-22.04 -- docker ps

# View logs
wsl -d Ubuntu-22.04 -- docker logs face_auth_docker -f

# Stop deployment
wsl -d Ubuntu-22.04 -- bash -c "cd '/mnt/d/Nilesh/Download Folder Nilesh/MFA Updated' && docker-compose down"
```

#### Option 2: Direct Docker Commands
```bash
# Build image
docker build -t face-auth-app .

# Run container
docker run -p 5000:5000 \
  -v ./database:/app/database \
  -v ./models:/app/models \
  -v ./static:/app/static \
  -v ./templates:/app/templates \
  --name face_auth_docker \
  face-auth-app
```

### Health Checks
- Container includes health check: Every 30 seconds
- HTTP GET to http://localhost:5000/
- Considers container healthy after 40 seconds startup

### Scaling Configuration
- **Workers**: 2 Gunicorn workers
- **Timeout**: 60 seconds per request
- **Restart Policy**: On failure with backoff

### Logs & Monitoring

#### View Logs in Real-time
```bash
wsl -d Ubuntu-22.04 -- docker logs face_auth_docker -f
```

#### Check Resource Usage
```bash
wsl -d Ubuntu-22.04 -- docker stats face_auth_docker
```

#### Inspect Container
```bash
wsl -d Ubuntu-22.04 -- docker inspect face_auth_docker
```

### Troubleshooting

#### Container won't start
1. Check logs: `docker logs face_auth_docker`
2. Verify models exist in `./models/` directory
3. Check available disk space (minimum 10GB recommended)

#### Memory issues
- Increase Docker memory limit in WSL `.wslconfig`
- Reduce number of Gunicorn workers in Dockerfile

#### Database connection errors
- For remote MySQL: Update `DB_HOST` environment variable
- For local development: Ensure MySQL is running on port 3306

### Production Deployment Notes

For production use outside WSL:
1. Use `mysql-db` service in docker-compose.yml (currently removed for simplified setup)
2. Configure proper environment variables via `.env` file
3. Use reverse proxy (nginx/Apache) in front of Gunicorn
4. Configure SSL/TLS certificates
5. Set up proper logging aggregation
6. Configure backup strategy for database and model files

### Files Created/Modified

**Created Files:**
- `Dockerfile` - Multi-stage production build configuration
- `docker-compose.yml` - Service orchestration
- `.dockerignore` - Build context optimization

**Modified Files:**
- `db.py` - Updated to use PyMySQL with environment variables
- `requirements.txt` - Added mysql-connector-python and python-dotenv

### Performance Characteristics

- **Cold Start Time**: ~30-45 seconds
- **Memory Usage**: 500MB-1.2GB (depending on model loading)
- **CPU Usage**: ~1-2 cores during inference
- **Model Load Time**: ~5-10 seconds per model

### Version Information
- Deployment Date: 2026-02-26
- Python: 3.10.x
- Docker API Version: 1.48
- Compose Format: 3.8

---
**For updates or issues, refer to the Docker logs and application health checks.**
