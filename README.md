# Artisan Docker

Dockerized AI-powered code generation API with Flask, nginx, and supervisor on Alpine Linux.

## Quick Start

### 1. Setup Environment

```bash
# Run setup script
chmod +x scripts/setup.sh
./scripts/setup.sh

# Edit .env with your Azure credentials
nano .env
```

### 2. Build and Run

```bash
make build   # Build Docker image (~220MB)
make up      # Start containers
make test    # Test API
```

### 3. Access API

```bash
curl http://localhost:8080/health
curl http://localhost:8080/api/v1/categories
```

## API Endpoints

### Health Check
```bash
curl http://localhost:8080/health
```

Response:
```json
{
  "status": "ok",
  "service": "artisan-api",
  "version": "1.0.0"
}
```

### List Categories
```bash
curl http://localhost:8080/api/v1/categories
```

### Execute Workflow
```bash
curl -X POST http://localhost:8080/api/v1/execute \
  -H "Content-Type: application/json" \
  -d '{
    "use_case": "Build a todo app with users and tasks",
    "category": "web",
    "workflow": "workflow_1"
  }'
```

Response:
```json
{
  "success": true,
  "session_id": "abc123",
  "artifacts": {
    "erd_model": {...},
    "sql_output": "CREATE TABLE ..."
  },
  "output_path": "/outputs/web/workflow_1/abc123",
  "metadata": {
    "category": "web",
    "workflow": "workflow_1",
    "artifact_count": 2
  },
  "performance": 12.34
}
```

## Makefile Commands

```bash
make help      # Show all commands
make build     # Build Docker image
make up        # Start containers
make down      # Stop containers
make restart   # Restart containers
make logs      # View logs (follow)
make shell     # Access container shell
make test      # Run API tests
make status    # Show status
make clean     # Clean up everything
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `AZURE_API_KEY` | - | Azure OpenAI API key |
| `AZURE_API_BASE` | - | Azure OpenAI endpoint |
| `AZURE_API_VERSION` | - | API version |
| `ARTISAN_APP_PATH` | `/deploy/src` | Source code path |
| `ARTISAN_PORT` | `5001` | Gunicorn port |
| `FLASK_ENV` | `production` | Flask environment |

### Ports

- `8080` - External access (nginx)
- `5001` - Internal (gunicorn)

### Volumes

- `./outputs` - Generated artifacts (SQL schemas, XML layouts, etc.)
- `./logs` - nginx and supervisor logs

## Architecture

**Image Size:** 219MB

**Stack:**
- Base: Alpine Linux
- Web Server: nginx (reverse proxy)
- Process Manager: supervisor
- Application: Flask + gunicorn (4 workers)

**Multi-stage Build:**
1. Builder stage: Compiles Python packages with gcc/g++ (~260MB, discarded)
2. Runtime stage: Only compiled packages + nginx + supervisor (219MB final)

**Process Management:**
```
supervisord (PID 1)
  ├─ nginx:80 → gunicorn:5001
  └─ gunicorn (4 workers) → Flask app
```

**Key Optimization:** Build tools (gcc/g++) removed from runtime = 400MB saved

## Project Structure

```
docker/
├── Dockerfile              # Multi-stage Alpine build
├── docker-compose.yaml     # Container orchestration
├── requirements.txt        # Python dependencies
├── Makefile                # Common operations
├── app/
│   └── app.py             # Flask API
├── src/
│   ├── core/              # Core library
│   └── categories/        # Workflow categories
├── config/
│   ├── nginx.conf         # Nginx configuration
│   └── supervisord.conf   # Process management
├── scripts/
│   └── setup.sh           # Environment setup
└── test/
    └── test_api.sh        # API tests
```

<p align="left">
    <img src="imgs/docker_app_arq.png" alt="Docker Architecture" width="800"/>
</p>

## Development

### Adding New Workflows

1. Add workflow to `src/categories/[category]/workflow_X/`
2. Implement `main.py` with `kickoff()` function
3. Rebuild: `make build`
4. Categories are auto-discovered

### Debugging

```bash
# Access container
make shell

# Check processes
supervisorctl status

# View logs
make logs

# Test Flask directly
cd /deploy/app
python app.py
```

### Adjust Workers

Edit `config/supervisord.conf`:
```conf
command=/opt/venv/bin/gunicorn app:app --workers 8 ...
```

## Troubleshooting

### Container won't start
```bash
make logs
# Check supervisord status
docker exec artisan-api supervisorctl status
```

### API not responding
```bash
make status
curl http://localhost:8080/health
make logs
```

### Port already in use
Edit `docker-compose.yaml`:
```yaml
ports:
  - "9090:80"  # Use different port
```

### Workflow execution fails
- Verify Azure credentials in `.env`
- Check `src/categories/` structure
- View logs: `make logs`

## Testing

### Run All Tests
```bash
make test
```

### Manual Testing
```bash
./test/test_api.sh
# Or with custom URL
./test/test_api.sh http://production-server:8080
```

## Monitoring

### Logs
```bash
make logs                                          # All logs
docker compose logs -f artisan-api                 # Specific service
docker exec artisan-api supervisorctl tail gunicorn  # Gunicorn only
```

### Health Check
Docker includes automatic health checks:
- Interval: 30s
- Timeout: 10s
- Retries: 3

## Performance

- **Workers:** 4 (adjustable)
- **Timeout:** 600s for long workflows
- **Max Body Size:** 10MB
- **Connections:** nginx optimized for concurrency

## Security

- Container runs as root (required for nginx/supervisor)
- Minimal attack surface (Alpine + essential packages only)
- No SSH daemon
- Health checks for monitoring
- Logs to stdout/stderr

## Maintenance

### Clean Up
```bash
make clean           # Remove containers, volumes, outputs
docker system prune  # Clean Docker system
```

### Update Dependencies
```bash
# Edit requirements.txt
# Rebuild and restart
make build
make restart
```

## License

See main project license.
