# ==================================================
# analyse10.py - Gender Effect Analysis (Census)
# Refactored V3 - Cohen's d, GPI, no hypothesis tests
# ==================================================

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from typing import Dict, List, Optional, Tuple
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


# ==================== CONSTANTS ====================

# Gender mapping (flexible)
GENDER_MAPPING = {
    1: 'Boy', 0: 'Girl', '1': 'Boy', '0': 'Girl',
    'M': 'Boy', 'F': 'Girl', 'm': 'Boy', 'f': 'Girl',
    'Male': 'Boy', 'Female': 'Girl',
    'Garçon': 'Boy', 'Fille': 'Girl',
    'Boy': 'Boy', 'Girl': 'Girl'
}

GENDER_LABELS = {
    "en": {'Boy': 'Boys', 'Girl': 'Girls'},
    "fr": {'Boy': 'Garçons', 'Girl': 'Filles'},
    "ar": {'Boy': 'ذكور', 'Girl': 'إناث'}
}

# UNESCO GPI thresholds
GPI_PARITY_LOW = 0.97
GPI_PARITY_HIGH = 1.03

# RTI reading levels
RTI_LEVELS = ['non_reader', 'emergent', 'beginner', 'established']


# ==================== GENDER STATISTICS ====================

def standardize_gender(df: pd.DataFrame, gender_col: str = 'stgender') -> pd.DataFrame:
    """Standardize gender column to Boy/Girl."""
    df = df.copy()
    if gender_col in df.columns:
        df['_gender'] = df[gender_col].map(GENDER_MAPPING)
        df = df.dropna(subset=['_gender'])
    return df


def cohens_d_gender(df: pd.DataFrame, score_col: str, 
                    gender_col: str = '_gender') -> Dict:
    """
    Cohen's d for gender gap.
    Census: TRUE effect size, not estimate.
    """
    boys = df[df[gender_col] == 'Boy'][score_col].dropna()
    girls = df[df[gender_col] == 'Girl'][score_col].dropna()
    
    boys = boys[~boys.isin(MISSING_VALUES)]
    girls = girls[~girls.isin(MISSING_VALUES)]
    
    n_boys, n_girls = len(boys), len(girls)
    
    if n_boys < 2 or n_girls < 2:
        return {'cohens_d': None, 'magnitude': 'N/A', 'direction': 'N/A',
                'boys_mean': None, 'girls_mean': None, 'n_boys': n_boys, 'n_girls': n_girls}
    
    boys_mean, girls_mean = boys.mean(), girls.mean()
    
    # Pooled std (ddof=0 for census)
    pooled_std = np.sqrt(
        (n_boys * boys.var(ddof=0) + n_girls * girls.var(ddof=0)) / (n_boys + n_girls)
    )
    
    d = (boys_mean - girls_mean) / pooled_std if pooled_std > 0 else 0
    
    # Classification
    abs_d = abs(d)
    if abs_d >= 0.8:
        magnitude = "[CRIT] Large"
    elif abs_d >= 0.5:
        magnitude = "[WARN] Medium"
    elif abs_d >= 0.2:
        magnitude = "[NOTE] Small"
    else:
        magnitude = "[OK] Negligible"
    
    direction = "Boys +" if d > 0 else "Girls +" if d < 0 else "Equal"
    
    return {
        'cohens_d': round(d, 3),
        'magnitude': magnitude,
        'direction': direction,
        'boys_mean': round(boys_mean, 2),
        'girls_mean': round(girls_mean, 2),
        'diff': round(boys_mean - girls_mean, 2),
        'n_boys': n_boys,
        'n_girls': n_girls
    }


