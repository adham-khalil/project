#!/usr/bin/env python3
"""
Docker-based Agent Runner
Spawns each agent in an isolated Docker container with its own git clone
"""

import subprocess
import sys
import time
from pathlib import Path
from typing import Dict

PROJECT_ROOT = Path(__file__).parent.parent.resolve()
DOCKER_IMAGE = "pdr-agent:latest"
GIT_REPO_URL = "https://github.com/adham-khalil/pdr-agentic.git"


def build_agent_image():
    """Build the Docker image for agents if it doesn't exist."""
    # Check if image exists
    result = subprocess.run(
        ["docker", "images", "-q", DOCKER_IMAGE],
        capture_output=True,
        text=True
    )

    if not result.stdout.strip():
        print(f"Building Docker image {DOCKER_IMAGE}...")
        subprocess.run(
            ["docker", "build", "-f", "orchestrator/Dockerfile.agent", "-t", DOCKER_IMAGE, "."],
            cwd=PROJECT_ROOT,
            check=True
        )
        print(f"✅ Image {DOCKER_IMAGE} built successfully")
    else:
        print(f"✅ Image {DOCKER_IMAGE} already exists")


def spawn_containerized_agent(task: Dict) -> str:
    """Spawn an agent in a Docker container."""
    task_number = task['task_number']
    container_name = f"pdr-agent-{task_number.lower()}-{int(time.time())}"

    # Build image if needed
    build_agent_image()

    # Prepare Docker run command
    cmd = [
        "docker", "run",
        "--name", container_name,
        "--rm",  # Auto-remove container when done
        "-d",    # Detached mode

        # Mount AWS credentials (read-only)
        "-v", f"{Path.home()}/.aws:/root/.aws:ro",

        # Mount shared state directory for task updates
        "-v", f"{PROJECT_ROOT}/orchestrator/state:/workspace/orchestrator/state",

        # Mount logs directory
        "-v", f"{PROJECT_ROOT}/logs:/workspace/logs",

        # Set environment variables
        "-e", f"GIT_REPO_URL={GIT_REPO_URL}",
        "-e", "AWS_REGION=us-east-1",

        # Image and command
        DOCKER_IMAGE,
        task_number
    ]

    print(f"🐳 Starting container: {container_name}")
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    container_id = result.stdout.strip()

    print(f"✅ Container started: {container_id[:12]}")
    return container_id


def cleanup_finished_containers():
    """Remove stopped agent containers."""
    result = subprocess.run(
        ["docker", "ps", "-a", "-q", "-f", "name=pdr-agent-", "-f", "status=exited"],
        capture_output=True,
        text=True
    )

    container_ids = result.stdout.strip().split('\n')
    container_ids = [cid for cid in container_ids if cid]

    if container_ids:
        subprocess.run(["docker", "rm"] + container_ids, check=False)
        print(f"🧹 Cleaned up {len(container_ids)} finished containers")


def list_active_containers():
    """List currently running agent containers."""
    result = subprocess.run(
        ["docker", "ps", "-f", "name=pdr-agent-", "--format", "{{.Names}}"],
        capture_output=True,
        text=True
    )

    containers = result.stdout.strip().split('\n')
    containers = [c for c in containers if c]
    return containers


if __name__ == "__main__":
    if len(sys.argv) > 1:
        if sys.argv[1] == "build":
            build_agent_image()
        elif sys.argv[1] == "list":
            containers = list_active_containers()
            print(f"Active containers: {len(containers)}")
            for c in containers:
                print(f"  - {c}")
        elif sys.argv[1] == "cleanup":
            cleanup_finished_containers()
        else:
            print("Usage: docker_agent_runner.py [build|list|cleanup]")
    else:
        print("Usage: docker_agent_runner.py [build|list|cleanup]")
        sys.exit(1)
