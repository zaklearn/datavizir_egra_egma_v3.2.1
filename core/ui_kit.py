# ==================================================
# core/ui_kit.py - Unified UI Kit for DataVizir v3.2.1
# FIXES: B1 (no Select All), B2 (Excel disabled), B3 (emojis removed)
# ==================================================

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from io import BytesIO
from typing import List, Dict, Any, Optional, Callable, Tuple
from dataclasses import dataclass
from enum import Enum
from datetime import datetime

# Config imports
from config.base import load_translations, AVAILABLE_LANGUAGES


# ==================== ENUMS & CONSTANTS ====================

class ExportFormat(Enum):
    """Formats d'export supportés"""
    EXCEL = "excel"
    WORD = "word"
    PDF = "pdf"
    CSV = "csv"


class LayoutMode(Enum):
    """Modes de layout"""
    STANDARD = "standard"      # 2 colonnes
    WIDE = "wide"              # Pleine largeur
    COMPACT = "compact"        # 3+ colonnes


# Icônes standardisées
ICONS = {
    "excel": "[CHART]",
    "word": "[DOC]",
    "pdf": "[PDF]",
    "csv": "[CSV]",
    "download": "[DL]",
    "generate": "[GO]",
    "ai": "[AI]",
    "stats": "[STAT]",
    "table": "[TABLE]",
    "chart": "[CHART]",
    "warning": "[!]",
    "error": "[X]",
    "success": "[OK]",
    "info": "[i]",
    "egra": "[EGRA]",
    "egma": "[EGMA]",
    "school": "[SCH]",
    "gender": "[GEN]",
    "language": "[INT]",
}


# ==================== TRANSLATIONS ====================

UI_LABELS = {
    "en": {
        "export_bar_title": "Export Options",
        "export_excel": "Excel",
        "export_word": "Word", 
        "export_pdf": "PDF",
        "export_csv": "CSV",
        "download_ready": "Download Ready",
        "generating": "Generating...",
        "select_variables": "Select Variables",
        "egra_variables": "EGRA Variables",
        "egma_variables": "EGMA Variables",
        "no_selection": "Please select at least one variable",
        "results": "Results",
        "statistics": "Statistics",
        "visualization": "Visualization",
        "interpretation": "Interpretation",
        "ai_interpretation": "AI Interpretation",
        "generate_ai": "Generate AI Analysis",
        "include_ai": "Include AI Analysis",
        "export_format": "Export Format",
        "both_formats": "Both",
        "analysis_complete": "Analysis Complete",
        "rows_analyzed": "rows analyzed",
        "variables_selected": "variables selected",
    },
    "fr": {
        "export_bar_title": "Options d'export",
        "export_excel": "Excel",
        "export_word": "Word",
        "export_pdf": "PDF", 
        "export_csv": "CSV",
        "download_ready": "Téléchargement prêt",
        "generating": "Génération...",
        "select_variables": "Sélection des variables",
        "egra_variables": "Variables EGRA",
        "egma_variables": "Variables EGMA",
        "no_selection": "Veuillez sélectionner au moins une variable",
        "results": "Résultats",
        "statistics": "Statistiques",
        "visualization": "Visualisation",
        "interpretation": "Interprétation",
        "ai_interpretation": "Interprétation IA",
        "generate_ai": "Générer l'analyse IA",
        "include_ai": "Inclure l'analyse IA",
        "export_format": "Format d'export",
        "both_formats": "Les deux",
        "analysis_complete": "Analyse terminée",
        "rows_analyzed": "lignes analysées",
        "variables_selected": "variables sélectionnées",
    },
    "ar": {
        "export_bar_title": "خيارات التصدير",
        "export_excel": "Excel",
        "export_word": "Word",
        "export_pdf": "PDF",
        "export_csv": "CSV",
        "download_ready": "جاهز للتحميل",
        "generating": "جاري الإنشاء...",
        "select_variables": "اختيار المتغيرات",
        "egra_variables": "متغيرات EGRA",
        "egma_variables": "متغيرات EGMA",
        "no_selection": "الرجاء تحديد متغير واحد على الأقل",
        "results": "النتائج",
        "statistics": "الإحصائيات",
        "visualization": "التصور البياني",
        "interpretation": "التفسير",
        "ai_interpretation": "تفسير الذكاء الاصطناعي",
        "generate_ai": "إنشاء تحليل AI",
        "include_ai": "تضمين تحليل AI",
        "export_format": "تنسيق التصدير",
        "both_formats": "كلاهما",
        "analysis_complete": "اكتمل التحليل",
        "rows_analyzed": "صفوف تم تحليلها",
        "variables_selected": "متغيرات محددة",
    }
}