def gender_parity_index(df: pd.DataFrame, score_col: str,
                        gender_col: str = '_gender') -> Dict:
    """
    UNESCO Gender Parity Index.
    GPI = Girls mean / Boys mean
    
    - GPI = 1.0: Perfect parity
    - GPI < 1.0: Boys advantage
    - GPI > 1.0: Girls advantage
    - 0.97 ≤ GPI ≤ 1.03: Parity (UNESCO threshold)
    """
    boys = df[df[gender_col] == 'Boy'][score_col].dropna()
    girls = df[df[gender_col] == 'Girl'][score_col].dropna()
    
    boys = boys[~boys.isin(MISSING_VALUES)]
    girls = girls[~girls.isin(MISSING_VALUES)]
    
    boys_mean = boys.mean() if len(boys) > 0 else 0
    girls_mean = girls.mean() if len(girls) > 0 else 0
    
    gpi = girls_mean / boys_mean if boys_mean > 0 else None
    
    if gpi is None:
        status = "N/A"
    elif GPI_PARITY_LOW <= gpi <= GPI_PARITY_HIGH:
        status = "[OK] Parity"
    elif gpi < GPI_PARITY_LOW:
        status = "🔵 Boys advantage"
    else:
        status = "🩷 Girls advantage"
    
    return {
        'gpi': round(gpi, 3) if gpi else None,
        'status': status,
        'girls_mean': round(girls_mean, 2),
        'boys_mean': round(boys_mean, 2)
    }


def gender_by_performance_level(df: pd.DataFrame, score_col: str,
                                 gender_col: str = '_gender') -> pd.DataFrame:
    """% students per performance level BY gender."""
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
    
    data = df[[score_col, gender_col]].copy()
    data['level'] = data[score_col].apply(classify)
    data = data.dropna(subset=['level'])
    
    crosstab = pd.crosstab(data[gender_col], data['level'], normalize='index') * 100
    
    # Reorder
    order = ['Non-reader', 'Emergent', 'Beginner', 'Established']
    crosstab = crosstab.reindex(columns=[c for c in order if c in crosstab.columns])
    
    return crosstab.round(1)


def gender_gap_by_school(df: pd.DataFrame, score_col: str,
                          school_col: str = 'school',
                          gender_col: str = '_gender') -> pd.DataFrame:
    """Cohen's d per school - identify where gap is largest."""
    results = []
    
    for school in df[school_col].dropna().unique():
        school_df = df[df[school_col] == school]
        effect = cohens_d_gender(school_df, score_col, gender_col)
        
        if effect['cohens_d'] is not None:
            results.append({
                'school': school,
                'cohens_d': effect['cohens_d'],
                'magnitude': effect['magnitude'],
                'direction': effect['direction'],
                'n': effect['n_boys'] + effect['n_girls']
            })
    
    return pd.DataFrame(results).sort_values('cohens_d', key=abs, ascending=False)


# ==================== VISUALIZATIONS ====================

def create_gender_comparison_chart(effect_df: pd.DataFrame, language: str) -> go.Figure:
    """Grouped bar chart boys vs girls means."""
    labels = GENDER_LABELS.get(language, GENDER_LABELS["en"])
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        name=labels['Boy'],
        x=effect_df['variable'],
        y=effect_df['boys_mean'],
        marker_color='#2196F3'
    ))
    
    fig.add_trace(go.Bar(
        name=labels['Girl'],
        x=effect_df['variable'],
        y=effect_df['girls_mean'],
        marker_color='#E91E63'
    ))
    
    title = {
        "en": "Mean Scores by Gender",
        "fr": "Scores Moyens par Genre",
        "ar": "متوسط الدرجات حسب الجنس"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        barmode='group',
        height=400,
        xaxis_tickangle=-45
    )
    
    return fig


