# ==================================================
# analyse7.py - School Performance Comparison (Census)
# Refactored V3 - Effect sizes instead of hypothesis tests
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

# RTI Reading Performance Levels
RTI_LEVELS = {
    'non_reader': (0, 0),
    'emergent': (1, 19),
    'beginner': (20, 44),
    'established': (45, float('inf'))
}

RTI_LABELS = {
    "en": {'non_reader': 'Non-reader (0)', 'emergent': 'Emergent (1-19)', 
           'beginner': 'Beginner (20-44)', 'established': 'Established (45+)'},
    "fr": {'non_reader': 'Non-lecteur (0)', 'emergent': 'Émergent (1-19)',
           'beginner': 'Débutant (20-44)', 'established': 'Établi (45+)'},
    "ar": {'non_reader': 'غير قارئ (0)', 'emergent': 'ناشئ (1-19)',
           'beginner': 'مبتدئ (20-44)', 'established': 'متمكن (45+)'}
}

# Cohen's d thresholds
COHENS_D_THRESHOLDS = {
    'negligible': (0, 0.2),
    'small': (0.2, 0.5),
    'medium': (0.5, 0.8),
    'large': (0.8, float('inf'))
}


# ==================== EFFECT SIZE CALCULATIONS ====================

def calculate_eta_squared(df: pd.DataFrame, score_col: str, group_col: str = 'school') -> Dict:
    """
    Calculate Eta² (proportion of variance explained by group).
    For CENSUS: This is the TRUE proportion, not an estimate.
    
    η² = SS_between / SS_total
    """
    data = df[[score_col, group_col]].dropna()
    data = data[~data[score_col].isin(MISSING_VALUES)]
    
    if len(data) < 2:
        return {'eta_squared': None, 'interpretation': 'Insufficient data'}
    
    grand_mean = data[score_col].mean()
    
    # SS_total
    ss_total = ((data[score_col] - grand_mean) ** 2).sum()
    
    if ss_total == 0:
        return {'eta_squared': 0, 'interpretation': 'No variance'}
    
    # SS_between
    group_stats = data.groupby(group_col)[score_col].agg(['mean', 'count'])
    ss_between = sum(
        row['count'] * (row['mean'] - grand_mean) ** 2
        for _, row in group_stats.iterrows()
    )
    
    eta2 = ss_between / ss_total
    
    # Interpretation (Cohen, 1988)
    if eta2 >= 0.14:
        interp = "Large"
    elif eta2 >= 0.06:
        interp = "Medium"
    elif eta2 >= 0.01:
        interp = "Small"
    else:
        interp = "Negligible"
    
    return {
        'eta_squared': round(eta2, 4),
        'variance_explained_pct': round(eta2 * 100, 1),
        'interpretation': interp
    }


def calculate_cohens_d(group1: pd.Series, group2: pd.Series) -> float:
    """
    Cohen's d with pooled std (ddof=0 for census).
    d = (M1 - M2) / pooled_std
    """
    n1, n2 = len(group1), len(group2)
    if n1 < 2 or n2 < 2:
        return None
    
    var1 = group1.var(ddof=0)
    var2 = group2.var(ddof=0)
    
    pooled_std = np.sqrt((n1 * var1 + n2 * var2) / (n1 + n2))
    
    if pooled_std == 0:
        return 0
    
    return (group1.mean() - group2.mean()) / pooled_std


def cohens_d_pairwise(df: pd.DataFrame, score_col: str, school_col: str = 'school') -> pd.DataFrame:
    """
    Cohen's d for each pair of schools.
    For CENSUS: These are TRUE standardized differences.
    """
    data = df[[score_col, school_col]].dropna()
    data = data[~data[score_col].isin(MISSING_VALUES)]
    
    schools = data[school_col].unique()
    results = []
    
    for i, s1 in enumerate(schools):
        for s2 in schools[i+1:]:
            g1 = data[data[school_col] == s1][score_col]
            g2 = data[data[school_col] == s2][score_col]
            
            d = calculate_cohens_d(g1, g2)
            
            if d is not None:
                abs_d = abs(d)
                if abs_d >= 0.8:
                    magnitude = "[CRIT] Large"
                elif abs_d >= 0.5:
                    magnitude = "[WARN] Medium"
                elif abs_d >= 0.2:
                    magnitude = "[NOTE] Small"
                else:
                    magnitude = "[OK] Negligible"
                
                results.append({
                    'school_1': s1,
                    'school_2': s2,
                    'mean_1': round(g1.mean(), 1),
                    'mean_2': round(g2.mean(), 1),
                    'diff': round(g1.mean() - g2.mean(), 1),
                    'cohens_d': round(d, 2),
                    'magnitude': magnitude
                })
    
    return pd.DataFrame(results).sort_values('cohens_d', key=abs, ascending=False)


