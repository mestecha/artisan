"""Agent configuration loader.

Loads and validates agent configurations from agents.yaml files.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml

try:
    from ..agent import AgentConfig
except ImportError:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from agent import AgentConfig

logger = logging.getLogger(__name__)


class AgentLoader:
    """Load and validate agent configurations from YAML."""
    
    @staticmethod
    def load(path: Path) -> dict[str, AgentConfig]:
        """Load agents from YAML file.
        
        Args:
            path: Path to agents.yaml file
            
        Returns:
            Dictionary mapping agent IDs to AgentConfig instances
            
        Raises:
            FileNotFoundError: If YAML file doesn't exist
            ValueError: If configuration is invalid
            
        Example:
            >>> agents = AgentLoader.load(Path("config/agents.yaml"))
            >>> architect = agents["catalog_architect"]
            >>> architect.role
            "Data Model Architect"
        """
        if not path.exists():
            raise FileNotFoundError(f"Agents configuration not found: {path}")
        
        logger.info(f"Loading agents from {path}")
        
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        
        if not data:
            raise ValueError(f"Empty agents configuration: {path}")
        
        agents = {}
        for agent_id, config in data.items():
            # Validate required fields
            required = ["role", "goal", "backstory"]
            for field_name in required:
                if field_name not in config:
                    raise ValueError(
                        f"Agent '{agent_id}' missing required field: {field_name}"
                    )
            
            # Create agent config
            agents[agent_id] = AgentConfig(
                id=agent_id,
                role=config["role"].strip(),
                goal=config["goal"].strip(),
                backstory=config["backstory"].strip(),
                llm=config.get("llm"),
                max_iter=config.get("max_iter", 25),
                max_rpm=config.get("max_rpm"),
                max_execution_time=config.get("max_execution_time"),
                step_callback=config.get("step_callback"),
                max_retry_limit=config.get("max_retry_limit", 2),
            )
            
            logger.debug(
                f"Loaded agent '{agent_id}': {config['role']} "
                f"(max_rpm: {config.get('max_rpm')}, "
                f"max_execution_time: {config.get('max_execution_time')}s)"
            )
        
        logger.info(f"Successfully loaded {len(agents)} agents")
        return agents

