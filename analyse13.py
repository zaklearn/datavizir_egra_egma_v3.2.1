# ==================================================
# analyse13.py - Language of Instruction Comparison (Census)
# Refactored V3 - Cohen's d, generic multi-language support
# ==================================================

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from typing import Dict, List, Optional
from io import BytesIO

# Config
from config import translations

# Core modules
from core.ui_kit import (
    VariableSelector, ExportBar, ExportConfig,
    AnalysisHeader, ICONS, show_warning, render_divider
)
from core.cross_ai_service import (
    get_cross_ai_service, PromptTemplate,
    render_ai_interpretation_section
)
from core.export_manager import ExportManager
from core.data_service import MISSING_VALUES

# Credits
try:
    from credits import add_credits_to_word_report
    CREDITS_AVAILABLE = True
except ImportError:
    CREDITS_AVAILABLE = False


# ==================== LANGUAGE MAPPING ====================

LANGUAGE_MAPPING = {
    # English variants
    'english': 'English', 'eng': 'English', 'en': 'English',
    'anglais': 'English', 'English': 'English', 'ENGLISH': 'English',
    # Dutch variants
    'dutch': 'Dutch', 'nl': 'Dutch', 'nld': 'Dutch',
    'néerlandais': 'Dutch', 'Dutch': 'Dutch', 'DUTCH': 'Dutch',
    # French variants
    'french': 'French', 'fr': 'French', 'fra': 'French',
    'français': 'French', 'French': 'French', 'FRENCH': 'French',
    # Arabic variants
    'arabic': 'Arabic', 'ar': 'Arabic', 'ara': 'Arabic',
    'arabe': 'Arabic', 'Arabic': 'Arabic', 'ARABIC': 'Arabic',
    # Spanish variants
    'spanish': 'Spanish', 'es': 'Spanish', 'esp': 'Spanish',
    'espagnol': 'Spanish', 'Spanish': 'Spanish',
    # Portuguese
    'portuguese': 'Portuguese', 'pt': 'Portuguese', 'por': 'Portuguese',
}

LANGUAGE_COLORS = {
    'English': '#2196F3',
    'Dutch': '#FF9800',
    'French': '#4CAF50',
    'Arabic': '#9C27B0',
    'Spanish': '#F44336',
    'Portuguese': '#00BCD4'
}


# ==================== LANGUAGE STATISTICS ====================

def standardize_language(df: pd.DataFrame, lang_col: str) -> pd.DataFrame:
    """Standardize language column."""
    df = df.copy()
    if lang_col in df.columns:
        df['_language'] = df[lang_col].astype(str).str.strip().map(LANGUAGE_MAPPING)
        df = df.dropna(subset=['_language'])
    return df


def cohens_d_languages(df: pd.DataFrame, score_col: str,
                        lang1: str, lang2: str,
                        lang_col: str = '_language') -> Dict:
    """
    Cohen's d between two languages.
    Census: TRUE effect size.
    """
    g1 = df[df[lang_col] == lang1][score_col].dropna()
    g2 = df[df[lang_col] == lang2][score_col].dropna()
    
    g1 = g1[~g1.isin(MISSING_VALUES)]
    g2 = g2[~g2.isin(MISSING_VALUES)]
    
    n1, n2 = len(g1), len(g2)
    
    if n1 < 2 or n2 < 2:
        return {'cohens_d': None, 'magnitude': 'N/A', 'direction': 'N/A',
                'mean_1': None, 'mean_2': None}
    
    mean1, mean2 = g1.mean(), g2.mean()
    
    pooled_std = np.sqrt(
        (n1 * g1.var(ddof=0) + n2 * g2.var(ddof=0)) / (n1 + n2)
    )
    
    d = (mean1 - mean2) / pooled_std if pooled_std > 0 else 0
    
    abs_d = abs(d)
    if abs_d >= 0.8:
        magnitude = "[CRIT] Large"
    elif abs_d >= 0.5:
        magnitude = "[WARN] Medium"
    elif abs_d >= 0.2:
        magnitude = "[NOTE] Small"
    else:
        magnitude = "[OK] Negligible"
    
    direction = f"{lang1} +" if d > 0 else f"{lang2} +" if d < 0 else "Equal"
    
    return {
        'cohens_d': round(d, 3),
        'magnitude': magnitude,
        'direction': direction,
        'mean_1': round(mean1, 2),
        'mean_2': round(mean2, 2),
        'diff': round(mean1 - mean2, 2),
        'n_1': n1,
        'n_2': n2
    }


