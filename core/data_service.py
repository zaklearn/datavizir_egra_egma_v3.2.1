# ==================================================
# core/data_service.py - Unified Data Service
# Centralized data handling for all analyses
# ==================================================

import streamlit as st
import pandas as pd
import numpy as np
from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass, field
from enum import Enum

# Config
from config.base import load_translations


# ==================== CONSTANTS ====================

class AssessmentType(Enum):
    """Types d'évaluation"""
    EGRA = "egra"
    EGMA = "egma"
    BOTH = "both"


# Colonnes standard
EGRA_COLUMNS = ["clpm", "phoneme", "sound_word", "cwpm", "listening", "orf", "comprehension"]
EGMA_COLUMNS = ["number_id", "discrimin", "missing_number", "addition", "subtraction", "problems"]
DEMOGRAPHIC_COLUMNS = ["school", "stgender", "language", "ses", "home_support", "st_age"]
ID_COLUMNS = ["pupil_id", "student_id", "id"]

# Valeurs manquantes à filtrer
MISSING_VALUES = [-1, -99, 99, 999, -999]

# Aliases de colonnes (ancien → nouveau)
COLUMN_ALIASES = {
    "tot_phoneme": "phoneme",
    "tot_sound": "sound_word",
    "tot_listening": "listening",
    "tot_comprehension": "comprehension",
    "reading_fluency": "orf",
    "oral_reading_fluency": "orf",
    "letter_sounds": "clpm",
    "word_reading": "cwpm",
    "number_identification": "number_id",
    "discrimination": "discrimin",
    "quantity_discrimination": "discrimin",
    "missing_num": "missing_number",
    "word_problems": "problems",
}

# Valeurs genre standardisées
GENDER_MAPPINGS = {
    "boy": "male", "boys": "male", "male": "male", "m": "male", "1": "male",
    "girl": "female", "girls": "female", "female": "female", "f": "female", "2": "female",
    "garçon": "male", "garçons": "male", "fille": "female", "filles": "female",
}


# ==================== DATA STRUCTURES ====================

@dataclass
class DataProfile:
    """Profil des données chargées"""
    n_rows: int
    n_columns: int
    egra_columns: List[str]
    egma_columns: List[str]
    demographic_columns: List[str]
    missing_values_count: int
    schools: List[str]
    gender_distribution: Dict[str, int]
    has_raw_items: bool = False
    assessment_type: AssessmentType = AssessmentType.BOTH
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "n_rows": self.n_rows,
            "n_columns": self.n_columns,
            "egra_columns": self.egra_columns,
            "egma_columns": self.egma_columns,
            "schools_count": len(self.schools),
            "missing_values": self.missing_values_count,
            "has_raw_items": self.has_raw_items
        }


@dataclass
class FilteredData:
    """Résultat du filtrage des données"""
    df: pd.DataFrame
    original_count: int
    filtered_count: int
    removed_count: int
    filter_reasons: Dict[str, int] = field(default_factory=dict)
    
    @property
    def removal_rate(self) -> float:
        return self.removed_count / self.original_count if self.original_count > 0 else 0


# ==================== DATA SERVICE ====================

