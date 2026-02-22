# ==================================================
# ux_components.py - ADDON 5: UX Enhancements
# Progress indicators, selectors, warnings, helpers
# ==================================================

import streamlit as st
from typing import List, Dict, Callable, Optional, Any
from datetime import datetime
from dataclasses import dataclass

from config.base import load_translations, AVAILABLE_LANGUAGES


# ==================== PROGRESS INDICATORS ====================

class ProgressTracker:
    """Gestionnaire de progression multi-étapes"""
    
    def __init__(self, steps: List[str], language: str = "en"):
        self.steps = steps
        self.total = len(steps)
        self.current = 0
        self.language = language
        self.container = st.empty()
        self.progress_bar = None
    
    def start(self):
        """Initialise la barre de progression"""
        self.progress_bar = self.container.progress(0, text=self.steps[0] if self.steps else "")
    
    def update(self, step_index: int, message: Optional[str] = None):
        """Met à jour la progression"""
        self.current = step_index
        progress = (step_index + 1) / self.total
        text = message or self.steps[step_index] if step_index < len(self.steps) else "Complete"
        
        if self.progress_bar:
            self.progress_bar.progress(progress, text=f"{text} ({int(progress*100)}%)")
    
    def complete(self, message: str = "[OK] Complete"):
        """Marque comme terminé"""
        if self.progress_bar:
            self.progress_bar.progress(1.0, text=message)
    
    def error(self, message: str):
        """Affiche une erreur"""
        self.container.error(message)


def run_with_progress(tasks: List[tuple], language: str = "en") -> Dict[str, Any]:
    """
    Exécute une liste de tâches avec progression.
    tasks: [(name, callable), ...]
    Retourne: {name: result, ...}
    """
    results = {}
    tracker = ProgressTracker([name for name, _ in tasks], language)
    tracker.start()
    
    for i, (name, task_fn) in enumerate(tasks):
        try:
            tracker.update(i, f"Running: {name}")
            results[name] = task_fn()
        except Exception as e:
            results[name] = {"error": str(e)}
            tracker.error(f"Error in {name}: {str(e)[:50]}")
    
    tracker.complete()
    return results


# ==================== ANALYSIS SELECTOR ====================

@dataclass
class AnalysisOption:
    """Option d'analyse pour le sélecteur"""
    key: str
    label: str
    description: str = ""
    enabled: bool = True


def render_analysis_selector(options: List[AnalysisOption], 
                             language: str = "en",
                             default_all: bool = True) -> List[str]:
    """
    Affiche un sélecteur d'analyses avec checkboxes.
    Retourne la liste des keys sélectionnés.
    """
    t = load_translations(language)
    
    st.markdown(f"**{t.get('select_analyses', 'Select Analyses')}**")
    
    # Boutons select all / none
    col1, col2, col3 = st.columns([1, 1, 4])
    
    with col1:
        if st.button("[OK] All", key="select_all_analyses"):
            for opt in options:
                st.session_state[f"analysis_cb_{opt.key}"] = True
    
    with col2:
        if st.button("[ ] None", key="select_none_analyses"):
            for opt in options:
                st.session_state[f"analysis_cb_{opt.key}"] = False
    
    # Checkboxes
    selected = []
    cols = st.columns(2)
    
    for i, opt in enumerate(options):
        with cols[i % 2]:
            default = st.session_state.get(f"analysis_cb_{opt.key}", default_all and opt.enabled)
            checked = st.checkbox(
                opt.label,
                value=default,
                disabled=not opt.enabled,
                key=f"analysis_cb_{opt.key}",
                help=opt.description if opt.description else None
            )
            if checked:
                selected.append(opt.key)
    
    return selected


# ==================== EXPORT FORMAT SELECTOR ====================

def render_export_format_selector(language: str = "en") -> str:
    """
    Sélecteur de format d'export.
    Retourne: "excel", "word", ou "both"
    """
    t = load_translations(language)
    
    labels = {
        "en": {"excel": "[CHART] Excel", "word": "[DOC] Word", "both": "📦 Both"},
        "fr": {"excel": "[CHART] Excel", "word": "[DOC] Word", "both": "📦 Les deux"},
        "ar": {"excel": "[CHART] Excel", "word": "[DOC] Word", "both": "📦 كلاهما"}
    }
    
    l = labels.get(language, labels["en"])
    
    return st.radio(
        t.get("export_format", "Export Format"),
        options=["excel", "word", "both"],
        format_func=lambda x: l[x],
        horizontal=True,
        key="export_format_selector"
    )