def language_summary(df: pd.DataFrame, score_col: str,
                      lang_col: str = '_language') -> pd.DataFrame:
    """Summary statistics per language (generic N languages)."""
    results = []
    
    for lang in df[lang_col].dropna().unique():
        data = df[df[lang_col] == lang][score_col].dropna()
        data = data[~data.isin(MISSING_VALUES)]
        
        if len(data) > 0:
            results.append({
                'language': lang,
                'n': len(data),
                'mean': round(data.mean(), 2),
                'std': round(data.std(ddof=0), 2),
                'median': round(data.median(), 2),
                'pct_zero': round((data == 0).sum() / len(data) * 100, 1)
            })
    
    return pd.DataFrame(results).sort_values('mean', ascending=False)


def language_gap_by_school(df: pd.DataFrame, score_col: str,
                            lang1: str, lang2: str,
                            school_col: str = 'school',
                            lang_col: str = '_language') -> pd.DataFrame:
    """Cohen's d between languages BY SCHOOL."""
    if school_col not in df.columns:
        return pd.DataFrame()
    
    results = []
    
    for school in df[school_col].dropna().unique():
        school_df = df[df[school_col] == school]
        langs = school_df[lang_col].unique()
        
        if lang1 in langs and lang2 in langs:
            effect = cohens_d_languages(school_df, score_col, lang1, lang2, lang_col)
            if effect['cohens_d'] is not None:
                results.append({
                    'school': school,
                    'cohens_d': effect['cohens_d'],
                    'magnitude': effect['magnitude'],
                    'direction': effect['direction'],
                    f'n_{lang1}': effect['n_1'],
                    f'n_{lang2}': effect['n_2']
                })
    
    return pd.DataFrame(results).sort_values('cohens_d', key=abs, ascending=False)


def language_effect_by_ses(df: pd.DataFrame, score_col: str,
                            lang1: str, lang2: str,
                            ses_col: str = 'ses_quintile',
                            lang_col: str = '_language') -> pd.DataFrame:
    """Language effect within each SES level (confound control)."""
    if ses_col not in df.columns:
        return pd.DataFrame()
    
    results = []
    
    for ses in sorted(df[ses_col].dropna().unique()):
        ses_df = df[df[ses_col] == ses]
        effect = cohens_d_languages(ses_df, score_col, lang1, lang2, lang_col)
        
        if effect['cohens_d'] is not None:
            results.append({
                'ses_level': ses,
                'cohens_d': effect['cohens_d'],
                'magnitude': effect['magnitude'],
                'direction': effect['direction']
            })
    
    return pd.DataFrame(results)


def performance_levels_by_language(df: pd.DataFrame, score_col: str,
                                    lang_col: str = '_language') -> pd.DataFrame:
    """% students per performance level BY language."""
    def classify(score):
        if pd.isna(score) or score in MISSING_VALUES:
            return None
        if score == 0:
            return 'Non-reader'
        elif score <= 19:
            return 'Emergent'
        elif score <= 44:
            return 'Beginner'
        else:
            return 'Established'
    
    data = df[[score_col, lang_col]].copy()
    data['level'] = data[score_col].apply(classify)
    data = data.dropna(subset=['level'])
    
    crosstab = pd.crosstab(data[lang_col], data['level'], normalize='index') * 100
    
    order = ['Non-reader', 'Emergent', 'Beginner', 'Established']
    crosstab = crosstab.reindex(columns=[c for c in order if c in crosstab.columns])
    
    return crosstab.round(1)


