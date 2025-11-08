"""Output converter for transforming LLM responses to structured formats.

Adapted from CrewAI's converter.py, simplified for our use case.
Handles JSON extraction from markdown and Pydantic model validation.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Final

from pydantic import BaseModel, ValidationError

try:
    from ..llm import LLM
    from ..utils import PydanticSchemaParser
except ImportError:
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    from llm import LLM
    from utils import PydanticSchemaParser

logger = logging.getLogger(__name__)

# Regex pattern for extracting JSON from text
_JSON_PATTERN: Final[re.Pattern[str]] = re.compile(r"({.*})", re.DOTALL)
_JSON_BLOCK_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"```(?:json)?\s*(.*?)\s*```", re.DOTALL
)


class ConverterError(Exception):
    """Error raised when conversion fails."""
    
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class OutputConverter:
    """Convert LLM text output to structured formats (JSON/Pydantic).
    
    This class handles:
    - Extracting JSON from markdown code blocks
    - Validating against Pydantic models
    - Retry logic for conversion failures
    - Function calling support detection
    """
    
    def __init__(
        self,
        llm: LLM,
        model: type[BaseModel] | None,
        text: str,
        max_attempts: int = 3
    ):
        """Initialize converter.
        
        Args:
            llm: LLM instance (for potential re-prompting)
            model: Optional Pydantic model for validation
            text: Text to convert
            max_attempts: Maximum conversion retry attempts
        """
        self.llm = llm
        self.model = model
        self.text = text
        self.max_attempts = max_attempts
    
    def to_json(self) -> dict:
        """Convert text to JSON dict.
        
        Returns:
            Parsed JSON as dictionary
            
        Raises:
            ConverterError: If conversion fails after max attempts
        """
        # Ensure we have a string
        text = str(self.text) if not isinstance(self.text, str) else self.text
        
        # Try extracting from markdown code block first
        match = _JSON_BLOCK_PATTERN.search(text)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Try direct JSON parsing
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        
        # Try extracting JSON pattern from text (multiline)
        match = _JSON_PATTERN.search(text)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                pass
        
        raise ConverterError(
            f"Failed to extract valid JSON from output. "
            f"Output does not contain parseable JSON structure."
        )
    
    def to_pydantic(self, current_attempt: int = 1) -> BaseModel:
        """Convert text to Pydantic model.
        
        Args:
            current_attempt: Current retry attempt
            
        Returns:
            Validated Pydantic model instance
            
        Raises:
            ConverterError: If conversion fails after max attempts
        """
        if not self.model:
            raise ConverterError("No Pydantic model specified for conversion")
        
        try:
            # Try extracting JSON first
            json_data = self.to_json()
            
            # Validate against Pydantic model
            result = self.model.model_validate(json_data)
            logger.debug(f"Successfully converted to {self.model.__name__}")
            return result
            
        except ValidationError as e:
            if current_attempt < self.max_attempts:
                logger.warning(
                    f"Pydantic validation failed (attempt {current_attempt}/{self.max_attempts}): {e}"
                )
                return self.to_pydantic(current_attempt + 1)
            
            raise ConverterError(
                f"Failed to convert to Pydantic model {self.model.__name__} "
                f"after {self.max_attempts} attempts. Validation error: {e}"
            ) from e
            
        except ConverterError:
            # Re-raise converter errors
            raise
            
        except Exception as e:
            if current_attempt < self.max_attempts:
                logger.warning(
                    f"Conversion failed (attempt {current_attempt}/{self.max_attempts}): {e}"
                )
                return self.to_pydantic(current_attempt + 1)
            
            raise ConverterError(
                f"Failed to convert text to Pydantic model: {e}"
            ) from e