def classify_reading_level(score: float) -> str:
    """Classify student reading level (RTI standards)."""
    if pd.isna(score) or score in MISSING_VALUES:
        return None
    if score == 0:
        return 'non_reader'
    elif score <= 19:
        return 'emergent'
    elif score <= 44:
        return 'beginner'
    else:
        return 'established'


def school_performance_levels(df: pd.DataFrame, cwpm_col: str, school_col: str = 'school') -> pd.DataFrame:
    """
    % students per performance level PER SCHOOL.
    For CENSUS: These are TRUE population percentages.
    """
    if cwpm_col not in df.columns:
        return pd.DataFrame()
    
    data = df[[cwpm_col, school_col]].copy()
    data['level'] = data[cwpm_col].apply(classify_reading_level)
    data = data.dropna(subset=['level'])
    
    # Crosstab normalized by row (school)
    crosstab = pd.crosstab(
        data[school_col],
        data['level'],
        normalize='index'
    ) * 100
    
    # Reorder columns
    level_order = ['non_reader', 'emergent', 'beginner', 'established']
    crosstab = crosstab.reindex(columns=[c for c in level_order if c in crosstab.columns])
    
    return crosstab.round(1)


def composite_school_ranking(df: pd.DataFrame, score_cols: List[str], school_col: str = 'school') -> pd.DataFrame:
    """
    Composite Z-score ranking across multiple variables.
    """
    school_means = df.groupby(school_col)[score_cols].mean()
    
    # Z-scores (population std)
    z_scores = (school_means - school_means.mean()) / school_means.std(ddof=0)
    
    # Composite
    z_scores['composite'] = z_scores.mean(axis=1)
    z_scores['rank'] = z_scores['composite'].rank(ascending=False).astype(int)
    
    return z_scores.sort_values('rank').round(2)


# ==================== VISUALIZATIONS ====================

def create_eta_squared_chart(effect_sizes: pd.DataFrame, language: str) -> go.Figure:
    """Bar chart of Eta² values."""
    colors = []
    for interp in effect_sizes['interpretation']:
        if interp == 'Large':
            colors.append('#D32F2F')
        elif interp == 'Medium':
            colors.append('#FF9800')
        elif interp == 'Small':
            colors.append('#FFC107')
        else:
            colors.append('#4CAF50')
    
    fig = go.Figure(go.Bar(
        x=effect_sizes['variable'],
        y=effect_sizes['eta_squared'],
        marker_color=colors,
        text=[f"{v:.1%}" for v in effect_sizes['eta_squared']],
        textposition='outside'
    ))
    
    # Reference lines
    fig.add_hline(y=0.01, line_dash="dot", line_color="gray", 
                  annotation_text="Small (0.01)")
    fig.add_hline(y=0.06, line_dash="dash", line_color="orange",
                  annotation_text="Medium (0.06)")
    fig.add_hline(y=0.14, line_dash="solid", line_color="red",
                  annotation_text="Large (0.14)")
    
    title = {
        "en": "Variance Explained by School (η²)",
        "fr": "Variance Expliquée par l'École (η²)",
        "ar": "التباين المفسر بواسطة المدرسة (η²)"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        yaxis_title="η²",
        height=400,
        yaxis_range=[0, max(0.25, effect_sizes['eta_squared'].max() * 1.2)]
    )
    
    return fig