# ==================== VISUALIZATIONS ====================

def create_language_comparison_chart(summary_df: pd.DataFrame, 
                                      var_name: str, language: str) -> go.Figure:
    """Bar chart comparing languages."""
    colors = [LANGUAGE_COLORS.get(lang, '#607D8B') for lang in summary_df['language']]
    
    fig = go.Figure(go.Bar(
        x=summary_df['language'],
        y=summary_df['mean'],
        marker_color=colors,
        text=[f"{m:.1f}" for m in summary_df['mean']],
        textposition='outside',
        error_y=dict(type='data', array=summary_df['std'], visible=True)
    ))
    
    title = {
        "en": f"Mean {var_name} by Language of Instruction",
        "fr": f"Moyenne {var_name} par Langue d'Enseignement",
        "ar": f"متوسط {var_name} حسب لغة التدريس"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=400,
        yaxis_title=var_name
    )
    
    return fig


def create_effect_size_chart(effect_df: pd.DataFrame, 
                              lang1: str, lang2: str, language: str) -> go.Figure:
    """Horizontal bar chart of Cohen's d."""
    colors = []
    for d in effect_df['cohens_d']:
        if d is None:
            colors.append('gray')
        elif d > 0:
            colors.append(LANGUAGE_COLORS.get(lang1, '#2196F3'))
        else:
            colors.append(LANGUAGE_COLORS.get(lang2, '#FF9800'))
    
    fig = go.Figure(go.Bar(
        x=effect_df['cohens_d'],
        y=effect_df['variable'],
        orientation='h',
        marker_color=colors,
        text=[f"{d:.2f}" if d else "N/A" for d in effect_df['cohens_d']],
        textposition='outside'
    ))
    
    fig.add_vline(x=0, line_color="black", line_width=2)
    fig.add_vline(x=0.2, line_dash="dot", line_color="gray")
    fig.add_vline(x=-0.2, line_dash="dot", line_color="gray")
    fig.add_vline(x=0.5, line_dash="dash", line_color="orange")
    fig.add_vline(x=-0.5, line_dash="dash", line_color="orange")
    
    title = {
        "en": f"Language Gap (Cohen's d) - {lang1} vs {lang2}",
        "fr": f"Écart Langue (Cohen's d) - {lang1} vs {lang2}",
        "ar": f"فجوة اللغة (Cohen's d)"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=400,
        xaxis_title="Cohen's d"
    )
    
    return fig


def create_school_language_chart(school_df: pd.DataFrame, language: str) -> go.Figure:
    """Bar chart of Cohen's d by school."""
    if school_df.empty:
        return None
    
    colors = ['#2196F3' if d > 0 else '#FF9800' for d in school_df['cohens_d']]
    
    fig = go.Figure(go.Bar(
        x=school_df['school'],
        y=school_df['cohens_d'],
        marker_color=colors,
        text=[f"{d:.2f}" for d in school_df['cohens_d']],
        textposition='outside'
    ))
    
    fig.add_hline(y=0, line_color="black")
    
    title = {
        "en": "Language Effect by School (Cohen's d)",
        "fr": "Effet Langue par École (Cohen's d)",
        "ar": "تأثير اللغة حسب المدرسة"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=400,
        xaxis_tickangle=-45
    )
    
    return fig


# ==================== MAIN FUNCTION ====================

