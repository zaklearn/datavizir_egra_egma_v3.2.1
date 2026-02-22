# ==================================================
# config/base.py - Configuration centralisée
# Chargement score_ranges.json + helpers
# ==================================================

import json
from pathlib import Path
from typing import Dict, Any, List, Optional

# Chemin du fichier score_ranges
CONFIG_DIR = Path(__file__).parent
SCORE_RANGES_FILE = CONFIG_DIR / "score_ranges.json"


class ScoreConfig:
    """Gestionnaire des configurations de scores EGRA/EGMA"""
    
    _instance = None
    _config: Dict[str, Any] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._load_config()
        return cls._instance
    
    def _load_config(self):
        """Charge la configuration depuis JSON"""
        if SCORE_RANGES_FILE.exists():
            with open(SCORE_RANGES_FILE, 'r') as f:
                self._config = json.load(f)
        else:
            self._config = {"egra": {}, "egma": {}, "thresholds": {}}
    
    @property
    def egra_columns(self) -> List[str]:
        return list(self._config.get("egra", {}).keys())
    
    @property
    def egma_columns(self) -> List[str]:
        return list(self._config.get("egma", {}).keys())
    
    @property
    def all_columns(self) -> List[str]:
        return self.egra_columns + self.egma_columns
    
    def get_range(self, column: str) -> tuple:
        """Retourne (min, max) pour une colonne"""
        for category in ["egra", "egma"]:
            if column in self._config.get(category, {}):
                col_config = self._config[category][column]
                return (col_config.get("min", 0), col_config.get("max", 100))
        return (0, 100)
    
    def get_benchmark(self, column: str) -> Optional[float]:
        """Retourne le benchmark international pour une colonne"""
        for category in ["egra", "egma"]:
            if column in self._config.get(category, {}):
                return self._config[category][column].get("benchmark")
        return None
    
    def get_label(self, column: str) -> str:
        """Retourne le label lisible pour une colonne"""
        for category in ["egra", "egma"]:
            if column in self._config.get(category, {}):
                return self._config[category][column].get("label", column)
        return column
    
    def get_threshold(self, category: str, level: str) -> Optional[float]:
        """Retourne un seuil (ex: zero_score.critical)"""
        return self._config.get("thresholds", {}).get(category, {}).get(level)
    
    def get_all_benchmarks(self) -> Dict[str, float]:
        """Retourne tous les benchmarks"""
        benchmarks = {}
        for category in ["egra", "egma"]:
            for col, cfg in self._config.get(category, {}).items():
                if "benchmark" in cfg:
                    benchmarks[col] = cfg["benchmark"]
        return benchmarks
    
    def validate_score(self, column: str, value: float) -> bool:
        """Vérifie si une valeur est dans la plage valide"""
        min_val, max_val = self.get_range(column)
        return min_val <= value <= max_val


# Singleton instance
score_config = ScoreConfig()


# ==================== AVAILABLE LANGUAGES ====================

AVAILABLE_LANGUAGES = {
    "en": {"name": "English", "flag": "🇬🇧", "dir": "ltr"},
    "fr": {"name": "Français", "flag": "🇫🇷", "dir": "ltr"},
    "ar": {"name": "العربية", "flag": "🇲🇦", "dir": "rtl"},
}

DEFAULT_LANGUAGE = "en"


# ==================== TRANSLATIONS LOADER ====================

_translations_cache: Dict[str, Dict] = {}

def load_translations(language: str) -> Dict[str, Any]:
    """Charge les traductions pour une langue"""
    if language in _translations_cache:
        return _translations_cache[language]
    
    try:
        if language == "en":
            from config.translations_en import translations
        elif language == "fr":
            from config.translations_fr import translations
        elif language == "ar":
            from config.translations_ar import translations
        else:
            from config.translations_en import translations
        
        _translations_cache[language] = translations
        return translations
    except ImportError:
        # Fallback to English
        from config.translations_en import translations
        return translations


def get_text(key: str, language: str = "en", default: str = "") -> str:
    """Récupère un texte traduit"""
    translations = load_translations(language)
    return translations.get(key, default or key)
