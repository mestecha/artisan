"""Task configuration loader.

Loads and validates task configurations from tasks.yaml files.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

try:
    from ..task import TaskConfig
except ImportError:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from task import TaskConfig

logger = logging.getLogger(__name__)


class TaskLoader:
    """Load and validate task configurations from YAML."""
    
    @staticmethod
    def load(
        path: Path,
        pydantic_models: dict[str, type[BaseModel]] | None = None
    ) -> dict[str, TaskConfig]:
        """Load tasks from YAML file.
        
        Args:
            path: Path to tasks.yaml file
            pydantic_models: Optional dict mapping model names to Pydantic classes
            
        Returns:
            Dictionary mapping task IDs to TaskConfig instances
            
        Raises:
            FileNotFoundError: If YAML file doesn't exist
            ValueError: If configuration is invalid
            
        Example:
            >>> models = {"ERDModel": ERDModel}
            >>> tasks = TaskLoader.load(Path("config/tasks.yaml"), models)
            >>> extract_task = tasks["extract_entities"]
            >>> extract_task.output_pydantic
            <class 'ERDModel'>
        """
        if not path.exists():
            raise FileNotFoundError(f"Tasks configuration not found: {path}")
        
        logger.info(f"Loading tasks from {path}")
        
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        
        if not data:
            raise ValueError(f"Empty tasks configuration: {path}")
        
        pydantic_models = pydantic_models or {}
        tasks = {}
        
        for task_id, config in data.items():
            # Validate required fields
            required = ["description", "expected_output", "agent"]
            for field_name in required:
                if field_name not in config:
                    raise ValueError(
                        f"Task '{task_id}' missing required field: {field_name}"
                    )
            
            # Resolve Pydantic model if specified
            pydantic_model = None
            pydantic_name = config.get("output_pydantic")
            if pydantic_name:
                if pydantic_name not in pydantic_models:
                    raise ValueError(
                        f"Task '{task_id}' references unknown Pydantic model: '{pydantic_name}'. "
                        f"Available models: {list(pydantic_models.keys())}"
                    )
                pydantic_model = pydantic_models[pydantic_name]
                logger.debug(f"Task '{task_id}' using Pydantic model: {pydantic_name}")
            
            # Create task config
            tasks[task_id] = TaskConfig(
                id=task_id,
                description=config["description"].strip(),
                expected_output=config["expected_output"].strip(),
                agent_id=config["agent"],
                name=config.get("name"),
                context=config.get("context"),
                async_execution=config.get("async_execution", False),
                config=config.get("config"),
                callback=config.get("callback"),
                output_file=config.get("output_file"),
                create_directory=config.get("create_directory", False),
                output_json=config.get("output_json"),
                output_pydantic=pydantic_model,
                guardrail=config.get("guardrail"),
                guardrail_max_retries=config.get("guardrail_max_retries", 3),
                samples=config.get("samples"),
                markdown=config.get("markdown", False),
            )
            
            logger.debug(
                f"Loaded task '{task_id}': {config.get('name', 'Unnamed')} "
                f"(agent: {config['agent']}, "
                f"output_json: {config.get('output_json')}, "
                f"guardrail: {config.get('guardrail')})"
            )
        
        logger.info(f"Successfully loaded {len(tasks)} tasks")
        return tasks