def show_language_comparison(df: pd.DataFrame, language: str):
    """
    Language of Instruction Comparison - Census.
    Generic multi-language support with Cohen's d.
    """
    t = translations[language]
    
    # ========== HEADER ==========
    header = AnalysisHeader(
        t.get("title_language_comparison", "Language of Instruction Comparison"),
        language, icon="[LANG]"
    )
    
    census_note = {
        "en": "Census data: Language differences are TRUE population differences.",
        "fr": "Données census : Les écarts sont de VRAIES différences de population.",
        "ar": "بيانات التعداد: الاختلافات هي اختلافات حقيقية."
    }
    
    # Find language column
    lang_col = None
    for col in ['language_teaching', 'language', 'lang', 'langue']:
        if col in df.columns:
            lang_col = col
            break
    
    if not lang_col:
        st.error(t.get("no_language_column", "No language of instruction column found."))
        return
    
    # Standardize
    df_analysis = standardize_language(df, lang_col)
    languages = sorted(df_analysis['_language'].unique())
    
    if len(languages) < 2:
        show_warning(t.get("insufficient_languages", "At least 2 languages needed for comparison."))
        return
    
    # Count per language
    lang_counts = df_analysis['_language'].value_counts().to_dict()
    
    header.render(
        description=census_note.get(language, census_note["en"]),
        metrics={lang: lang_counts.get(lang, 0) for lang in languages[:3]}
    )
    
    # ========== LANGUAGE PAIR SELECTION ==========
    st.subheader(f"🔤 {t.get('select_languages', 'Select Languages')}")
    
    col1, col2 = st.columns(2)
    with col1:
        lang1 = st.selectbox(t.get("language_1", "Language 1"), languages, index=0)
    with col2:
        lang2_options = [l for l in languages if l != lang1]
        lang2 = st.selectbox(t.get("language_2", "Language 2"), lang2_options, index=0)
    
    render_divider()
    
    # ========== VARIABLE SELECTION ==========
    selector = VariableSelector(df_analysis, language, key_prefix="lang_")
    selected_egra, selected_egma = selector.render()
    selected_columns = selected_egra + selected_egma
    
    if not selected_columns:
        show_warning(t.get("warning_select_variable", "Select at least one variable."))
        return
    
    # ========== COMPUTE STATISTICS ==========
    effect_data = []
    
    for col in selected_columns:
        col_name = t.get("columns_of_interest", {}).get(col, col)
        effect = cohens_d_languages(df_analysis, col, lang1, lang2, '_language')
        
        effect_data.append({
            'variable': col_name,
            'variable_code': col,
            f'{lang1}_mean': effect['mean_1'],
            f'{lang2}_mean': effect['mean_2'],
            'diff': effect['diff'],
            'cohens_d': effect['cohens_d'],
            'magnitude': effect['magnitude'],
            'direction': effect['direction']
        })
    
    effect_df = pd.DataFrame(effect_data)
    
    # ========== KPIs ==========
    st.subheader(f"{ICONS['stats']} {t.get('key_metrics', 'Key Metrics')}")
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(lang1, f"{lang_counts.get(lang1, 0):,}")
    col2.metric(lang2, f"{lang_counts.get(lang2, 0):,}")
    
    large_gaps = effect_df[effect_df['cohens_d'].abs() >= 0.5] if effect_df['cohens_d'].notna().any() else pd.DataFrame()
    col3.metric(t.get("large_gaps", "Large Gaps (|d|≥0.5)"), len(large_gaps))
    
    # Average effect direction
    if effect_df['cohens_d'].notna().any():
        avg_d = effect_df['cohens_d'].mean()
        direction = f"{lang1} +" if avg_d > 0 else f"{lang2} +"
        col4.metric(t.get("overall_direction", "Overall"), direction)
    
    render_divider()
    
    # ========== TABS ==========
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        f"[CHART] {t.get('comparison', 'Comparison')}",
        f"[STAT] {t.get('effect_sizes', 'Effect Sizes')}",
        f"[SCH] {t.get('by_school', 'By School')}",
        f"💰 {t.get('by_ses', 'By SES')}",
        f"📚 {t.get('by_level', 'By Level')}"
    ])
    
    # TAB 1: Comparison
    with tab1:
        display_df = effect_df[['variable', f'{lang1}_mean', f'{lang2}_mean', 'diff', 'direction']].copy()
        display_df.columns = [
            t.get("variable", "Variable"),
            lang1, lang2,
            t.get("difference", "Difference"),
            t.get("direction", "Direction")
        ]
        st.dataframe(display_df, use_container_width=True, hide_index=True)
        
        # Chart for first variable
        if selected_columns:
            var = selected_columns[0]
            summary = language_summary(df_analysis, var, '_language')
            var_name = t.get("columns_of_interest", {}).get(var, var)
            fig = create_language_comparison_chart(summary, var_name, language)
            st.plotly_chart(fig, use_container_width=True)
    
    # TAB 2: Effect Sizes
    with tab2:
        display_effect = effect_df[['variable', 'cohens_d', 'magnitude', 'direction']].copy()
        display_effect.columns = [
            t.get("variable", "Variable"),
            "Cohen's d",
            t.get("magnitude", "Magnitude"),
            t.get("direction", "Direction")
        ]
        st.dataframe(display_effect, use_container_width=True, hide_index=True)
        
        fig_effect = create_effect_size_chart(effect_df, lang1, lang2, language)
        st.plotly_chart(fig_effect, use_container_width=True)
        
        st.info("Cohen (1988): |d| < 0.2 = Negligible, 0.2-0.5 = Small, 0.5-0.8 = Medium, ≥0.8 = Large")
    
    # TAB 3: By School
    with tab3:
        if 'school' in df_analysis.columns:
            school_var = st.selectbox(
                t.get("select_variable", "Variable"),
                selected_columns,
                format_func=lambda x: t.get("columns_of_interest", {}).get(x, x),
                key="lang_school_var"
            )
            
            school_df = language_gap_by_school(df_analysis, school_var, lang1, lang2, 'school', '_language')
            
            if not school_df.empty:
                st.dataframe(school_df, use_container_width=True, hide_index=True)
                
                fig_school = create_school_language_chart(school_df, language)
                if fig_school:
                    st.plotly_chart(fig_school, use_container_width=True)
            else:
                st.info(t.get("no_bilingual_schools", "No schools with both languages"))
        else:
            st.info(t.get("no_school_column", "School column not available"))
    
    # TAB 4: By SES (Confound Control)
    with tab4:
        ses_cols = [c for c in ['ses_quintile', 'ses', 'quintile', 'wealth_index'] if c in df_analysis.columns]
        
        if ses_cols:
            ses_col = ses_cols[0]
            ses_var = st.selectbox(
                t.get("select_variable", "Variable"),
                selected_columns,
                format_func=lambda x: t.get("columns_of_interest", {}).get(x, x),
                key="lang_ses_var"
            )
            
            ses_df = language_effect_by_ses(df_analysis, ses_var, lang1, lang2, ses_col, '_language')
            
            if not ses_df.empty:
                st.markdown(f"**{t.get('ses_control', 'Language effect controlling for SES')}**")
                st.dataframe(ses_df, use_container_width=True, hide_index=True)
                
                # Interpretation
                if len(ses_df) > 1:
                    d_values = ses_df['cohens_d'].dropna()
                    if len(d_values) > 0:
                        if all(abs(d) < 0.2 for d in d_values):
                            st.success(t.get("ses_confound", "[!] Effect disappears when controlling SES - potential confound"))
                        elif all(d > 0 for d in d_values) or all(d < 0 for d in d_values):
                            st.info(t.get("ses_consistent", "[OK] Effect persists across SES levels"))
        else:
            st.info(t.get("no_ses", "SES column not available for confound analysis"))
    
    # TAB 5: By Performance Level
    with tab5:
        cwpm_cols = [c for c in ['cwpm', 'orf'] if c in selected_columns]
        
        if cwpm_cols:
            level_df = performance_levels_by_language(df_analysis, cwpm_cols[0], '_language')
            
            if not level_df.empty:
                st.dataframe(level_df, use_container_width=True)
                
                # Stacked bar
                colors = {'Non-reader': '#D32F2F', 'Emergent': '#FF9800',
                          'Beginner': '#FFC107', 'Established': '#4CAF50'}
                
                fig_level = go.Figure()
                for level in ['Non-reader', 'Emergent', 'Beginner', 'Established']:
                    if level in level_df.columns:
                        fig_level.add_trace(go.Bar(
                            name=level,
                            x=level_df.index,
                            y=level_df[level],
                            marker_color=colors[level]
                        ))
                
                fig_level.update_layout(barmode='stack', height=400,
                                        title=t.get("levels_by_language", "Performance Levels by Language"))
                st.plotly_chart(fig_level, use_container_width=True)
        else:
            st.info(t.get("select_cwpm", "Select cwpm/orf for level analysis"))
    
    render_divider()
    
    # ========== AI ==========
    st.subheader(f"{ICONS['ai']} AI Interpretation")
    ai_service = get_cross_ai_service(language)
    
    if ai_service.is_available:
        summary = effect_df[['variable', 'cohens_d', 'direction']].to_string(index=False)
        ai_data = {"language_data": summary, "lang1": lang1, "lang2": lang2}
        render_ai_interpretation_section(ai_service, PromptTemplate.LANGUAGE, ai_data, language)
    
    render_divider()
    
    # ========== EXPORT ==========
    export_bar = ExportBar("language", language,
                           ExportConfig(enable_excel=False, enable_word=True, enable_csv=True))
    
    csv_data = effect_df.to_csv(index=False).encode('utf-8-sig')
    
    word_key = "lang_word"
    excel_key = "lang_excel"
    
    def gen_word():
        doc = _create_word_report(effect_df, lang1, lang2, t, language)
        buf = BytesIO()
        doc.save(buf)
        buf.seek(0)
        st.session_state[word_key] = buf.getvalue()
    
    def gen_excel():
        manager = ExportManager(language)
        sheets = {"Language_Effect": effect_df}
        st.session_state[excel_key] = manager.export_to_excel(sheets)
    
    export_bar.render(
        csv_data=csv_data,
        word_data=st.session_state.get(word_key),
        excel_data=st.session_state.get(excel_key),
        on_word=gen_word if word_key not in st.session_state else None,
        on_excel=gen_excel if excel_key not in st.session_state else None
    )