def create_effect_size_chart(effect_df: pd.DataFrame, language: str) -> go.Figure:
    """Horizontal bar chart of Cohen's d."""
    colors = []
    for d in effect_df['cohens_d']:
        if d is None:
            colors.append('gray')
        elif d > 0:
            colors.append('#2196F3')  # Boys advantage = blue
        else:
            colors.append('#E91E63')  # Girls advantage = pink
    
    fig = go.Figure(go.Bar(
        x=effect_df['cohens_d'],
        y=effect_df['variable'],
        orientation='h',
        marker_color=colors,
        text=[f"{d:.2f}" if d else "N/A" for d in effect_df['cohens_d']],
        textposition='outside'
    ))
    
    # Reference lines
    fig.add_vline(x=0, line_color="black", line_width=2)
    fig.add_vline(x=0.2, line_dash="dot", line_color="gray")
    fig.add_vline(x=-0.2, line_dash="dot", line_color="gray")
    fig.add_vline(x=0.5, line_dash="dash", line_color="orange")
    fig.add_vline(x=-0.5, line_dash="dash", line_color="orange")
    
    title = {
        "en": "Gender Gap (Cohen's d) - Blue=Boys+, Pink=Girls+",
        "fr": "Écart Genre (Cohen's d) - Bleu=Garçons+, Rose=Filles+",
        "ar": "فجوة الجنس (Cohen's d)"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=400,
        xaxis_title="Cohen's d"
    )
    
    return fig


def create_gpi_chart(gpi_df: pd.DataFrame, language: str) -> go.Figure:
    """GPI bar chart with parity zone."""
    fig = go.Figure()
    
    # Parity zone
    fig.add_hrect(y0=GPI_PARITY_LOW, y1=GPI_PARITY_HIGH, 
                  fillcolor="lightgreen", opacity=0.3,
                  annotation_text="Parity Zone", annotation_position="top left")
    
    colors = []
    for gpi in gpi_df['gpi']:
        if gpi is None:
            colors.append('gray')
        elif GPI_PARITY_LOW <= gpi <= GPI_PARITY_HIGH:
            colors.append('#4CAF50')
        elif gpi < GPI_PARITY_LOW:
            colors.append('#2196F3')
        else:
            colors.append('#E91E63')
    
    fig.add_trace(go.Bar(
        x=gpi_df['variable'],
        y=gpi_df['gpi'],
        marker_color=colors,
        text=[f"{g:.2f}" if g else "N/A" for g in gpi_df['gpi']],
        textposition='outside'
    ))
    
    fig.add_hline(y=1.0, line_dash="solid", line_color="black", line_width=2)
    
    title = {
        "en": "Gender Parity Index (UNESCO) - GPI=1 is parity",
        "fr": "Indice de Parité de Genre (UNESCO) - GPI=1 = parité",
        "ar": "مؤشر التكافؤ بين الجنسين (UNESCO)"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=400,
        yaxis_range=[0.5, 1.5],
        xaxis_tickangle=-45
    )
    
    return fig


def create_gender_school_heatmap(school_df: pd.DataFrame, language: str) -> go.Figure:
    """Heatmap of Cohen's d by school."""
    if school_df.empty:
        return None
    
    fig = go.Figure(go.Bar(
        x=school_df['school'],
        y=school_df['cohens_d'],
        marker_color=['#2196F3' if d > 0 else '#E91E63' for d in school_df['cohens_d']],
        text=[f"{d:.2f}" for d in school_df['cohens_d']],
        textposition='outside'
    ))
    
    fig.add_hline(y=0, line_color="black")
    
    title = {
        "en": "Gender Gap by School (Cohen's d)",
        "fr": "Écart Genre par École (Cohen's d)",
        "ar": "فجوة الجنس حسب المدرسة"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=400,
        xaxis_tickangle=-45
    )
    
    return fig


# ==================== MAIN FUNCTION ====================

