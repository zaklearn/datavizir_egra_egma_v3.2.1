# ==================================================
# core/base_analysis.py - Base Analysis Interface
# Standardized pattern for all analysis modules
# ==================================================

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from datetime import datetime

# Config
from config.base import score_config, load_translations


# ==================== STANDARDIZED OUTPUT ====================

@dataclass
class AnalysisOutput:
    """
    Structure standardisée pour tous les outputs d'analyse.
    Utilisée pour uniformiser les résultats entre modules.
    """
    name: str                                    # Identifiant unique (ex: "statistical")
    title: str                                   # Titre affiché (traduit)
    table: Optional[pd.DataFrame] = None         # Tableau principal
    chart: Optional[go.Figure] = None            # Graphique Plotly
    stats: Dict[str, Any] = field(default_factory=dict)  # Métriques clés
    interpretation: Optional[str] = None         # Texte d'interprétation (AI ou static)
    metadata: Dict[str, Any] = field(default_factory=dict)  # Métadonnées
    warnings: List[str] = field(default_factory=list)  # Avertissements
    errors: List[str] = field(default_factory=list)    # Erreurs
    
    @property
    def is_valid(self) -> bool:
        """Vérifie si l'analyse a produit des résultats valides"""
        return len(self.errors) == 0 and (self.table is not None or self.stats)
    
    def to_dict(self) -> Dict[str, Any]:
        """Sérialisation pour export"""
        return {
            "name": self.name,
            "title": self.title,
            "stats": self.stats,
            "interpretation": self.interpretation,
            "metadata": self.metadata,
            "has_table": self.table is not None,
            "has_chart": self.chart is not None,
        }


# ==================== BASE ANALYSIS CLASS ====================

class BaseAnalysis(ABC):
    """
    Classe de base abstraite pour tous les modules d'analyse.
    Définit l'interface commune et les helpers partagés.
    """
    
    # À définir dans les sous-classes
    ANALYSIS_NAME: str = "base"
    REQUIRED_COLUMNS: List[str] = []
    
    def __init__(self, df: pd.DataFrame, language: str = "en"):
        self.df = df
        self.language = language
        self.t = load_translations(language)
        self.config = score_config
        
        # Colonnes disponibles
        self.available_egra = [c for c in self.config.egra_columns if c in df.columns]
        self.available_egma = [c for c in self.config.egma_columns if c in df.columns]
        self.all_score_columns = self.available_egra + self.available_egma
    
    # ==================== ABSTRACT METHODS ====================
    
    @abstractmethod
    def run(self, **kwargs) -> AnalysisOutput:
        """
        Exécute l'analyse et retourne un AnalysisOutput standardisé.
        Doit être implémenté par chaque module.
        """
        pass
    
    @abstractmethod
    def render(self, output: AnalysisOutput):
        """
        Affiche les résultats dans Streamlit.
        Doit être implémenté par chaque module.
        """
        pass
    
    # ==================== VALIDATION ====================
    
    def validate(self) -> tuple[bool, List[str]]:
        """
        Valide que les données sont suffisantes pour l'analyse.
        Retourne (is_valid, list_of_errors)
        """
        errors = []
        
        # Vérifier colonnes requises
        for col in self.REQUIRED_COLUMNS:
            if col not in self.df.columns:
                errors.append(f"Missing required column: {col}")
        
        # Vérifier qu'il y a des colonnes de score
        if not self.all_score_columns:
            errors.append("No assessment columns found in data")
        
        # Vérifier nombre de lignes
        if len(self.df) < 10:
            errors.append(f"Insufficient data: {len(self.df)} rows (minimum 10)")
        
        return len(errors) == 0, errors
    
    # ==================== HELPERS ====================
    
    def get_translated_column_name(self, column: str) -> str:
        """Retourne le nom traduit d'une colonne"""
        cols_of_interest = self.t.get("columns_of_interest", {})
        return cols_of_interest.get(column, column)
    
    def create_output(self, **kwargs) -> AnalysisOutput:
        """Factory pour créer un AnalysisOutput avec valeurs par défaut"""
        return AnalysisOutput(
            name=kwargs.get("name", self.ANALYSIS_NAME),
            title=kwargs.get("title", self.t.get(f"{self.ANALYSIS_NAME}_title", self.ANALYSIS_NAME)),
            table=kwargs.get("table"),
            chart=kwargs.get("chart"),
            stats=kwargs.get("stats", {}),
            interpretation=kwargs.get("interpretation"),
            metadata={
                "language": self.language,
                "timestamp": datetime.now().isoformat(),
                "n_rows": len(self.df),
                **kwargs.get("metadata", {})
            },
            warnings=kwargs.get("warnings", []),
            errors=kwargs.get("errors", [])
        )
    
    def render_variable_selector(self, key_prefix: str = "") -> tuple[List[str], List[str]]:
        """
        Affiche le sélecteur de variables EGRA/EGMA standard.
        Retourne (selected_egra, selected_egma)
        """
        col1, col2 = st.columns(2)
        
        with col1:
            selected_egra = st.multiselect(
                self.t.get("egra_variables", "EGRA Variables:"),
                options=self.available_egra,
                default=self.available_egra[:3] if len(self.available_egra) >= 3 else self.available_egra,
                format_func=self.get_translated_column_name,
                key=f"{key_prefix}egra_select"
            )
        
        with col2:
            selected_egma = st.multiselect(
                self.t.get("egma_variables", "EGMA Variables:"),
                options=self.available_egma,
                default=self.available_egma[:3] if len(self.available_egma) >= 3 else self.available_egma,
                format_func=self.get_translated_column_name,
                key=f"{key_prefix}egma_select"
            )
        
        return selected_egra, selected_egma
    
    def render_table(self, df: pd.DataFrame, title: Optional[str] = None):
        """Affiche un tableau formaté"""
        if title:
            st.subheader(title)
        st.dataframe(df, use_container_width=True)
    
    def render_chart(self, fig: go.Figure):
        """Affiche un graphique Plotly"""
        st.plotly_chart(fig, use_container_width=True)
    
    def render_stats(self, stats: Dict[str, Any], columns: int = 4):
        """Affiche les métriques clés en colonnes"""
        cols = st.columns(columns)
        for i, (key, value) in enumerate(stats.items()):
            with cols[i % columns]:
                label = key.replace("_", " ").title()
                if isinstance(value, float):
                    st.metric(label, f"{value:.2f}")
                else:
                    st.metric(label, value)
    
    def render_warnings(self, warnings: List[str]):
        """Affiche les avertissements"""
        for warning in warnings:
            st.warning(warning)
    
    def render_errors(self, errors: List[str]):
        """Affiche les erreurs"""
        for error in errors:
            st.error(error)
    
    def render_export_buttons(self, output: AnalysisOutput):
        """Affiche les boutons d'export standard"""
        col1, col2 = st.columns(2)
        
        with col1:
            if output.table is not None:
                csv = output.table.to_csv(index=True).encode('utf-8-sig')
                st.download_button(
                    self.t.get("export_csv", "Download CSV"),
                    csv,
                    f"{output.name}_export.csv",
                    "text/csv",
                    key=f"csv_{output.name}"
                )
        
        with col2:
            if output.interpretation:
                st.download_button(
                    "📝 Export Interpretation",
                    output.interpretation,
                    f"{output.name}_interpretation.txt",
                    "text/plain",
                    key=f"txt_{output.name}"
                )