# ==================== WORD REPORT ====================

def _create_word_report(effect_df: pd.DataFrame, lang1: str, lang2: str,
                        t: Dict, language: str):
    """Create Word report."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    
    doc = Document()
    
    title = doc.add_heading(f"Language of Instruction Analysis: {lang1} vs {lang2}", level=1)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph("Census context: Differences are TRUE population differences.")
    doc.add_paragraph("")
    
    # Effect sizes table
    doc.add_heading("Effect Sizes (Cohen's d)", level=2)
    
    table = doc.add_table(rows=len(effect_df) + 1, cols=5)
    table.style = 'Table Grid'
    
    headers = ["Variable", f"{lang1} Mean", f"{lang2} Mean", "Cohen's d", "Magnitude"]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    
    for i, (_, row) in enumerate(effect_df.iterrows()):
        cells = table.rows[i + 1].cells
        cells[0].text = row['variable']
        cells[1].text = f"{row[f'{lang1}_mean']:.2f}" if row[f'{lang1}_mean'] else "N/A"
        cells[2].text = f"{row[f'{lang2}_mean']:.2f}" if row[f'{lang2}_mean'] else "N/A"
        cells[3].text = f"{row['cohens_d']:.3f}" if row['cohens_d'] else "N/A"
        cells[4].text = row['magnitude']
    
    doc.add_paragraph("")
    doc.add_heading("Reference", level=2)
    doc.add_paragraph("• Cohen (1988): |d| < 0.2 Negligible, 0.2-0.5 Small, 0.5-0.8 Medium, ≥0.8 Large")
    doc.add_paragraph("• UNESCO: Mother tongue instruction typically shows advantage")
    
    if CREDITS_AVAILABLE:
        add_credits_to_word_report(doc, language=language)
    
    return doc