def show_gender_effect(df: pd.DataFrame, language: str):
    """
    Gender Effect Analysis - Census Adapted.
    Uses Cohen's d and GPI instead of hypothesis tests.
    """
    t = translations[language]
    gender_labels = GENDER_LABELS.get(language, GENDER_LABELS["en"])
    
    # ========== HEADER ==========
    header = AnalysisHeader(
        t.get("title_gender_effect", "Gender Effect Analysis"),
        language, icon="[GEN]"
    )
    
    census_note = {
        "en": "Census data: Gender gaps are TRUE population differences. Effect sizes measure magnitude.",
        "fr": "Données census : Les écarts sont de VRAIES différences de population.",
        "ar": "بيانات التعداد: الفجوات هي اختلافات حقيقية."
    }
    
    # Find gender column
    gender_col = None
    for col in ['stgender', 'gender', 'Gender', 'GENDER', 'sexe', 'Sexe']:
        if col in df.columns:
            gender_col = col
            break
    
    if not gender_col:
        st.error(t.get("no_gender_column", "No gender column found."))
        return
    
    # Standardize
    df_analysis = standardize_gender(df, gender_col)
    
    n_boys = len(df_analysis[df_analysis['_gender'] == 'Boy'])
    n_girls = len(df_analysis[df_analysis['_gender'] == 'Girl'])
    
    header.render(
        description=census_note.get(language, census_note["en"]),
        metrics={gender_labels['Boy']: n_boys, gender_labels['Girl']: n_girls}
    )
    
    if n_boys < 2 or n_girls < 2:
        show_warning("Insufficient data for gender comparison.")
        return
    
    # ========== VARIABLE SELECTION ==========
    selector = VariableSelector(df_analysis, language, key_prefix="gender_")
    selected_egra, selected_egma = selector.render()
    selected_columns = selected_egra + selected_egma
    
    if not selected_columns:
        show_warning(t.get("warning_select_variable", "Select at least one variable."))
        return
    
    # ========== COMPUTE STATISTICS ==========
    effect_data = []
    gpi_data = []
    
    for col in selected_columns:
        col_name = t.get("columns_of_interest", {}).get(col, col)
        
        effect = cohens_d_gender(df_analysis, col)
        gpi = gender_parity_index(df_analysis, col)
        
        effect_data.append({
            'variable': col_name,
            'variable_code': col,
            'boys_mean': effect['boys_mean'],
            'girls_mean': effect['girls_mean'],
            'diff': effect['diff'],
            'cohens_d': effect['cohens_d'],
            'magnitude': effect['magnitude'],
            'direction': effect['direction']
        })
        
        gpi_data.append({
            'variable': col_name,
            'variable_code': col,
            'gpi': gpi['gpi'],
            'status': gpi['status']
        })
    
    effect_df = pd.DataFrame(effect_data)
    gpi_df = pd.DataFrame(gpi_data)
    
    # ========== KPIs ==========
    st.subheader(f"{ICONS['stats']} {t.get('key_metrics', 'Key Metrics')}")
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(gender_labels['Boy'], f"{n_boys:,}")
    col2.metric(gender_labels['Girl'], f"{n_girls:,}")
    
    # Variables with large gaps
    large_gaps = effect_df[effect_df['cohens_d'].abs() >= 0.5] if effect_df['cohens_d'].notna().any() else pd.DataFrame()
    col3.metric(t.get("large_gaps", "Large Gaps (|d|≥0.5)"), len(large_gaps))
    
    # Variables at parity
    at_parity = gpi_df[gpi_df['status'] == "[OK] Parity"]
    col4.metric(t.get("at_parity", "At Parity (GPI)"), len(at_parity))
    
    render_divider()
    
    # ========== TABS ==========
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        f"[CHART] {t.get('comparison', 'Comparison')}",
        f"[STAT] {t.get('effect_sizes', 'Effect Sizes')}",
        f"[TARGET] {t.get('gpi', 'GPI (UNESCO)')}",
        f"[SCH] {t.get('by_school', 'By School')}",
        f"📚 {t.get('by_level', 'By Level')}"
    ])
    
    # TAB 1: Comparison
    with tab1:
        display_df = effect_df[['variable', 'boys_mean', 'girls_mean', 'diff', 'direction']].copy()
        display_df.columns = [
            t.get("variable", "Variable"),
            gender_labels['Boy'],
            gender_labels['Girl'],
            t.get("difference", "Difference"),
            t.get("direction", "Direction")
        ]
        st.dataframe(display_df, use_container_width=True, hide_index=True)
        
        fig_comp = create_gender_comparison_chart(effect_df, language)
        st.plotly_chart(fig_comp, use_container_width=True)
    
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
        
        fig_effect = create_effect_size_chart(effect_df, language)
        st.plotly_chart(fig_effect, use_container_width=True)
        
        st.info("Cohen (1988): |d| < 0.2 = Negligible, 0.2-0.5 = Small, 0.5-0.8 = Medium, ≥0.8 = Large")
    
    # TAB 3: GPI
    with tab3:
        st.markdown(f"**{t.get('gpi_explanation', 'GPI = Girls mean / Boys mean (UNESCO standard)')}**")
        
        display_gpi = gpi_df[['variable', 'gpi', 'status']].copy()
        display_gpi.columns = [t.get("variable", "Variable"), "GPI", t.get("status", "Status")]
        st.dataframe(display_gpi, use_container_width=True, hide_index=True)
        
        fig_gpi = create_gpi_chart(gpi_df, language)
        st.plotly_chart(fig_gpi, use_container_width=True)
        
        st.info(f"UNESCO Parity: {GPI_PARITY_LOW} ≤ GPI ≤ {GPI_PARITY_HIGH}")
    
    # TAB 4: By School
    with tab4:
        if 'school' in df_analysis.columns:
            school_var = st.selectbox(
                t.get("select_variable", "Variable"),
                selected_columns,
                format_func=lambda x: t.get("columns_of_interest", {}).get(x, x),
                key="gender_school_var"
            )
            
            school_df = gender_gap_by_school(df_analysis, school_var, 'school', '_gender')
            
            if not school_df.empty:
                st.dataframe(school_df, use_container_width=True, hide_index=True)
                
                fig_school = create_gender_school_heatmap(school_df, language)
                if fig_school:
                    st.plotly_chart(fig_school, use_container_width=True)
                
                # Alert for large gaps
                large_school_gaps = school_df[school_df['cohens_d'].abs() >= 0.5]
                if not large_school_gaps.empty:
                    schools = ", ".join(large_school_gaps['school'].tolist())
                    st.warning(f"[!] {t.get('large_gap_schools', 'Schools with large gender gaps')}: {schools}")
        else:
            st.info(t.get("no_school_column", "School column not available"))
    
    # TAB 5: By Performance Level
    with tab5:
        cwpm_cols = [c for c in ['cwpm', 'orf'] if c in selected_columns]
        
        if cwpm_cols:
            level_df = gender_by_performance_level(df_analysis, cwpm_cols[0], '_gender')
            
            if not level_df.empty:
                st.dataframe(level_df, use_container_width=True)
                
                # Stacked bar
                fig_level = go.Figure()
                colors = {'Non-reader': '#D32F2F', 'Emergent': '#FF9800',
                          'Beginner': '#FFC107', 'Established': '#4CAF50'}
                
                for level in ['Non-reader', 'Emergent', 'Beginner', 'Established']:
                    if level in level_df.columns:
                        fig_level.add_trace(go.Bar(
                            name=level,
                            x=[gender_labels.get(g, g) for g in level_df.index],
                            y=level_df[level],
                            marker_color=colors[level]
                        ))
                
                fig_level.update_layout(barmode='stack', height=400, 
                                        title=t.get("level_by_gender", "Performance Levels by Gender"))
                st.plotly_chart(fig_level, use_container_width=True)
        else:
            st.info(t.get("select_cwpm", "Select cwpm/orf for level analysis"))
    
    render_divider()
    
    # ========== AI ==========
    st.subheader(f"{ICONS['ai']} AI Interpretation")
    ai_service = get_cross_ai_service(language)
    
    if ai_service.is_available:
        summary = effect_df[['variable', 'cohens_d', 'direction']].to_string(index=False)
        ai_data = {"gender_data": summary, "n_boys": n_boys, "n_girls": n_girls}
        render_ai_interpretation_section(ai_service, PromptTemplate.GENDER, ai_data, language)
    
    render_divider()
    
    # ========== EXPORT ==========
    export_bar = ExportBar("gender", language,
                           ExportConfig(enable_excel=False, enable_word=True, enable_csv=True))
    
    # Merge for export
    export_df = effect_df.merge(gpi_df[['variable', 'gpi', 'status']], on='variable')
    csv_data = export_df.to_csv(index=False).encode('utf-8-sig')
    
    word_key = "gender_word"
    excel_key = "gender_excel"
    
    def gen_word():
        doc = _create_word_report(effect_df, gpi_df, t, language)
        buf = BytesIO()
        doc.save(buf)
        buf.seek(0)
        st.session_state[word_key] = buf.getvalue()
    
    def gen_excel():
        manager = ExportManager(language)
        sheets = {"Gender_Effect": export_df, "GPI": gpi_df}
        st.session_state[excel_key] = manager.export_to_excel(sheets)
    
    export_bar.render(
        csv_data=csv_data,
        word_data=st.session_state.get(word_key),
        excel_data=st.session_state.get(excel_key),
        on_word=gen_word if word_key not in st.session_state else None,
        on_excel=gen_excel if excel_key not in st.session_state else None
    )


