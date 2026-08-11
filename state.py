"""
Shared State Module
Centralized state management for JARVIS interaction mode and language.
This ensures a single source of truth across all modules.
"""

class SharedState:
    """Singleton class to manage shared application state."""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance.interaction_mode = "text"  # "text" or "voice"
            cls._instance.language = "en"  # "en" or "tr"
        return cls._instance
    
    @property
    def interaction_mode(self) -> str:
        """Current interaction mode: 'text' or 'voice'"""
        return self._interaction_mode
    
    @interaction_mode.setter
    def interaction_mode(self, value: str):
        """Set interaction mode"""
        if value in ["text", "voice"]:
            self._interaction_mode = value
            print(f"[STATE] interaction_mode={value}")
    
    @property
    def language(self) -> str:
        """Current language: 'en' or 'tr'"""
        return self._language
    
    @language.setter
    def language(self, value: str):
        """Set language"""
        if value in ["en", "tr"]:
            self._language = value
            print(f"[STATE] language={value}")


# Global instance for easy access
state = SharedState()