# ==================== CONFIDENTIALITY WARNING ====================

def render_confidentiality_banner(data_manager, language: str = "en"):
    """
    Affiche un banner d'avertissement si des données sont présentes.
    """
    labels = {
        "en": {
            "warning": "[!] **Data Loaded** - Remember to clear data when finished for confidentiality.",
            "clear_btn": "[DEL] Clear All Data",
            "sessions_active": "active sessions",
            "data_in_memory": "Data in memory"
        },
        "fr": {
            "warning": "[!] **Données Chargées** - Pensez à effacer les données à la fin pour la confidentialité.",
            "clear_btn": "[DEL] Effacer Toutes les Données",
            "sessions_active": "sessions actives",
            "data_in_memory": "Données en mémoire"
        },
        "ar": {
            "warning": "[!] **البيانات محملة** - تذكر مسح البيانات عند الانتهاء للحفاظ على السرية.",
            "clear_btn": "[DEL] مسح جميع البيانات",
            "sessions_active": "جلسات نشطة",
            "data_in_memory": "بيانات في الذاكرة"
        }
    }
    
    l = labels.get(language, labels["en"])
    
    # Vérifier si des données sont présentes
    has_session_data = "current_data" in st.session_state and st.session_state["current_data"] is not None
    
    storage_info = data_manager.get_storage_info()
    has_stored_data = storage_info["active_sessions"] > 0
    
    if has_session_data or has_stored_data:
        with st.container():
            col1, col2, col3 = st.columns([4, 1, 1])
            
            with col1:
                st.warning(l["warning"])
            
            with col2:
                if has_stored_data:
                    st.caption(f"[SAVE] {storage_info['active_sessions']} {l['sessions_active']}")
            
            with col3:
                if st.button(l["clear_btn"], key="confidentiality_clear"):
                    data_manager.delete_all_sessions()
                    data_manager.clear_cache()


def render_session_indicator(language: str = "en"):
    """Indicateur léger de session dans la sidebar"""
    has_data = "current_data" in st.session_state and st.session_state["current_data"] is not None
    
    if has_data:
        df = st.session_state["current_data"]
        st.sidebar.caption(f"[CHART] {len(df)} rows × {len(df.columns)} cols")


# ==================== QUICK ACTIONS ====================

def render_quick_actions(df, language: str = "en"):
    """Boutons d'actions rapides"""
    t = load_translations(language)
    
    labels = {
        "en": {"preview": "👁️ Preview", "info": "[i] Info", "download": "[SAVE] Quick Save"},
        "fr": {"preview": "👁️ Aperçu", "info": "[i] Info", "download": "[SAVE] Sauvegarde Rapide"},
        "ar": {"preview": "👁️ معاينة", "info": "[i] معلومات", "download": "[SAVE] حفظ سريع"}
    }
    
    l = labels.get(language, labels["en"])
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button(l["preview"], use_container_width=True):
            st.session_state["show_preview"] = not st.session_state.get("show_preview", False)
    
    with col2:
        if st.button(l["info"], use_container_width=True):
            st.session_state["show_info"] = not st.session_state.get("show_info", False)
    
    with col3:
        csv = df.to_csv(index=False).encode('utf-8-sig')
        st.download_button(
            l["download"],
            csv,
            f"data_export_{datetime.now().strftime('%Y%m%d_%H%M')}.csv",
            "text/csv",
            use_container_width=True
        )
    
    # Affichage conditionnel
    if st.session_state.get("show_preview"):
        st.dataframe(df.head(10), use_container_width=True)
    
    if st.session_state.get("show_info"):
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Rows", len(df))
        col2.metric("Columns", len(df.columns))
        col3.metric("Missing", df.isna().sum().sum())
        col4.metric("Memory", f"{df.memory_usage(deep=True).sum() / 1024:.1f} KB")


# ==================== LANGUAGE SELECTOR ====================

