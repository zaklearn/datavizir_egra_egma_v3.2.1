# ==================================================
# app.py - DataVizir EGRA/EGMA v3.2.1
# Fixes: B3 (no emojis), D4 (logging), D6 (eval type)
# ==================================================

import streamlit as st
import pandas as pd
import base64
import os
import sys
import traceback
from pathlib import Path
from io import BytesIO

# FIX D4: Initialize logging FIRST
try:
    from logging_config import setup_logging, get_logger
    LOG_FILE = setup_logging()
    logger = get_logger(__name__)
    LOGGING_AVAILABLE = True
except ImportError:
    import logging
    logger = logging.getLogger(__name__)
    LOGGING_AVAILABLE = False

# FIX D6: Evaluation type detection
try:
    from cronbach_items import detect_evaluation_type
    EVAL_TYPE_AVAILABLE = True
except ImportError:
    EVAL_TYPE_AVAILABLE = False

# ==================== CONFIGURATION ====================
st.set_page_config(
    page_title="DataVizir Analytics v3.2.1",
    page_icon="",
    layout="wide"
)

# ==================== IMPORTS - CONFIG ====================
# Config legacy (rétrocompatibilité)
from config import translations

# Config v2 (nouveau système)
try:
    from config.base import load_translations, AVAILABLE_LANGUAGES, DEFAULT_LANGUAGE
    CONFIG_V2_AVAILABLE = True
except ImportError:
    CONFIG_V2_AVAILABLE = False
    AVAILABLE_LANGUAGES = {
        "en": {"name": "English", "flag": "[EN]"},
        "fr": {"name": "Français", "flag": "[FR]"},
        "ar": {"name": "العربية", "flag": "[AR]"}
    }

# ==================== IMPORTS - UTILITIES ====================
from language_utils import setup_language_selector, get_text
from validation_utils import DataValidator, ErrorHandler

# Credits
try:
    from credits import initialize_credits, add_credits_to_word_report, show_credits_fixed_footer
    CREDITS_AVAILABLE = True
except ImportError:
    CREDITS_AVAILABLE = False

# ==================== IMPORTS - ANALYSES (EXISTANTES - NON MODIFIÉES) ====================
from analyse1 import show_statistical_overview
from analyse2 import show_zero_scores
from analyse5 import show_correlation
from analyse6 import show_reliability
from analyse7 import show_performance_school
from analyse10 import show_gender_effect
from analyse12 import show_international_comparison
from analyse13 import show_language_comparison

# ==================== IMPORTS - ADDONS ====================
# ADDON 1: AI Config
try:
    from ai_config import get_ai_config_manager, render_ai_config_sidebar
    AI_CONFIG_AVAILABLE = True
except ImportError:
    AI_CONFIG_AVAILABLE = False

# ADDON 2: Synthesis Report - Nouveau Master Report v2.2
try:
    from master_report_main import show_master_report
    SYNTHESIS_AVAILABLE = True
except ImportError:
    try:
        from deprecated.synthesis_report import show_synthesis_report as show_master_report
        SYNTHESIS_AVAILABLE = True
    except ImportError:
        SYNTHESIS_AVAILABLE = False

# ADDON 3: Data Manager
try:
    from data_manager import get_data_manager, render_data_manager_sidebar
    DATA_MANAGER_AVAILABLE = True
except ImportError:
    DATA_MANAGER_AVAILABLE = False

# ADDON 5: UX Components
try:
    from ux_components import (
        render_confidentiality_banner,
        render_session_indicator,
        render_language_selector,
        ProgressTracker
    )
    UX_COMPONENTS_AVAILABLE = True
except ImportError:
    UX_COMPONENTS_AVAILABLE = False


# ==================== TEMPLATE GENERATOR ====================

