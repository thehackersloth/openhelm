# OpenHelm Raspberry Pi Image Build System
# Makefile for building all node images

.PHONY: all clean nav net nas ai help check-deps setup

# Configuration
SHELL := /bin/bash
BUILD_SCRIPT := build-scripts/build-base.sh
OUTPUT_DIR := output
BUILD_DIR := build

# Colors for output
RED := \033[0;31m
GREEN := \033[0;32m
YELLOW := \033[0;33m
BLUE := \033[0;34m
NC := \033[0m # No Color

# Default target
all: check-deps nav net nas ai
	@echo -e "$(GREEN)All images built successfully!$(NC)"
	@echo "Images available in: $(OUTPUT_DIR)/"
	@ls -lh $(OUTPUT_DIR)/*.img 2>/dev/null || true

# Help target
help:
	@echo "OpenHelm Raspberry Pi Image Build System"
	@echo ""
	@echo "Usage: make [target]"
	@echo ""
	@echo "Targets:"
	@echo "  all        Build all node images (default)"
	@echo "  nav        Build navigation node image"
	@echo "  net        Build network node image"
	@echo "  nas        Build NAS/storage node image"
	@echo "  ai         Build AI processing node image"
	@echo "  clean      Remove build artifacts"
	@echo "  clean-all  Remove build artifacts and output"
	@echo "  setup      Clone pi-gen and prepare build environment"
	@echo "  check-deps Check for required dependencies"
	@echo "  validate   Validate configuration files"
	@echo "  help       Show this help message"
	@echo ""
	@echo "Examples:"
	@echo "  make nav           # Build only navigation node"
	@echo "  make clean nav     # Clean and rebuild navigation node"
	@echo "  make -j2 nav net   # Build nav and net in parallel"

# Check dependencies
check-deps:
	@echo -e "$(BLUE)Checking dependencies...$(NC)"
	@command -v git >/dev/null 2>&1 || { echo -e "$(RED)git is required but not installed.$(NC)" >&2; exit 1; }
	@command -v docker >/dev/null 2>&1 || { echo -e "$(RED)docker is required but not installed.$(NC)" >&2; exit 1; }
	@echo -e "$(GREEN)All dependencies satisfied.$(NC)"

# Setup build environment
setup: check-deps
	@echo -e "$(BLUE)Setting up build environment...$(NC)"
	@mkdir -p $(OUTPUT_DIR)
	@mkdir -p $(BUILD_DIR)
	@chmod +x $(BUILD_SCRIPT)
	@chmod +x build-scripts/common/setup-common.sh
	@chmod +x nav-node/setup.sh
	@chmod +x net-node/setup.sh
	@chmod +x nas-node/setup.sh
	@chmod +x ai-node/setup.sh
	@$(BUILD_SCRIPT) --help > /dev/null
	@echo -e "$(GREEN)Build environment ready.$(NC)"

# Validate configuration files
validate:
	@echo -e "$(BLUE)Validating configuration files...$(NC)"
	@# Check JSON files
	@for f in nav-node/config/*.json; do \
		if [ -f "$$f" ]; then \
			python3 -m json.tool "$$f" > /dev/null 2>&1 || { \
				echo -e "$(RED)Invalid JSON: $$f$(NC)"; \
				exit 1; \
			}; \
			echo -e "$(GREEN)Valid: $$f$(NC)"; \
		fi; \
	done
	@# Check that all required files exist
	@for node in nav net nas ai; do \
		if [ ! -f "$${node}-node/packages.txt" ]; then \
			echo -e "$(RED)Missing: $${node}-node/packages.txt$(NC)"; \
			exit 1; \
		fi; \
		if [ ! -f "$${node}-node/setup.sh" ]; then \
			echo -e "$(RED)Missing: $${node}-node/setup.sh$(NC)"; \
			exit 1; \
		fi; \
	done
	@echo -e "$(GREEN)All configuration files valid.$(NC)"

# Build navigation node image
nav: setup
	@echo -e "$(BLUE)Building Navigation Node image...$(NC)"
	@$(BUILD_SCRIPT) nav
	@echo -e "$(GREEN)Navigation Node image built.$(NC)"

# Build network node image
net: setup
	@echo -e "$(BLUE)Building Network Node image...$(NC)"
	@$(BUILD_SCRIPT) net
	@echo -e "$(GREEN)Network Node image built.$(NC)"

# Build NAS node image
nas: setup
	@echo -e "$(BLUE)Building NAS Node image...$(NC)"
	@$(BUILD_SCRIPT) nas
	@echo -e "$(GREEN)NAS Node image built.$(NC)"

# Build AI node image
ai: setup
	@echo -e "$(BLUE)Building AI Node image...$(NC)"
	@$(BUILD_SCRIPT) ai
	@echo -e "$(GREEN)AI Node image built.$(NC)"

# Clean build artifacts
clean:
	@echo -e "$(YELLOW)Cleaning build artifacts...$(NC)"
	@$(BUILD_SCRIPT) --only 2>/dev/null || true
	@rm -rf $(BUILD_DIR)/pi-gen/work
	@rm -rf $(BUILD_DIR)/pi-gen/deploy
	@rm -rf $(BUILD_DIR)/pi-gen/stage-openhelm
	@echo -e "$(GREEN)Build artifacts cleaned.$(NC)"

# Clean everything including output
clean-all: clean
	@echo -e "$(YELLOW)Cleaning output directory...$(NC)"
	@rm -rf $(OUTPUT_DIR)/*
	@rm -rf $(BUILD_DIR)
	@echo -e "$(GREEN)All cleaned.$(NC)"

# Individual node image targets with dependencies
$(OUTPUT_DIR)/openhelm-nav-*.img: nav
$(OUTPUT_DIR)/openhelm-net-*.img: net
$(OUTPUT_DIR)/openhelm-nas-*.img: nas
$(OUTPUT_DIR)/openhelm-ai-*.img: ai

# Development targets
.PHONY: dev-nav dev-net dev-nas dev-ai

# Quick development builds (skip some pi-gen stages)
dev-nav:
	@echo -e "$(YELLOW)Development build: Navigation Node$(NC)"
	@SKIP_STAGES="stage3 stage4 stage5" $(BUILD_SCRIPT) nav

dev-net:
	@echo -e "$(YELLOW)Development build: Network Node$(NC)"
	@SKIP_STAGES="stage3 stage4 stage5" $(BUILD_SCRIPT) net

dev-nas:
	@echo -e "$(YELLOW)Development build: NAS Node$(NC)"
	@SKIP_STAGES="stage3 stage4 stage5" $(BUILD_SCRIPT) nas

dev-ai:
	@echo -e "$(YELLOW)Development build: AI Node$(NC)"
	@SKIP_STAGES="stage3 stage4 stage5" $(BUILD_SCRIPT) ai

# Test targets
.PHONY: test test-configs test-scripts

test: test-configs test-scripts
	@echo -e "$(GREEN)All tests passed.$(NC)"

test-configs: validate
	@echo -e "$(BLUE)Testing configuration files...$(NC)"
	@# Additional config tests can go here

test-scripts:
	@echo -e "$(BLUE)Testing shell scripts...$(NC)"
	@for script in build-scripts/*.sh build-scripts/common/*.sh *-node/setup.sh; do \
		if [ -f "$$script" ]; then \
			bash -n "$$script" || { \
				echo -e "$(RED)Syntax error in: $$script$(NC)"; \
				exit 1; \
			}; \
			echo -e "$(GREEN)Valid: $$script$(NC)"; \
		fi; \
	done

# Flash image to SD card (requires root)
.PHONY: flash-nav flash-net flash-nas flash-ai

flash-%: $(OUTPUT_DIR)/openhelm-%-*.img
	@if [ -z "$(DEVICE)" ]; then \
		echo -e "$(RED)Error: DEVICE not specified$(NC)"; \
		echo "Usage: make flash-nav DEVICE=/dev/sdX"; \
		exit 1; \
	fi
	@echo -e "$(YELLOW)WARNING: This will erase all data on $(DEVICE)$(NC)"
	@read -p "Are you sure? [y/N] " confirm && [ "$$confirm" = "y" ]
	@echo -e "$(BLUE)Flashing image to $(DEVICE)...$(NC)"
	@sudo dd if=$< of=$(DEVICE) bs=4M status=progress conv=fsync
	@sync
	@echo -e "$(GREEN)Flash complete.$(NC)"

# Docker targets for isolated builds
.PHONY: docker-build docker-shell

docker-build:
	@echo -e "$(BLUE)Building in Docker container...$(NC)"
	@docker run --rm -it --privileged \
		-v $(PWD):/workspace \
		-v /dev:/dev \
		-w /workspace \
		debian:bookworm \
		make all

docker-shell:
	@echo -e "$(BLUE)Starting Docker build shell...$(NC)"
	@docker run --rm -it --privileged \
		-v $(PWD):/workspace \
		-v /dev:/dev \
		-w /workspace \
		debian:bookworm \
		bash

# Version and info
.PHONY: version info

version:
	@echo "OpenHelm Image Build System v1.0"
	@echo "Build date: $$(date -u +%Y-%m-%d)"

info:
	@echo "OpenHelm Image Build System"
	@echo ""
	@echo "Node Types:"
	@echo "  nav - Navigation (OpenCPN, Signal K, PyPilot)"
	@echo "  net - Network (WiFi AP, DHCP, MQTT, Nginx)"
	@echo "  nas - Storage (Samba, NFS, InfluxDB, Grafana)"
	@echo "  ai  - AI Processing (Hailo, OpenCV, Object Detection)"
	@echo ""
	@echo "Directory Structure:"
	@echo "  build-scripts/  - Build scripts and common files"
	@echo "  nav-node/       - Navigation node configuration"
	@echo "  net-node/       - Network node configuration"
	@echo "  nas-node/       - NAS node configuration"
	@echo "  ai-node/        - AI node configuration"
	@echo "  build/          - Build working directory"
	@echo "  output/         - Generated images"
