# ==================================================
# config/__init__.py - Configuration centralisée V3
# Exports pour rétrocompatibilité
# ==================================================

# Imports depuis config/base.py
from config.base import (
    score_config,
    ScoreConfig,
    load_translations,
    get_text,
    DEFAULT_LANGUAGE,
    AVAILABLE_LANGUAGES
)

# Charger les traductions pour créer le dict multi-langue
from config.translations_en import translations as translations_en
from config.translations_fr import translations as translations_fr
from config.translations_ar import translations as translations_ar

# Dict unifié pour rétrocompatibilité (utilisé par app.py et modules)
translations = {
    "en": translations_en,
    "fr": translations_fr,
    "ar": translations_ar
}

# Colonnes EGRA/EGMA (pour rétrocompatibilité)
egra_columns = ["clpm", "phoneme", "sound_word", "cwpm", "listening", "orf", "comprehension"]
egma_columns = ["number_id", "discrimin", "missing_number", "addition", "subtraction", "problems"]

# Language manager complet (rétrocompatibilité avec language_utils.py)
class LanguageManager:
    def __init__(self):
        self._current = DEFAULT_LANGUAGE
    
    @property
    def current_language(self):
        """Propriété pour accès compatible avec language_utils.py"""
        return self._current
    
    @property
    def current(self):
        """Alias pour rétrocompatibilité"""
        return self._current
    
    def set_language(self, lang: str):
        if lang in AVAILABLE_LANGUAGES:
            self._current = lang
    
    def change_language(self, lang: str):
        """Alias pour language_utils.py"""
        self.set_language(lang)
    
    def get_translations(self):
        return translations.get(self._current, translations_en)
    
    def get_text(self, key: str, default: str = "") -> str:
        """Récupère une traduction par clé"""
        trans = self.get_translations()
        return trans.get(key, default)
    
    def format_number(self, number, decimal_places: int = 2) -> str:
        """Formate un nombre selon la locale"""
        if number is None:
            return "N/A"
        try:
            return f"{float(number):,.{decimal_places}f}"
        except (ValueError, TypeError):
            return str(number)
    
    def format_percentage(self, value) -> str:
        """Formate une valeur en pourcentage"""
        if value is None:
            return "N/A"
        try:
            return f"{float(value) * 100:.1f}%"
        except (ValueError, TypeError):
            return str(value)
    
    def format_date(self, date, short: bool = False) -> str:
        """Formate une date selon la locale"""
        if date is None:
            return "N/A"
        try:
            if short:
                return date.strftime("%d/%m/%Y")
            return date.strftime("%d %B %Y")
        except AttributeError:
            return str(date)

language_manager = LanguageManager()

__all__ = [
    "translations",
    "AVAILABLE_LANGUAGES", 
    "DEFAULT_LANGUAGE",
    "score_config",
    "ScoreConfig",
    "load_translations",
    "get_text",
    "egra_columns",
    "egma_columns",
    "language_manager"
]