def generate_template_excel():
    """Generate the template Excel file with the required structure."""
    columns = [
        "pupil_id", "school", "stgender", "clpm", "phoneme", "sound_word", 
        "cwpm", "listening", "orf", "comprehension", "number_id", "discrimin",
        "missing_number", "addition", "subtraction", "problems", 
        "child_reaction1", "child_reaction2", "child_reaction3",
        "st_age", "st_english_home", "st_dutch_home", "st_other_language",
        "st_other_txt", "st_daycare", "st_earlystimulation_classes",
        "st_attend_gr1gr2", "st_nb_miss_school", "st_nb_beenlate_school",
        "ses", "home_support", "language_teaching"
    ]
    
    df_template = pd.DataFrame(columns=columns)
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df_template.to_excel(writer, index=False, sheet_name='Feuil1')
    
    return output.getvalue()


def show_template_section():
    """Display the template description section with download button."""
    language = st.session_state.get('language', 'en')
    t = translations[language]
    
    descriptions = {
        'fr': """
        ### [TABLE] Guide d'utilisation de l'application
        
        Cette application d'analyse éducative (EGRA/EGMA) vous permet d'analyser les données d'évaluation 
        des élèves à travers plusieurs dimensions : performances, corrélations, fiabilité, comparaisons 
        internationales et linguistiques.
        
        **Pour utiliser cette application, vous devez :**
        1. Télécharger le template Excel ci-dessous
        2. Remplir le template avec vos données en respectant exactement la structure des colonnes
        3. Charger votre fichier complété via le menu latéral
        
        [!] **Important :** Le fichier doit strictement suivre le format du template pour fonctionner correctement.
        """,
        'en': """
        ### [TABLE] Application User Guide
        
        This educational assessment analytics application (EGRA/EGMA) allows you to analyze student 
        evaluation data across multiple dimensions: performance, correlations, reliability, international 
        and language comparisons.
        
        **To use this application, you must:**
        1. Download the Excel template below
        2. Fill the template with your data while strictly respecting the column structure
        3. Upload your completed file via the sidebar menu
        
        [!] **Important:** The file must strictly follow the template format to work correctly.
        """,
        'ar': """
        ### [TABLE] دليل استخدام التطبيق

        يتيح لك هذا التطبيق لتحليل التقييم التعليمي (EGRA/EGMA) تحليل بيانات تقييم الطلاب 
        عبر أبعاد متعددة: الأداء، الارتباطات، الموثوقية، المقارنات الدولية واللغوية.

        **لاستخدام هذا التطبيق، يجب عليك:**
        1. تنزيل قالب Excel أدناه
        2. ملء القالب بياناتك مع احترام بنية الأعمدة بدقة
        3. تحميل ملفك المكتمل عبر القائمة الجانبية

        [!] **مهم:** يجب أن يتبع الملف بدقة تنسيق القالب ليعمل بشكل صحيح.
        """
    }
    
    description = descriptions.get(language, descriptions['en'])
    st.markdown(description)
    
    template_bytes = generate_template_excel()
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.markdown("#### [CHART] Structure du Template / Template Structure")
        columns_info = {
            "Colonne / Column": [
                "pupil_id", "school", "stgender", "clpm", "phoneme", "sound_word",
                "cwpm", "listening", "orf", "comprehension", "number_id", "discrimin",
                "missing_number", "addition", "subtraction", "problems",
                "child_reaction1", "child_reaction2", "child_reaction3",
                "st_age", "st_english_home", "st_dutch_home", "st_other_language",
                "st_other_txt", "st_daycare", "st_earlystimulation_classes",
                "st_attend_gr1gr2", "st_nb_miss_school", "st_nb_beenlate_school",
                "ses", "home_support", "language_teaching"
            ],
            "Type": ["ID", "Categorical", "Categorical"] + ["Numeric"] * 29
        }
        df_display = pd.DataFrame(columns_info)
        st.dataframe(df_display, use_container_width=True, height=400)
    
    with col2:
        st.markdown("#### [DL] Télécharger / Download")
        button_text = {
            'fr': "[CSV] Télécharger le Template Excel",
            'en': "[CSV] Download Excel Template",
            'ar': "[CSV] تحميل قالب Excel"
        }
        st.download_button(
            label=button_text.get(language, button_text['en']),
            data=template_bytes,
            file_name="EGRA_EGMA_template_datavizir.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            help="Téléchargez ce template et remplissez-le avec vos données"
        )
        
        info_text = {
            'fr': """
            **Colonnes principales :**
            - **pupil_id** : Identifiant unique
            - **school** : École
            - **stgender** : Genre
            - **clpm, phoneme, sound_word...** : Scores d'évaluation
            - **st_age, ses...** : Variables démographiques
            """,
            'en': """
            **Main columns:**
            - **pupil_id** : Unique identifier
            - **school** : School
            - **stgender** : Gender
            - **clpm, phoneme, sound_word...** : Assessment scores
            - **st_age, ses...** : Demographic variables
            """,
            'ar': """
            **الأعمدة الرئيسية:**
            - **pupil_id** : المعرف الفريد
            - **school** : المدرسة
            - **stgender** : الجنس
            - **clpm, phoneme, sound_word...** : درجات التقييم
            - **st_age, ses...** : المتغيرات الديموغرافية
            """
        }
        st.info(info_text.get(language, info_text['en']))
    
    st.divider()