def get_ui_label(key: str, language: str = "en") -> str:
    """Get UI label with fallback to English"""
    return UI_LABELS.get(language, UI_LABELS["en"]).get(key, key)


# ==================== EXPORT BAR ====================

@dataclass
class ExportConfig:
    """Configuration for export bar"""
    # FIX B2: Excel disabled by default for individual modules
    enable_excel: bool = False
    enable_word: bool = True
    enable_pdf: bool = False
    enable_csv: bool = True
    show_ai_option: bool = True
    default_format: str = "word"


class ExportBar:
    """
    Barre d'export standardisée.
    Position: toujours en haut des résultats, layout uniforme.
    """
    
    def __init__(self, 
                 analysis_name: str,
                 language: str = "en",
                 config: Optional[ExportConfig] = None):
        self.analysis_name = analysis_name
        self.language = language
        self.config = config or ExportConfig()
        self.t = lambda k: get_ui_label(k, language)
    
    def render(self,
               on_excel: Optional[Callable] = None,
               on_word: Optional[Callable] = None,
               on_pdf: Optional[Callable] = None,
               on_csv: Optional[Callable] = None,
               excel_data: Optional[bytes] = None,
               word_data: Optional[bytes] = None,
               csv_data: Optional[bytes] = None) -> Dict[str, Any]:
        """
        Affiche la barre d'export avec disposition standardisée.
        
        Returns:
            Dict avec les options sélectionnées (include_ai, format, etc.)
        """
        options = {}
        
        # Container stylisé
        with st.container():
            st.markdown("---")
            
            # Ligne 1: Options AI (si activé)
            if self.config.show_ai_option:
                col_ai, col_format = st.columns([1, 2])
                with col_ai:
                    options["include_ai"] = st.checkbox(
                        f"{ICONS['ai']} {self.t('include_ai')}",
                        value=True,
                        key=f"ai_opt_{self.analysis_name}"
                    )
                with col_format:
                    format_options = []
                    format_labels = []
                    if self.config.enable_excel:
                        format_options.append("excel")
                        format_labels.append(f"{ICONS['excel']} {self.t('export_excel')}")
                    if self.config.enable_word:
                        format_options.append("word")
                        format_labels.append(f"{ICONS['word']} {self.t('export_word')}")
                    if self.config.enable_excel and self.config.enable_word:
                        format_options.append("both")
                        format_labels.append(f"📦 {self.t('both_formats')}")
                    
                    if format_options:
                        selected_idx = st.radio(
                            self.t("export_format"),
                            options=range(len(format_options)),
                            format_func=lambda i: format_labels[i],
                            horizontal=True,
                            key=f"format_{self.analysis_name}",
                            label_visibility="collapsed"
                        )
                        options["format"] = format_options[selected_idx]
            
            # Ligne 2: Boutons de téléchargement
            cols = st.columns(4)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M")
            
            # Excel
            with cols[0]:
                if self.config.enable_excel:
                    if excel_data:
                        st.download_button(
                            f"{ICONS['excel']} {self.t('export_excel')}",
                            excel_data,
                            f"{self.analysis_name}_{timestamp}.xlsx",
                            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key=f"dl_excel_{self.analysis_name}",
                            use_container_width=True
                        )
                    elif on_excel:
                        if st.button(
                            f"{ICONS['excel']} {self.t('export_excel')}",
                            key=f"btn_excel_{self.analysis_name}",
                            use_container_width=True
                        ):
                            on_excel()
            
            # Word
            with cols[1]:
                if self.config.enable_word:
                    if word_data:
                        st.download_button(
                            f"{ICONS['word']} {self.t('export_word')}",
                            word_data,
                            f"{self.analysis_name}_{timestamp}.docx",
                            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            key=f"dl_word_{self.analysis_name}",
                            use_container_width=True
                        )
                    elif on_word:
                        if st.button(
                            f"{ICONS['word']} {self.t('export_word')}",
                            key=f"btn_word_{self.analysis_name}",
                            use_container_width=True
                        ):
                            on_word()
            
            # PDF
            with cols[2]:
                if self.config.enable_pdf:
                    if on_pdf:
                        if st.button(
                            f"{ICONS['pdf']} {self.t('export_pdf')}",
                            key=f"btn_pdf_{self.analysis_name}",
                            use_container_width=True
                        ):
                            on_pdf()
            
            # CSV
            with cols[3]:
                if self.config.enable_csv and csv_data:
                    st.download_button(
                        f"{ICONS['csv']} {self.t('export_csv')}",
                        csv_data,
                        f"{self.analysis_name}_{timestamp}.csv",
                        "text/csv",
                        key=f"dl_csv_{self.analysis_name}",
                        use_container_width=True
                    )
            
            st.markdown("---")
        
        return options


