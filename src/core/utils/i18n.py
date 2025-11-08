"""i18n module for internationalization and prompt template management.

Simplified version based on CrewAI's i18n system.
All prompts, errors, and text slices are stored in JSON files for easy modification.
"""

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class I18N:
    """Internationalization handler for prompt templates and messages."""
    
    def __init__(self, language: str = "en"):
        """Initialize i18n with specified language.
        
        Args:
            language: Language code (default: "en")
        """
        self.language = language
        self._translations = self._load_translations()
    
    def _load_translations(self) -> dict[str, Any]:
        """Load translation file for the specified language.
        
        Returns:
            Dictionary containing all translations
            
        Raises:
            FileNotFoundError: If translation file doesn't exist
            json.JSONDecodeError: If translation file is invalid JSON
        """
        # Get translations directory (sibling to utils/)
        translations_dir = Path(__file__).parent.parent / "translations"
        file_path = translations_dir / f"{self.language}.json"
        
        if not file_path.exists():
            raise FileNotFoundError(
                f"Translation file not found: {file_path}. "
                f"Please create {self.language}.json in the translations directory."
            )
        
        try:
            with open(file_path, encoding="utf-8") as f:
                translations = json.load(f)
            logger.debug(f"Loaded translations for language: {self.language}")
            return translations
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in translation file {file_path}: {e}")
            raise
    
    def slice(self, key: str) -> str:
        """Get a prompt slice/template.
        
        Args:
            key: Key for the slice in the translations file
            
        Returns:
            The template string from slices section
            
        Example:
            >>> i18n = I18N()
            >>> template = i18n.slice("role_playing")
            >>> prompt = template.format(role="Developer", goal="Build apps", backstory="10 years exp")
        """
        slices = self._translations.get("slices", {})
        template = slices.get(key, "")
        
        if not template:
            logger.warning(f"Slice '{key}' not found in {self.language}.json")
        
        return template
    
    def error(self, key: str) -> str:
        """Get an error message template.
        
        Args:
            key: Key for the error in the translations file
            
        Returns:
            The error message template from errors section
            
        Example:
            >>> i18n = I18N()
            >>> error_msg = i18n.error("validation_error")
            >>> formatted = error_msg.format(guardrail_result_error="Invalid JSON", task_output="bad data")
        """
        errors = self._translations.get("errors", {})
        template = errors.get(key, "")
        
        if not template:
            logger.warning(f"Error message '{key}' not found in {self.language}.json")
        
        return template
    
    def get(self, section: str, key: str) -> str:
        """Get a value from any section of translations.
        
        Args:
            section: Section name (e.g., "slices", "errors", "tools")
            key: Key within that section
            
        Returns:
            The template string from the specified section
        """
        section_data = self._translations.get(section, {})
        template = section_data.get(key, "")
        
        if not template:
            logger.warning(f"Key '{key}' not found in section '{section}' of {self.language}.json")
        
        return template
    
    def has_slice(self, key: str) -> bool:
        """Check if a slice exists.
        
        Args:
            key: Slice key to check
            
        Returns:
            True if slice exists, False otherwise
        """
        return key in self._translations.get("slices", {})
    
    def has_error(self, key: str) -> bool:
        """Check if an error message exists.
        
        Args:
            key: Error key to check
            
        Returns:
            True if error exists, False otherwise
        """
        return key in self._translations.get("errors", {})