def create_cohens_d_heatmap(pairwise_df: pd.DataFrame, language: str) -> go.Figure:
    """Heatmap of Cohen's d between schools."""
    if pairwise_df.empty:
        return None
    
    schools = list(set(pairwise_df['school_1'].tolist() + pairwise_df['school_2'].tolist()))
    n = len(schools)
    
    # Create matrix
    matrix = np.zeros((n, n))
    school_idx = {s: i for i, s in enumerate(schools)}
    
    for _, row in pairwise_df.iterrows():
        i, j = school_idx[row['school_1']], school_idx[row['school_2']]
        matrix[i, j] = row['cohens_d']
        matrix[j, i] = -row['cohens_d']
    
    fig = go.Figure(data=go.Heatmap(
        z=matrix,
        x=schools,
        y=schools,
        colorscale='RdBu_r',
        zmid=0,
        text=np.round(matrix, 2),
        texttemplate='%{text}',
        colorbar=dict(title="Cohen's d")
    ))
    
    title = {
        "en": "Cohen's d Between Schools",
        "fr": "Cohen's d Entre Écoles",
        "ar": "Cohen's d بين المدارس"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=450
    )
    
    return fig


def create_performance_levels_chart(levels_df: pd.DataFrame, language: str) -> go.Figure:
    """Stacked bar chart of reading levels by school."""
    if levels_df.empty:
        return None
    
    labels = RTI_LABELS.get(language, RTI_LABELS["en"])
    colors = {'non_reader': '#D32F2F', 'emergent': '#FF9800', 
              'beginner': '#FFC107', 'established': '#4CAF50'}
    
    fig = go.Figure()
    
    for level in ['non_reader', 'emergent', 'beginner', 'established']:
        if level in levels_df.columns:
            fig.add_trace(go.Bar(
                name=labels[level],
                x=levels_df.index,
                y=levels_df[level],
                marker_color=colors[level],
                text=[f"{v:.0f}%" for v in levels_df[level]],
                textposition='inside'
            ))
    
    title = {
        "en": "Reading Performance Levels by School",
        "fr": "Niveaux de Performance en Lecture par École",
        "ar": "مستويات أداء القراءة حسب المدرسة"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        barmode='stack',
        height=450,
        yaxis_title="%",
        legend_title="Level"
    )
    
    return fig


# ==================== MAIN FUNCTION ====================