# ==================== DATA LOADING ====================

def load_data():
    """Loads data from various file formats (Excel, JSON, CSV, Stata DTA)."""
    language = st.session_state.get('language', 'en')
    error_handler = ErrorHandler(language=language)

    try:
        supported_formats = {"xlsx": "Excel", "xls": "Excel", "json": "JSON", "csv": "CSV", "dta": "Stata"}
        t = translations[language]

        uploaded_file = st.sidebar.file_uploader(
            t["upload_file"],
            type=list(supported_formats.keys()),
            help=t["upload_help"]
        )

        if uploaded_file is None:
            st.sidebar.info(t["upload_info"])
            return None

        exp = st.sidebar.expander(
            t.get("loaded_data_section", "Données chargées"),
            expanded=True
        )
        
        with exp:
            ext = uploaded_file.name.split('.')[-1].lower()

            with st.spinner(t["loading_data"]):
                if ext in ("xlsx", "xls"):
                    xls = pd.ExcelFile(uploaded_file)
                    sheet = (
                        xls.sheet_names[0]
                        if len(xls.sheet_names) == 1
                        else st.selectbox(t["select_sheet"], xls.sheet_names)
                    )
                    df = pd.read_excel(uploaded_file, sheet_name=sheet)

                elif ext == "json":
                    try:
                        df = pd.read_json(uploaded_file)
                    except ValueError:
                        df = pd.read_json(uploaded_file, orient="records")

                elif ext == "csv":
                    encodings = ["utf-8", "latin1", "iso-8859-1", "cp1252"]
                    separators = [",", ";", "\t", "|"]
                    col1, col2 = st.columns(2)
                    with col1:
                        encoding = st.selectbox(t["select_encoding"], encodings)
                    with col2:
                        separator = st.selectbox(t["select_separator"], separators)
                    df = pd.read_csv(uploaded_file, encoding=encoding, sep=separator, engine="python")

                else:  # dta
                    df = pd.read_stata(uploaded_file)

            # Validation
            validator = DataValidator(language=language)
            validation = validator.validate_dataframe(df, analysis_type="general")
            for warning in validation.warnings:
                st.warning(warning)

            st.success(f"{t['upload_success']} {uploaded_file.name}")
            st.write(f"{t.get('rows_count', 'Rows')}: {df.shape[0]}")
            st.write(f"{t.get('columns_count', 'Columns')}: {df.shape[1]}")

            if st.checkbox(t.get("show_preview", "Afficher un aperçu")):
                st.dataframe(df.head(), use_container_width=True)

            if st.checkbox(t.get("show_dtypes", "Types de colonnes")):
                st.write(df.dtypes)

            if st.checkbox(t.get("show_missing_values", "Analyse des valeurs manquantes")):
                missing_report = validator.get_missing_value_report(df)
                st.dataframe(missing_report)

                if st.checkbox(t.get("visualize_missing", "Visualiser les valeurs manquantes")):
                    missing_fig = validator.plot_missing_values(df)
                    st.pyplot(missing_fig)

                if st.checkbox(t.get("handle_missing", "Gérer les valeurs manquantes")):
                    method = st.selectbox(
                        t.get("missing_method", "Méthode :"),
                        ["drop_rows", "fill_mean", "fill_median", "fill_mode"]
                    )
                    df = validator.handle_missing_values(df, method=method)
                    st.success(t.get("missing_handled", "Valeurs manquantes traitées avec succès"))

        # Stocker dans session_state pour les addons
        st.session_state["current_data"] = df
        
        return df

    except Exception as e:
        error_handler.display_streamlit_error(e, "file_read_error")
        return None


