.PHONY: help build up down restart logs shell test clean status

# Default target
.DEFAULT_GOAL := help

help:  ## Show this help message
	@echo "Common Commands:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'
	@echo ""

build:  ## Build Docker image
	@echo "Building Docker image..."
	docker compose build

up:  ## Start containers
	@echo "Starting containers..."
	docker compose up -d
	@echo "Waiting for services to be ready..."
	@sleep 5
	@echo "Checking health..."
	@curl -s http://localhost:8080/health | python3 -m json.tool 2>/dev/null || echo "⚠️  Service not ready yet"

down:  ## Stop containers
	@echo "Stopping containers..."
	docker compose down

restart: down up  ## Restart containers

logs:  ## View container logs (follow mode)
	docker compose logs -f

shell:  ## Access container shell
	docker compose exec artisan-api sh

test:  ## Run basic API tests
	@./test/test_api.sh

clean:  ## Clean up containers, volumes, and outputs
	@echo "Cleaning up..."
	docker compose down -v
	@rm -rf outputs/* logs/* 2>/dev/null || true
	@echo "✓ Cleanup complete"

status:  ## Show container and service status
	@echo "Container Status:"
	@docker compose ps
	@echo ""
	@echo "Supervisord Status:"
	@docker compose exec artisan-api supervisorctl status 2>/dev/null || echo "⚠️  Container not running"