def show_performance_school(df: pd.DataFrame, language: str):
    """
    School Performance Comparison - Census Adapted.
    
    Uses effect sizes (Eta², Cohen's d) instead of hypothesis tests.
    """
    t = translations[language]
    
    # ========== HEADER ==========
    header = AnalysisHeader(
        t.get("title_performance", "School Performance Analysis"),
        language, icon="[SCH]"
    )
    
    census_note = {
        "en": "Census data: Differences are TRUE population differences. Effect sizes measure magnitude.",
        "fr": "Données census : Les différences sont de VRAIES différences de population.",
        "ar": "بيانات التعداد: الاختلافات هي اختلافات حقيقية في السكان."
    }
    
    if 'school' not in df.columns:
        st.error(t.get("no_school_column", "No 'school' column found."))
        return
    
    n_schools = df['school'].nunique()
    header.render(
        description=census_note.get(language, census_note["en"]),
        metrics={"N Schools": n_schools, "N Students": len(df)}
    )
    
    if n_schools < 2:
        show_warning("At least 2 schools needed for comparison.")
        return
    
    # ========== VARIABLE SELECTION ==========
    selector = VariableSelector(df, language, key_prefix="school_")
    selected_egra, selected_egma = selector.render()
    selected_columns = selected_egra + selected_egma
    
    if not selected_columns:
        show_warning(t.get("warning_select_variable", "Select at least one variable."))
        return
    
    # ========== COMPUTE STATISTICS ==========
    # Means by school
    mean_scores = df.groupby('school')[selected_columns].mean().round(2)
    school_n = df.groupby('school').size()
    
    # Effect sizes
    effect_sizes = []
    for col in selected_columns:
        col_name = t.get("columns_of_interest", {}).get(col, col)
        eta = calculate_eta_squared(df, col, 'school')
        effect_sizes.append({
            'variable': col_name,
            'variable_code': col,
            'eta_squared': eta['eta_squared'],
            'variance_pct': eta['variance_explained_pct'],
            'interpretation': eta['interpretation']
        })
    
    effect_df = pd.DataFrame(effect_sizes)
    
    # ========== KPIs ==========
    st.subheader(f"{ICONS['stats']} {t.get('key_metrics', 'Key Metrics')}")
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(t.get("n_schools", "Schools"), n_schools)
    col2.metric(t.get("n_students", "Students"), f"{len(df):,}")
    
    # Max eta²
    if effect_df['eta_squared'].notna().any():
        max_eta = effect_df.loc[effect_df['eta_squared'].idxmax()]
        col3.metric(
            f"Max η² ({max_eta['variable'][:15]})",
            f"{max_eta['eta_squared']:.1%}",
            max_eta['interpretation']
        )
    
    # Max range
    ranges = mean_scores.max() - mean_scores.min()
    max_range_col = ranges.idxmax()
    col4.metric(
        f"Max Range ({t.get('columns_of_interest', {}).get(max_range_col, max_range_col)[:12]})",
        f"{ranges[max_range_col]:.1f}"
    )
    
    render_divider()
    
    # ========== TABS ==========
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        f"[CHART] {t.get('means', 'Means')}",
        f"[STAT] {t.get('effect_sizes', 'Effect Sizes')}",
        f"🔀 {t.get('pairwise', 'Pairwise')}",
        f"📚 {t.get('levels', 'Performance Levels')}",
        f"🏆 {t.get('ranking', 'Ranking')}"
    ])
    
    # TAB 1: Means
    with tab1:
        display_means = mean_scores.copy()
        display_means['N'] = school_n
        display_means.columns = [t.get("columns_of_interest", {}).get(c, c) if c != 'N' else 'N' 
                                  for c in display_means.columns]
        st.dataframe(display_means, use_container_width=True)
        
        # Box plots
        var_select = st.selectbox(
            t.get("select_variable", "Variable"),
            selected_columns,
            format_func=lambda x: t.get("columns_of_interest", {}).get(x, x),
            key="box_var"
        )
        fig_box = px.box(df, x='school', y=var_select, color='school',
                         title=t.get("columns_of_interest", {}).get(var_select, var_select))
        st.plotly_chart(fig_box, use_container_width=True)
    
    # TAB 2: Effect Sizes
    with tab2:
        st.markdown(f"**{t.get('eta_explanation', 'η² = proportion of variance explained by school')}**")
        
        display_effect = effect_df[['variable', 'eta_squared', 'variance_pct', 'interpretation']].copy()
        display_effect.columns = [
            t.get("variable", "Variable"),
            "η²",
            t.get("variance_pct", "Variance %"),
            t.get("interpretation", "Interpretation")
        ]
        st.dataframe(display_effect, use_container_width=True, hide_index=True)
        
        fig_eta = create_eta_squared_chart(effect_df, language)
        st.plotly_chart(fig_eta, use_container_width=True)
        
        st.info("🔬 Cohen (1988): Small ≥0.01, Medium ≥0.06, Large ≥0.14")
    
    # TAB 3: Pairwise Cohen's d
    with tab3:
        pairwise_var = st.selectbox(
            t.get("select_variable", "Variable"),
            selected_columns,
            format_func=lambda x: t.get("columns_of_interest", {}).get(x, x),
            key="pair_var"
        )
        
        pairwise_df = cohens_d_pairwise(df, pairwise_var, 'school')
        
        if not pairwise_df.empty:
            # Filter option
            show_all = st.checkbox(t.get("show_all", "Show all pairs"), value=False)
            if not show_all:
                pairwise_df = pairwise_df[pairwise_df['cohens_d'].abs() >= 0.2]
            
            st.dataframe(pairwise_df, use_container_width=True, hide_index=True)
            
            # Heatmap
            fig_heat = create_cohens_d_heatmap(
                cohens_d_pairwise(df, pairwise_var, 'school'), language
            )
            if fig_heat:
                st.plotly_chart(fig_heat, use_container_width=True)
        else:
            st.info("No pairwise comparisons available")
    
    # TAB 4: Performance Levels
    with tab4:
        cwpm_cols = [c for c in ['cwpm', 'orf'] if c in selected_columns]
        
        if cwpm_cols:
            cwpm_col = cwpm_cols[0]
            levels_df = school_performance_levels(df, cwpm_col, 'school')
            
            if not levels_df.empty:
                # Display
                labels = RTI_LABELS.get(language, RTI_LABELS["en"])
                display_levels = levels_df.rename(columns=labels)
                st.dataframe(display_levels, use_container_width=True)
                
                # Chart
                fig_levels = create_performance_levels_chart(levels_df, language)
                if fig_levels:
                    st.plotly_chart(fig_levels, use_container_width=True)
                
                # Alert for high non-readers
                if 'non_reader' in levels_df.columns:
                    high_risk = levels_df[levels_df['non_reader'] > 30]
                    if not high_risk.empty:
                        schools = ", ".join(high_risk.index.tolist())
                        st.error(f"[!] {t.get('high_nonreaders', 'Schools with >30% non-readers')}: {schools}")
        else:
            st.info(t.get("no_cwpm", "Select cwpm/orf for reading level analysis"))
    
    # TAB 5: Ranking
    with tab5:
        ranking = composite_school_ranking(df, selected_columns, 'school')
        
        # Display
        display_rank = ranking.copy()
        display_rank.columns = [t.get("columns_of_interest", {}).get(c, c) 
                                if c not in ['composite', 'rank'] else c
                                for c in display_rank.columns]
        st.dataframe(display_rank, use_container_width=True)
        
        st.info(t.get("ranking_note", "Composite = average of Z-scores across all variables"))
    
    render_divider()
    
    # ========== AI INTERPRETATION ==========
    st.subheader(f"{ICONS['ai']} AI Interpretation")
    ai_service = get_cross_ai_service(language)
    
    if ai_service.is_available:
        summary = f"Effect sizes: {effect_df[['variable', 'eta_squared', 'interpretation']].to_string(index=False)}"
        ai_data = {
            "school_data": summary,
            "n_schools": n_schools
        }
        render_ai_interpretation_section(ai_service, PromptTemplate.SCHOOL_COMPARISON, ai_data, language)
    
    render_divider()
    
    # ========== EXPORT ==========
    export_bar = ExportBar("school", language, 
                           ExportConfig(enable_excel=False, enable_word=True, enable_csv=True))
    
    csv_data = mean_scores.reset_index().to_csv(index=False).encode('utf-8-sig')
    
    word_key = "school_word"
    excel_key = "school_excel"
    
    def gen_word():
        doc = _create_word_report(mean_scores, effect_df, pairwise_df, t, language)
        buf = BytesIO()
        doc.save(buf)
        buf.seek(0)
        st.session_state[word_key] = buf.getvalue()
    
    def gen_excel():
        manager = ExportManager(language)
        sheets = {
            "School_Means": mean_scores.reset_index(),
            "Effect_Sizes": effect_df,
            "Ranking": ranking.reset_index()
        }
        st.session_state[excel_key] = manager.export_to_excel(sheets)
    
    export_bar.render(
        csv_data=csv_data,
        word_data=st.session_state.get(word_key),
        excel_data=st.session_state.get(excel_key),
        on_word=gen_word if word_key not in st.session_state else None,
        on_excel=gen_excel if excel_key not in st.session_state else None
    )