# ==================== MAIN APPLICATION ====================

def main():
    """Main function to run the Streamlit application."""
    
    # ========== LANGUAGE SETUP ==========
    selected_language = setup_language_selector()
    st.session_state['language'] = selected_language
    t = translations[selected_language]
    
    # ========== MAIN TITLE ==========
    st.title(t["app_title"])
    
    # ========== SIDEBAR - NAVIGATION ==========
    st.sidebar.title(t["nav_title"])
    
    # ========== SIDEBAR - ADDON PANELS ==========
    # ADDON 1: AI Configuration
    if AI_CONFIG_AVAILABLE:
        ai_config = get_ai_config_manager()
        render_ai_config_sidebar(ai_config, selected_language)
    
    # ADDON 3: Data Manager
    if DATA_MANAGER_AVAILABLE:
        data_manager = get_data_manager()
        render_data_manager_sidebar(data_manager, selected_language)
    
    # ========== ANALYSES DICTIONARY ==========
    # Analyses existantes (PRÉSERVÉES - NON MODIFIÉES)
    ANALYSES = {
        t["analysis1_title"]: show_statistical_overview,
        t["analysis2_title"]: show_zero_scores,
        t["analysis5_title"]: show_correlation,
        t["analysis6_title"]: show_reliability,
        t["analysis7_title"]: show_performance_school,
        t["analysis10_title"]: show_gender_effect,
        t["analysis12_title"]: show_international_comparison,
        t["analysis13_title"]: show_language_comparison,
    }
    
    # ADDON 2: Ajouter Master Synthesis Report
    if SYNTHESIS_AVAILABLE:
        synthesis_title = t.get("synthesis_title", "[TARGET] Master Synthesis Report")
        ANALYSES[synthesis_title] = show_master_report
    
    # ========== ANALYSIS SELECTION ==========
    analysis = st.sidebar.radio(
        t["select_analysis"],
        options=list(ANALYSES.keys()),
        key="analysis_selector"
    )
    
    # ========== DATA LOADING ==========
    df = load_data()
    
    # ========== SESSION INDICATOR (ADDON 5) ==========
    if UX_COMPONENTS_AVAILABLE and df is not None:
        render_session_indicator(selected_language)
    
    # ========== CONFIDENTIALITY BANNER (ADDON 5) ==========
    if UX_COMPONENTS_AVAILABLE and DATA_MANAGER_AVAILABLE:
        render_confidentiality_banner(data_manager, selected_language)
    
    # ========== TEMPLATE SECTION (si pas de données) ==========
    if df is None:
        show_template_section()
    
    # ========== RUN SELECTED ANALYSIS ==========
    if df is not None:
        st.header(analysis)
        st.divider()
        
        selected_function = ANALYSES[analysis]
        error_handler = ErrorHandler(language=selected_language)
        
        # Exécuter l'analyse avec gestion d'erreur
        error_handler.wrap_analysis_function(selected_function, df, selected_language)
    
    # ========== FOOTER ==========
    if CREDITS_AVAILABLE:
        show_credits_fixed_footer(language=selected_language)


# ==================== ENTRY POINT ====================

if __name__ == "__main__":
    main()