def render_language_selector() -> str:
    """Sélecteur de langue amélioré"""
    
    options = list(AVAILABLE_LANGUAGES.keys())
    
    # Format avec drapeaux
    def format_lang(code):
        lang = AVAILABLE_LANGUAGES[code]
        return f"{lang['flag']} {lang['name']}"
    
    selected = st.selectbox(
        "🌐",
        options=options,
        index=options.index(st.session_state.get("language", "en")),
        format_func=format_lang,
        key="language_selector_main",
        label_visibility="collapsed"
    )
    
    # Gérer RTL pour l'arabe
    if selected == "ar":
        st.markdown("""
        <style>
        .stMarkdown, .stText { direction: rtl; text-align: right; }
        </style>
        """, unsafe_allow_html=True)
    
    return selected


# ==================== HELP TOOLTIPS ====================

def info_tooltip(text: str, icon: str = "[i]"):
    """Affiche un tooltip d'aide"""
    st.markdown(f'<span title="{text}">{icon}</span>', unsafe_allow_html=True)


def render_help_section(topic: str, language: str = "en"):
    """Section d'aide contextuelle"""
    
    help_content = {
        "en": {
            "synthesis": "The synthesis report combines all analyses into one comprehensive document.",
            "zero_scores": "Zero scores indicate students who couldn't complete any items in a task.",
            "reliability": "Cronbach's Alpha measures internal consistency (0.7+ is acceptable).",
            "correlation": "Correlation shows relationships between variables (-1 to +1)."
        },
        "fr": {
            "synthesis": "Le rapport de synthèse combine toutes les analyses en un document complet.",
            "zero_scores": "Les scores zéro indiquent les élèves n'ayant complété aucun item.",
            "reliability": "L'Alpha de Cronbach mesure la cohérence interne (0.7+ est acceptable).",
            "correlation": "La corrélation montre les relations entre variables (-1 à +1)."
        }
    }
    
    content = help_content.get(language, help_content["en"])
    
    if topic in content:
        with st.expander("💡 Help", expanded=False):
            st.info(content[topic])


# ==================== STATUS BADGES ====================

def render_status_badge(status: str, text: str = ""):
    """Affiche un badge de statut"""
    colors = {
        "success": "green",
        "warning": "orange", 
        "error": "red",
        "info": "blue",
        "pending": "gray"
    }
    
    icons = {
        "success": "[OK]",
        "warning": "[!]",
        "error": "[X]",
        "info": "[i]",
        "pending": "⏳"
    }
    
    color = colors.get(status, "gray")
    icon = icons.get(status, "•")
    
    st.markdown(
        f'<span style="background-color:{color};color:white;padding:2px 8px;border-radius:4px;">'
        f'{icon} {text}</span>',
        unsafe_allow_html=True
    )


# ==================== NOTIFICATION SYSTEM ====================

def show_notification(message: str, type: str = "info", duration: int = 3):
    """Affiche une notification temporaire"""
    placeholder = st.empty()
    
    if type == "success":
        placeholder.success(message)
    elif type == "warning":
        placeholder.warning(message)
    elif type == "error":
        placeholder.error(message)
    else:
        placeholder.info(message)


# ==================== COLLAPSIBLE SECTIONS ====================

def collapsible_section(title: str, content_fn: Callable, 
                       expanded: bool = False, icon: str = ""):
    """Section collapsible avec contenu dynamique"""
    with st.expander(f"{icon} {title}" if icon else title, expanded=expanded):
        content_fn()


# ==================== CONFIRMATION DIALOG ====================

def confirm_action(key: str, message: str, 
                   on_confirm: Callable, 
                   on_cancel: Optional[Callable] = None,
                   language: str = "en"):
    """Dialog de confirmation d'action"""
    
    labels = {
        "en": {"confirm": "[OK] Confirm", "cancel": "[X] Cancel"},
        "fr": {"confirm": "[OK] Confirmer", "cancel": "[X] Annuler"},
        "ar": {"confirm": "[OK] تأكيد", "cancel": "[X] إلغاء"}
    }
    
    l = labels.get(language, labels["en"])
    
    if st.session_state.get(f"confirm_{key}"):
        st.warning(message)
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button(l["confirm"], key=f"confirm_yes_{key}"):
                st.session_state[f"confirm_{key}"] = False
                on_confirm()
        
        with col2:
            if st.button(l["cancel"], key=f"confirm_no_{key}"):
                st.session_state[f"confirm_{key}"] = False
                if on_cancel:
                    on_cancel()