# ==================== VARIABLE SELECTOR ====================

@dataclass
class VariableSelectorConfig:
    """Configuration du selecteur de variables"""
    # FIX B1: Select All/Clear All removed (non-functional with multiselect key)
    default_egra_count: int = 3
    default_egma_count: int = 3
    allow_empty: bool = False
    layout_columns: int = 2


class VariableSelector:
    """
    Sélecteur de variables EGRA/EGMA standardisé.
    Utilisé par toutes les analyses nécessitant une sélection de variables.
    """
    
    # Colonnes EGRA/EGMA standard
    EGRA_COLUMNS = ["clpm", "phoneme", "sound_word", "cwpm", "listening", "orf", "comprehension"]
    EGMA_COLUMNS = ["number_id", "discrimin", "missing_number", "addition", "subtraction", "problems"]
    
    def __init__(self,
                 df: pd.DataFrame,
                 language: str = "en",
                 key_prefix: str = "",
                 config: Optional[VariableSelectorConfig] = None):
        self.df = df
        self.language = language
        self.key_prefix = key_prefix
        self.config = config or VariableSelectorConfig()
        self.t = lambda k: get_ui_label(k, language)
        
        # Charger traductions des colonnes
        self.translations = load_translations(language)
        self.col_names = self.translations.get("columns_of_interest", {})
        
        # Colonnes disponibles
        self.available_egra = [c for c in self.EGRA_COLUMNS if c in df.columns]
        self.available_egma = [c for c in self.EGMA_COLUMNS if c in df.columns]
    
    def _translate_column(self, col: str) -> str:
        """Traduit un nom de colonne"""
        return self.col_names.get(col, col.replace("_", " ").title())
    
    def render(self) -> Tuple[List[str], List[str]]:
        """
        Affiche le sélecteur et retourne (selected_egra, selected_egma).
        """
        st.subheader(f"{ICONS['stats']} {self.t('select_variables')}")
        
        # FIX B1: Select All/Clear All buttons removed (non-functional with multiselect key)
        # Direct multiselect is more reliable
        
        # Sélecteurs EGRA / EGMA
        cols = st.columns(self.config.layout_columns)
        
        # EGRA
        with cols[0]:
            default_egra = self.available_egra[:self.config.default_egra_count]
            selected_egra = st.multiselect(
                f"{ICONS['egra']} {self.t('egra_variables')}",
                options=self.available_egra,
                default=st.session_state.get(f"{self.key_prefix}egra_sel", default_egra),
                format_func=self._translate_column,
                key=f"{self.key_prefix}egra_multiselect"
            )
        
        # EGMA
        with cols[1] if self.config.layout_columns > 1 else cols[0]:
            default_egma = self.available_egma[:self.config.default_egma_count]
            selected_egma = st.multiselect(
                f"{ICONS['egma']} {self.t('egma_variables')}",
                options=self.available_egma,
                default=st.session_state.get(f"{self.key_prefix}egma_sel", default_egma),
                format_func=self._translate_column,
                key=f"{self.key_prefix}egma_multiselect"
            )
        
        # Validation
        if not self.config.allow_empty and not selected_egra and not selected_egma:
            st.warning(f"{ICONS['warning']} {self.t('no_selection')}")
        
        # Stocker dans session_state
        st.session_state[f"{self.key_prefix}egra_sel"] = selected_egra
        st.session_state[f"{self.key_prefix}egma_sel"] = selected_egma
        
        return selected_egra, selected_egma
    
    def get_all_selected(self) -> List[str]:
        """Retourne toutes les variables sélectionnées"""
        egra = st.session_state.get(f"{self.key_prefix}egra_sel", [])
        egma = st.session_state.get(f"{self.key_prefix}egma_sel", [])
        return egra + egma


# ==================== ANALYSIS HEADER ====================