# ==================== WORD REPORT ====================

def _create_word_report(effect_df: pd.DataFrame, gpi_df: pd.DataFrame,
                        t: Dict, language: str):
    """Create Word report with census-appropriate analysis."""
    from docx import Document
    from docx.shared import Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    
    doc = Document()
    
    title = doc.add_heading("Gender Effect Analysis - Census Data", level=1)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph(
        "Census context: Gender differences are TRUE population gaps. "
        "Cohen's d measures magnitude; GPI measures parity (UNESCO standard)."
    )
    doc.add_paragraph("")
    
    # Effect sizes
    doc.add_heading("Gender Effect Sizes (Cohen's d)", level=2)
    
    table = doc.add_table(rows=len(effect_df) + 1, cols=5)
    table.style = 'Table Grid'
    
    headers = ["Variable", "Boys Mean", "Girls Mean", "Cohen's d", "Magnitude"]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    
    for i, (_, row) in enumerate(effect_df.iterrows()):
        cells = table.rows[i + 1].cells
        cells[0].text = row['variable']
        cells[1].text = f"{row['boys_mean']:.2f}" if row['boys_mean'] else "N/A"
        cells[2].text = f"{row['girls_mean']:.2f}" if row['girls_mean'] else "N/A"
        cells[3].text = f"{row['cohens_d']:.3f}" if row['cohens_d'] else "N/A"
        cells[4].text = row['magnitude']
    
    doc.add_paragraph("")
    
    # GPI
    doc.add_heading("Gender Parity Index (UNESCO)", level=2)
    
    table2 = doc.add_table(rows=len(gpi_df) + 1, cols=3)
    table2.style = 'Table Grid'
    
    for i, h in enumerate(["Variable", "GPI", "Status"]):
        table2.rows[0].cells[i].text = h
    
    for i, (_, row) in enumerate(gpi_df.iterrows()):
        cells = table2.rows[i + 1].cells
        cells[0].text = row['variable']
        cells[1].text = f"{row['gpi']:.3f}" if row['gpi'] else "N/A"
        cells[2].text = row['status']
    
    doc.add_paragraph("")
    doc.add_heading("Reference", level=2)
    doc.add_paragraph("• Cohen's d: |d| < 0.2 Negligible, 0.2-0.5 Small, 0.5-0.8 Medium, ≥0.8 Large")
    doc.add_paragraph("• GPI: 0.97-1.03 = Parity (UNESCO)")
    
    if CREDITS_AVAILABLE:
        add_credits_to_word_report(doc, language=language)
    
    return doc