# ==================== ANALYSIS REGISTRY ====================

class AnalysisRegistry:
    """
    Registre des analyses disponibles.
    Permet d'enregistrer et récupérer les analyses de manière centralisée.
    """
    
    _analyses: Dict[str, type] = {}
    
    @classmethod
    def register(cls, name: str):
        """Décorateur pour enregistrer une analyse"""
        def decorator(analysis_class: type):
            cls._analyses[name] = analysis_class
            return analysis_class
        return decorator
    
    @classmethod
    def get(cls, name: str) -> Optional[type]:
        """Récupère une classe d'analyse par nom"""
        return cls._analyses.get(name)
    
    @classmethod
    def list_all(cls) -> List[str]:
        """Liste toutes les analyses enregistrées"""
        return list(cls._analyses.keys())
    
    @classmethod
    def run_all(cls, df: pd.DataFrame, language: str = "en", 
                progress_callback=None) -> Dict[str, AnalysisOutput]:
        """
        Exécute toutes les analyses enregistrées.
        Retourne un dict {name: AnalysisOutput}
        """
        results = {}
        analyses = list(cls._analyses.items())
        
        for i, (name, analysis_class) in enumerate(analyses):
            try:
                analysis = analysis_class(df, language)
                is_valid, errors = analysis.validate()
                
                if is_valid:
                    results[name] = analysis.run()
                else:
                    results[name] = AnalysisOutput(
                        name=name,
                        title=name,
                        errors=errors
                    )
            except Exception as e:
                results[name] = AnalysisOutput(
                    name=name,
                    title=name,
                    errors=[str(e)]
                )
            
            if progress_callback:
                progress_callback((i + 1) / len(analyses))
        
        return results


# ==================== HELPER FUNCTION ====================

def show_analysis(analysis_class: type, df: pd.DataFrame, language: str):
    """
    Helper pour afficher une analyse dans Streamlit.
    Pattern standard: validation → run → render
    """
    analysis = analysis_class(df, language)
    
    # Validation
    is_valid, errors = analysis.validate()
    
    if not is_valid:
        for error in errors:
            st.error(error)
        return
    
    # Exécution
    output = analysis.run()
    
    # Affichage
    analysis.render(output)