class AnalysisHeader:
    """
    En-tête standardisé pour chaque analyse.
    Inclut: titre, description, aide contextuelle, indicateurs.
    """
    
    def __init__(self, 
                 title: str,
                 language: str = "en",
                 icon: str = "[CHART]"):
        self.title = title
        self.language = language
        self.icon = icon
        self.t = lambda k: get_ui_label(k, language)
    
    def render(self,
               description: Optional[str] = None,
               help_text: Optional[str] = None,
               metrics: Optional[Dict[str, Any]] = None):
        """
        Affiche l'en-tête de l'analyse.
        
        Args:
            description: Description courte
            help_text: Texte d'aide (affiché dans expander)
            metrics: Dict de métriques à afficher (ex: {"Rows": 1000})
        """
        # Titre principal
        st.subheader(f"{self.icon} {self.title}")
        
        # Description
        if description:
            st.markdown(f"*{description}*")
        
        # Métriques en ligne
        if metrics:
            cols = st.columns(len(metrics))
            for i, (label, value) in enumerate(metrics.items()):
                with cols[i]:
                    if isinstance(value, float):
                        st.metric(label, f"{value:.2f}")
                    else:
                        st.metric(label, value)
        
        # Aide contextuelle
        if help_text:
            with st.expander(f"{ICONS['info']} Help", expanded=False):
                st.info(help_text)
        
        st.markdown("---")


# ==================== RESULTS CONTAINER ====================

class ResultsContainer:
    """
    Container standardisé pour afficher les résultats d'analyse.
    Gère: tableaux, graphiques, interprétations.
    """
    
    def __init__(self, language: str = "en"):
        self.language = language
        self.t = lambda k: get_ui_label(k, language)
    
    def render_table(self, 
                     df: pd.DataFrame, 
                     title: Optional[str] = None,
                     max_height: int = 400):
        """Affiche un tableau avec style uniforme"""
        if title:
            st.markdown(f"**{ICONS['table']} {title}**")
        st.dataframe(df, use_container_width=True, height=max_height)
    
    def render_chart(self,
                     fig: go.Figure,
                     title: Optional[str] = None):
        """Affiche un graphique Plotly"""
        if title:
            st.markdown(f"**{ICONS['chart']} {title}**")
        st.plotly_chart(fig, use_container_width=True)
    
    def render_metrics(self,
                       metrics: Dict[str, Any],
                       columns: int = 4,
                       title: Optional[str] = None):
        """Affiche des métriques en grille"""
        if title:
            st.markdown(f"**{ICONS['stats']} {title}**")
        
        cols = st.columns(columns)
        for i, (label, value) in enumerate(metrics.items()):
            with cols[i % columns]:
                display_label = label.replace("_", " ").title()
                if isinstance(value, float):
                    st.metric(display_label, f"{value:.2f}")
                elif isinstance(value, (int, str)):
                    st.metric(display_label, value)
    
    def render_interpretation(self,
                              text: str,
                              title: Optional[str] = None,
                              is_ai: bool = False):
        """Affiche un texte d'interprétation"""
        icon = ICONS['ai'] if is_ai else ICONS['info']
        header = title or (self.t("ai_interpretation") if is_ai else self.t("interpretation"))
        
        st.markdown(f"**{icon} {header}**")
        st.markdown(text)
    
    def render_tabs(self,
                    tab_contents: Dict[str, Callable],
                    icons: Optional[Dict[str, str]] = None):
        """
        Affiche du contenu en onglets.
        
        Args:
            tab_contents: {"Tab Name": render_function, ...}
            icons: {"Tab Name": "[CHART]", ...}
        """
        tab_names = list(tab_contents.keys())
        if icons:
            tab_labels = [f"{icons.get(name, '')} {name}" for name in tab_names]
        else:
            tab_labels = tab_names
        
        tabs = st.tabs(tab_labels)
        for tab, (name, render_fn) in zip(tabs, tab_contents.items()):
            with tab:
                render_fn()
    
    def render_columns(self,
                       left_content: Callable,
                       right_content: Callable,
                       ratio: Tuple[int, int] = (1, 1)):
        """Affiche du contenu en 2 colonnes"""
        col1, col2 = st.columns(ratio)
        with col1:
            left_content()
        with col2:
            right_content()


# ==================== PROGRESS INDICATOR ====================