# ==================== WORD REPORT ====================

def _create_word_report(mean_scores: pd.DataFrame, effect_df: pd.DataFrame,
                        pairwise_df: pd.DataFrame, t: Dict, language: str):
    """Create Word report with census-appropriate analysis."""
    from docx import Document
    from docx.shared import Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    
    doc = Document()
    
    title = doc.add_heading("School Performance Analysis - Census Data", level=1)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph(
        "Census context: All differences are TRUE population differences. "
        "Effect sizes (η², Cohen's d) measure the magnitude of these differences."
    )
    doc.add_paragraph("")
    
    # Effect sizes
    doc.add_heading("Effect Sizes (Variance Explained by School)", level=2)
    
    table = doc.add_table(rows=len(effect_df) + 1, cols=4)
    table.style = 'Table Grid'
    
    headers = ["Variable", "η²", "Variance %", "Magnitude"]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    
    for i, (_, row) in enumerate(effect_df.iterrows()):
        cells = table.rows[i + 1].cells
        cells[0].text = row['variable']
        cells[1].text = f"{row['eta_squared']:.4f}" if row['eta_squared'] else "N/A"
        cells[2].text = f"{row['variance_pct']:.1f}%" if row['variance_pct'] else "N/A"
        cells[3].text = row['interpretation']
    
    doc.add_paragraph("")
    
    # Reference
    doc.add_heading("Effect Size Interpretation (Cohen, 1988)", level=2)
    doc.add_paragraph("• η² < 0.01: Negligible")
    doc.add_paragraph("• η² 0.01-0.06: Small")
    doc.add_paragraph("• η² 0.06-0.14: Medium")
    doc.add_paragraph("• η² ≥ 0.14: Large")
    
    if CREDITS_AVAILABLE:
        add_credits_to_word_report(doc, language=language)
    
    return doc