class DataService:
    """
    Service centralisé pour la gestion des données.
    Fournit: validation, nettoyage, filtrage, profiling.
    """
    
    def __init__(self, language: str = "en"):
        self.language = language
        self.t = load_translations(language)
        self._cache: Dict[str, Any] = {}
    
    # ==================== COLUMN DETECTION ====================
    
    def detect_columns(self, df: pd.DataFrame) -> Tuple[List[str], List[str], List[str]]:
        """
        Détecte les colonnes EGRA, EGMA et démographiques.
        Applique les aliases automatiquement.
        
        Returns:
            (egra_columns, egma_columns, demographic_columns)
        """
        # Normaliser les noms de colonnes
        df_cols = [c.lower().strip() for c in df.columns]
        col_map = {c.lower().strip(): c for c in df.columns}
        
        # Appliquer aliases
        for alias, canonical in COLUMN_ALIASES.items():
            if alias.lower() in df_cols and canonical.lower() not in df_cols:
                df_cols.append(canonical.lower())
                col_map[canonical.lower()] = col_map.get(alias.lower())
        
        # Détecter EGRA
        egra = [col_map[c.lower()] for c in EGRA_COLUMNS 
                if c.lower() in df_cols and col_map.get(c.lower()) in df.columns]
        
        # Détecter EGMA
        egma = [col_map[c.lower()] for c in EGMA_COLUMNS 
                if c.lower() in df_cols and col_map.get(c.lower()) in df.columns]
        
        # Détecter démographiques
        demo = [col_map[c.lower()] for c in DEMOGRAPHIC_COLUMNS 
                if c.lower() in df_cols and col_map.get(c.lower()) in df.columns]
        
        return egra, egma, demo
    
    def detect_raw_items(self, df: pd.DataFrame) -> Dict[str, List[str]]:
        """
        Détecte les colonnes d'items bruts pour Cronbach Alpha.
        
        Returns:
            Dict avec {task_name: [item_columns]}
        """
        raw_items = {}
        
        # Patterns d'items par tâche
        item_patterns = {
            "phoneme": ["phoneme", "Phoneme"],
            "sound_word": ["sound_word"],
            "listening": ["listening"],
            "reading_letters": ["reading_letters_", "letter_"],
            "word_identification": ["word_identification_", "word_id_"],
            "orf": ["orf_"],
            "comprehension": ["reading_comprehension_", "comprehension_"],
            "number_id": ["number_id_", "num_id_"],
            "addition": ["addition_", "add_"],
            "subtraction": ["subtraction_", "sub_"],
        }
        
        for task, patterns in item_patterns.items():
            items = []
            for col in df.columns:
                for pattern in patterns:
                    if pattern.lower() in col.lower() and any(c.isdigit() for c in col):
                        items.append(col)
                        break
            if items:
                raw_items[task] = sorted(items)
        
        return raw_items
    
    # ==================== DATA PROFILING ====================
    
    def profile(self, df: pd.DataFrame) -> DataProfile:
        """
        Génère un profil complet des données.
        """
        egra, egma, demo = self.detect_columns(df)
        raw_items = self.detect_raw_items(df)
        
        # Compter valeurs manquantes
        missing = 0
        for col in egra + egma:
            if col in df.columns:
                missing += df[col].isin(MISSING_VALUES).sum()
                missing += df[col].isna().sum()
        
        # Écoles
        schools = []
        if "school" in df.columns:
            schools = df["school"].dropna().unique().tolist()
        
        # Genre
        gender_dist = {}
        if "stgender" in df.columns:
            gender_dist = df["stgender"].value_counts().to_dict()
        
        # Type d'évaluation
        if egra and egma:
            assessment_type = AssessmentType.BOTH
        elif egra:
            assessment_type = AssessmentType.EGRA
        else:
            assessment_type = AssessmentType.EGMA
        
        return DataProfile(
            n_rows=len(df),
            n_columns=len(df.columns),
            egra_columns=egra,
            egma_columns=egma,
            demographic_columns=demo,
            missing_values_count=missing,
            schools=schools,
            gender_distribution=gender_dist,
            has_raw_items=len(raw_items) > 0,
            assessment_type=assessment_type
        )
    
    # ==================== DATA CLEANING ====================
    
    def clean_missing_values(self, 
                             df: pd.DataFrame,
                             columns: Optional[List[str]] = None,
                             method: str = "filter") -> FilteredData:
        """
        Nettoie les valeurs manquantes (-1, -99, etc.).
        
        Args:
            df: DataFrame source
            columns: Colonnes à nettoyer (None = toutes les colonnes score)
            method: "filter" (exclure lignes) ou "nan" (convertir en NaN)
            
        Returns:
            FilteredData avec données nettoyées
        """
        original_count = len(df)
        df_clean = df.copy()
        filter_reasons = {}
        
        # Colonnes à nettoyer
        if columns is None:
            egra, egma, _ = self.detect_columns(df)
            columns = egra + egma
        
        columns = [c for c in columns if c in df.columns]
        
        if method == "filter":
            # Filtrer les lignes avec valeurs manquantes
            mask = pd.Series([True] * len(df))
            
            for col in columns:
                col_mask = ~df[col].isin(MISSING_VALUES) & df[col].notna()
                removed = (~col_mask).sum()
                if removed > 0:
                    filter_reasons[col] = removed
                mask &= col_mask
            
            df_clean = df_clean[mask]
            
        elif method == "nan":
            # Convertir en NaN
            for col in columns:
                mask = df_clean[col].isin(MISSING_VALUES)
                if mask.any():
                    filter_reasons[col] = mask.sum()
                    df_clean.loc[mask, col] = np.nan
        
        return FilteredData(
            df=df_clean,
            original_count=original_count,
            filtered_count=len(df_clean),
            removed_count=original_count - len(df_clean),
            filter_reasons=filter_reasons
        )
    
    def normalize_gender(self, df: pd.DataFrame, column: str = "stgender") -> pd.DataFrame:
        """
        Normalise les valeurs de genre vers male/female.
        """
        if column not in df.columns:
            return df
        
        df_norm = df.copy()
        
        # Convertir en string et lowercase
        df_norm[column] = df_norm[column].astype(str).str.lower().str.strip()
        
        # Appliquer mappings
        df_norm[column] = df_norm[column].map(
            lambda x: GENDER_MAPPINGS.get(x, x)
        )
        
        # Filtrer valeurs invalides (9, unknown, etc.)
        valid_genders = ["male", "female"]
        df_norm = df_norm[df_norm[column].isin(valid_genders)]
        
        return df_norm
    
    def apply_column_aliases(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Applique les aliases de colonnes pour standardiser les noms.
        """
        df_aliased = df.copy()
        
        for alias, canonical in COLUMN_ALIASES.items():
            if alias in df.columns and canonical not in df.columns:
                df_aliased[canonical] = df_aliased[alias]
        
        return df_aliased
    
    # ==================== DATA FILTERING ====================
    
    def filter_by_school(self, 
                         df: pd.DataFrame, 
                         schools: List[str]) -> pd.DataFrame:
        """Filtre par écoles sélectionnées"""
        if "school" not in df.columns or not schools:
            return df
        return df[df["school"].isin(schools)]
    
    def filter_by_gender(self, 
                         df: pd.DataFrame, 
                         gender: str) -> pd.DataFrame:
        """Filtre par genre"""
        if "stgender" not in df.columns:
            return df
        return df[df["stgender"].astype(str).str.lower() == gender.lower()]
    
    def filter_outliers(self,
                        df: pd.DataFrame,
                        columns: List[str],
                        method: str = "iqr",
                        threshold: float = 1.5) -> FilteredData:
        """
        Filtre les outliers.
        
        Args:
            method: "iqr" (interquartile) ou "zscore"
            threshold: Multiplicateur IQR ou seuil Z-score
        """
        original_count = len(df)
        df_filtered = df.copy()
        filter_reasons = {}
        
        for col in columns:
            if col not in df.columns:
                continue
            
            if method == "iqr":
                Q1 = df[col].quantile(0.25)
                Q3 = df[col].quantile(0.75)
                IQR = Q3 - Q1
                lower = Q1 - threshold * IQR
                upper = Q3 + threshold * IQR
                mask = (df_filtered[col] >= lower) & (df_filtered[col] <= upper)
                
            elif method == "zscore":
                mean = df[col].mean()
                std = df[col].std()
                z_scores = np.abs((df_filtered[col] - mean) / std)
                mask = z_scores <= threshold
            
            removed = (~mask).sum()
            if removed > 0:
                filter_reasons[col] = removed
            df_filtered = df_filtered[mask]
        
        return FilteredData(
            df=df_filtered,
            original_count=original_count,
            filtered_count=len(df_filtered),
            removed_count=original_count - len(df_filtered),
            filter_reasons=filter_reasons
        )
    
    # ==================== DATA AGGREGATION ====================
    
    def aggregate_by_school(self,
                            df: pd.DataFrame,
                            columns: List[str],
                            agg_func: str = "mean") -> pd.DataFrame:
        """
        Agrège les données par école.
        
        Args:
            agg_func: "mean", "median", "std", "count"
        """
        if "school" not in df.columns:
            return pd.DataFrame()
        
        columns = [c for c in columns if c in df.columns]
        return df.groupby("school")[columns].agg(agg_func).reset_index()
    
    def aggregate_by_gender(self,
                            df: pd.DataFrame,
                            columns: List[str],
                            agg_func: str = "mean") -> pd.DataFrame:
        """Agrège les données par genre"""
        if "stgender" not in df.columns:
            return pd.DataFrame()
        
        # Normaliser d'abord
        df_norm = self.normalize_gender(df)
        columns = [c for c in columns if c in df_norm.columns]
        return df_norm.groupby("stgender")[columns].agg(agg_func).reset_index()
    
    # ==================== SCORE CALCULATIONS ====================
    
    def calculate_zero_scores(self,
                              df: pd.DataFrame,
                              columns: List[str]) -> pd.DataFrame:
        """
        Calcule le nombre et pourcentage de scores zéro par variable.
        """
        results = []
        
        for col in columns:
            if col not in df.columns:
                continue
            
            # Exclure valeurs manquantes
            valid_data = df[col][~df[col].isin(MISSING_VALUES) & df[col].notna()]
            
            total = len(valid_data)
            zeros = (valid_data == 0).sum()
            pct = (zeros / total * 100) if total > 0 else 0
            
            results.append({
                "variable": col,
                "total_students": total,
                "zero_scores": zeros,
                "percentage": round(pct, 2)
            })
        
        return pd.DataFrame(results)
    
    def calculate_descriptive_stats(self,
                                    df: pd.DataFrame,
                                    columns: List[str]) -> pd.DataFrame:
        """
        Calcule les statistiques descriptives.
        """
        columns = [c for c in columns if c in df.columns]
        
        # Nettoyer d'abord
        df_clean = df[columns].replace(MISSING_VALUES, np.nan)
        
        stats = df_clean.describe(percentiles=[.25, .5, .75, .9]).round(2)
        return stats
    
    # ==================== CONVENIENCE METHODS ====================
    
    def prepare_for_analysis(self,
                             df: pd.DataFrame,
                             clean_missing: bool = True,
                             normalize_gender: bool = True,
                             apply_aliases: bool = True) -> Tuple[pd.DataFrame, DataProfile]:
        """
        Prépare les données pour l'analyse.
        Pipeline standard de nettoyage.
        
        Returns:
            (df_cleaned, profile)
        """
        df_prepared = df.copy()
        
        # Appliquer aliases
        if apply_aliases:
            df_prepared = self.apply_column_aliases(df_prepared)
        
        # Normaliser genre
        if normalize_gender and "stgender" in df_prepared.columns:
            df_prepared = self.normalize_gender(df_prepared)
        
        # Nettoyer valeurs manquantes
        if clean_missing:
            result = self.clean_missing_values(df_prepared, method="nan")
            df_prepared = result.df
        
        # Profiler
        profile = self.profile(df_prepared)
        
        return df_prepared, profile
    
    def get_score_columns(self, df: pd.DataFrame) -> List[str]:
        """Retourne toutes les colonnes de scores disponibles"""
        egra, egma, _ = self.detect_columns(df)
        return egra + egma
    
    def validate_for_analysis(self,
                              df: pd.DataFrame,
                              analysis_type: str,
                              required_columns: Optional[List[str]] = None) -> Tuple[bool, List[str]]:
        """
        Valide que les données sont suffisantes pour une analyse.
        
        Returns:
            (is_valid, list_of_errors)
        """
        errors = []
        
        # Vérifier taille minimale
        if len(df) < 10:
            errors.append(f"Insufficient data: {len(df)} rows (minimum 10)")
        
        # Vérifier colonnes requises
        if required_columns:
            missing = [c for c in required_columns if c not in df.columns]
            if missing:
                errors.append(f"Missing required columns: {', '.join(missing)}")
        
        # Vérifier colonnes de scores
        egra, egma, _ = self.detect_columns(df)
        if not egra and not egma:
            errors.append("No assessment columns (EGRA/EGMA) found")
        
        # Validations spécifiques par type d'analyse
        if analysis_type == "school_comparison" and "school" not in df.columns:
            errors.append("School column required for school comparison")
        
        if analysis_type == "gender_effect" and "stgender" not in df.columns:
            errors.append("Gender column (stgender) required for gender analysis")
        
        if analysis_type == "language_effect" and "language" not in df.columns:
            errors.append("Language column required for language analysis")
        
        return len(errors) == 0, errors


# ==================== SINGLETON ====================

@st.cache_resource
def get_data_service(language: str = "en") -> DataService:
    """Retourne une instance singleton du DataService"""
    return DataService(language)


# ==================== STREAMLIT HELPERS ====================

def render_data_profile(profile: DataProfile, language: str = "en"):
    """Affiche le profil des données dans Streamlit"""
    import streamlit as st
    
    labels = {
        "en": {"rows": "Rows", "cols": "Columns", "egra": "EGRA", "egma": "EGMA", 
               "schools": "Schools", "missing": "Missing Values"},
        "fr": {"rows": "Lignes", "cols": "Colonnes", "egra": "EGRA", "egma": "EGMA",
               "schools": "Écoles", "missing": "Valeurs manquantes"},
        "ar": {"rows": "صفوف", "cols": "أعمدة", "egra": "EGRA", "egma": "EGMA",
               "schools": "مدارس", "missing": "قيم مفقودة"}
    }
    t = labels.get(language, labels["en"])
    
    cols = st.columns(6)
    cols[0].metric(t["rows"], profile.n_rows)
    cols[1].metric(t["cols"], profile.n_columns)
    cols[2].metric(t["egra"], len(profile.egra_columns))
    cols[3].metric(t["egma"], len(profile.egma_columns))
    cols[4].metric(t["schools"], len(profile.schools))
    cols[5].metric(t["missing"], profile.missing_values_count)


def render_filter_summary(filtered: FilteredData, language: str = "en"):
    """Affiche un résumé du filtrage"""
    import streamlit as st
    
    if filtered.removed_count > 0:
        pct = filtered.removal_rate * 100
        msg = {
            "en": f"Filtered {filtered.removed_count} rows ({pct:.1f}%)",
            "fr": f"Filtré {filtered.removed_count} lignes ({pct:.1f}%)",
            "ar": f"تمت تصفية {filtered.removed_count} صفوف ({pct:.1f}%)"
        }
        st.info(msg.get(language, msg["en"]))