class ProgressIndicator:
    """Indicateur de progression pour les opérations longues"""
    
    def __init__(self, 
                 total_steps: int,
                 language: str = "en"):
        self.total_steps = total_steps
        self.current_step = 0
        self.language = language
        self.container = st.empty()
        self.progress_bar = None
    
    def start(self, initial_message: str = "Starting..."):
        """Démarre l'indicateur"""
        self.progress_bar = self.container.progress(0, text=initial_message)
    
    def update(self, step: int, message: str = ""):
        """Met à jour la progression"""
        self.current_step = step
        progress = min(step / self.total_steps, 1.0)
        text = f"{message} ({int(progress * 100)}%)" if message else f"{int(progress * 100)}%"
        if self.progress_bar:
            self.progress_bar.progress(progress, text=text)
    
    def complete(self, message: str = "Complete"):
        """Marque comme terminé"""
        if self.progress_bar:
            self.progress_bar.progress(1.0, text=f"[OK] {message}")
    
    def error(self, message: str):
        """Affiche une erreur"""
        self.container.error(f"[X] {message}")


# ==================== STATUS MESSAGES ====================

def show_success(message: str, icon: str = "[OK]"):
    """Affiche un message de succès"""
    st.success(f"{icon} {message}")

def show_warning(message: str, icon: str = "[!]"):
    """Affiche un avertissement"""
    st.warning(f"{icon} {message}")

def show_error(message: str, icon: str = "[X]"):
    """Affiche une erreur"""
    st.error(f"{icon} {message}")

def show_info(message: str, icon: str = "[i]"):
    """Affiche une info"""
    st.info(f"{icon} {message}")


# ==================== LAYOUT HELPERS ====================

def create_two_column_layout(left_width: int = 1, right_width: int = 1):
    """Crée un layout 2 colonnes"""
    return st.columns([left_width, right_width])

def create_grid_layout(items: List[Any], columns: int = 3) -> List[List[Any]]:
    """Organise des items en grille"""
    return [items[i:i + columns] for i in range(0, len(items), columns)]

def render_divider():
    """Affiche un séparateur"""
    st.markdown("---")


# ==================== CONVENIENCE FUNCTIONS ====================

def quick_export_bar(analysis_name: str, 
                     language: str,
                     df: Optional[pd.DataFrame] = None,
                     on_word: Optional[Callable] = None) -> Dict[str, Any]:
    """
    Version simplifiée de ExportBar pour usage rapide.
    
    Returns:
        Dict avec options sélectionnées
    """
    bar = ExportBar(analysis_name, language)
    
    csv_data = None
    if df is not None:
        csv_data = df.to_csv(index=True).encode('utf-8-sig')
    
    return bar.render(
        csv_data=csv_data,
        on_word=on_word
    )


def quick_variable_selector(df: pd.DataFrame,
                            language: str,
                            key_prefix: str = "") -> List[str]:
    """
    Version simplifiée de VariableSelector.
    
    Returns:
        Liste de toutes les variables sélectionnées
    """
    selector = VariableSelector(df, language, key_prefix)
    egra, egma = selector.render()
    return egra + egma


# ==================== CSS STYLES ====================

def inject_custom_css():
    """Injecte des styles CSS personnalisés"""
    st.markdown("""
    <style>
    /* Export buttons styling */
    .stDownloadButton > button {
        width: 100%;
        border-radius: 8px;
    }
    
    /* Metrics styling */
    [data-testid="stMetricValue"] {
        font-size: 1.5rem;
    }
    
    /* Table styling */
    .stDataFrame {
        border-radius: 8px;
    }
    
    /* RTL support for Arabic */
    .rtl-text {
        direction: rtl;
        text-align: right;
    }
    </style>
    """, unsafe_allow_html=True)


# ==================== SCHOOL FILTER (FIX D1) ====================

def detect_school_column(df) -> str:
    """Detect school column in dataframe."""
    candidates = ['school', 'school_name', 'ecole', 'etablissement', 'School', 'SCHOOL']
    for col in candidates:
        if col in df.columns:
            return col
    return None


def show_school_filter(df, language: str, analysis_name: str):
    """
    FIX D1: Multi-select school filter.
    Returns (filtered_df, selected_schools).
    """
    import streamlit as st
    
    school_col = detect_school_column(df)
    if not school_col:
        return df, []
    
    schools = sorted(df[school_col].dropna().unique().tolist())
    if len(schools) <= 1:
        return df, schools
    
    label = get_ui_label("filter_schools", language) if language else "Filter by School"
    
    selected = st.multiselect(
        f"[FILTER] {label}",
        options=schools,
        default=schools,
        key=f"school_filter_{analysis_name}"
    )
    
    if selected and len(selected) < len(schools):
        df_filtered = df[df[school_col].isin(selected)].copy()
        st.info(f"Filtered: {len(df_filtered)} / {len(df)} students ({len(selected)} schools)")
        return df_filtered, selected
    
    return df, selected
