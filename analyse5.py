# ==================================================
# analyse5.py - Correlation Analysis (Census Adapted)
# Refactored with core modules - V3
# ==================================================

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from scipy import stats
from typing import Dict, List, Optional, Any, Tuple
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

# Cohen (1988) effect size thresholds
EFFECT_SIZE_THRESHOLDS = {
    "negligible": (0, 0.1),
    "weak": (0.1, 0.3),
    "moderate": (0.3, 0.5),
    "strong": (0.5, 0.7),
    "very_strong": (0.7, 1.0)
}

EFFECT_SIZE_LABELS = {
    "en": {
        "negligible": "Negligible",
        "weak": "Weak",
        "moderate": "Moderate", 
        "strong": "Strong",
        "very_strong": "Very Strong"
    },
    "fr": {
        "negligible": "Négligeable",
        "weak": "Faible",
        "moderate": "Modéré",
        "strong": "Fort",
        "very_strong": "Très fort"
    },
    "ar": {
        "negligible": "ضئيل",
        "weak": "ضعيف",
        "moderate": "معتدل",
        "strong": "قوي",
        "very_strong": "قوي جداً"
    }
}

# EGRA/EGMA domain mapping
DOMAIN_MAP = {
    'clpm': 'egra', 'phoneme': 'egra', 'sound_word': 'egra',
    'cwpm': 'egra', 'listening': 'egra', 'orf': 'egra', 'comprehension': 'egra',
    'number_id': 'egma', 'discrimin': 'egma', 'missing_number': 'egma',
    'addition': 'egma', 'subtraction': 'egma', 'problems': 'egma'
}


# ==================== CORRELATION CALCULATIONS ====================

def classify_effect_size(r: float) -> str:
    """Classify correlation by Cohen effect size."""
    abs_r = abs(r)
    if abs_r < 0.1:
        return "negligible"
    elif abs_r < 0.3:
        return "weak"
    elif abs_r < 0.5:
        return "moderate"
    elif abs_r < 0.7:
        return "strong"
    else:
        return "very_strong"


def compute_correlation_matrix(df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
    """Compute Pearson correlation matrix."""
    # Clean data
    df_clean = df[columns].replace(MISSING_VALUES, np.nan)
    return df_clean.corr().round(3)


def compute_correlation_details(df: pd.DataFrame, 
                                 columns: List[str],
                                 t: Dict) -> pd.DataFrame:
    """
    Compute detailed correlation statistics for all pairs.
    Census-adapted: focuses on effect size, not p-values.
    """
    results = []
    df_clean = df[columns].replace(MISSING_VALUES, np.nan)
    
    for i, col1 in enumerate(columns):
        for j, col2 in enumerate(columns):
            if i >= j:  # Upper triangle only
                continue
            
            valid_data = df_clean[[col1, col2]].dropna()
            n = len(valid_data)
            
            if n < 3:
                continue
            
            # Pearson
            pearson_r, _ = stats.pearsonr(valid_data[col1], valid_data[col2])
            # Spearman
            spearman_r, _ = stats.spearmanr(valid_data[col1], valid_data[col2])
            
            # R² (shared variance)
            r_squared = pearson_r ** 2
            
            # Effect size classification
            effect = classify_effect_size(pearson_r)
            
            # Domain classification
            domain1 = DOMAIN_MAP.get(col1, 'other')
            domain2 = DOMAIN_MAP.get(col2, 'other')
            if domain1 == domain2:
                pair_type = f"within_{domain1}"
            else:
                pair_type = "cross_domain"
            
            results.append({
                'var1': col1,
                'var2': col2,
                'var1_label': t.get("columns_of_interest", {}).get(col1, col1),
                'var2_label': t.get("columns_of_interest", {}).get(col2, col2),
                'n': n,
                'pearson_r': round(pearson_r, 3),
                'spearman_r': round(spearman_r, 3),
                'r_squared': round(r_squared, 3),
                'effect_size': effect,
                'pair_type': pair_type,
                'abs_r': abs(pearson_r)
            })
    
    return pd.DataFrame(results).sort_values('abs_r', ascending=False)


def compute_correlations_by_subgroup(df: pd.DataFrame,
                                      col1: str,
                                      col2: str,
                                      group_col: str) -> pd.DataFrame:
    """Compute correlation by subgroup (census: real differences)."""
    results = []
    
    for group in df[group_col].dropna().unique():
        group_data = df[df[group_col] == group][[col1, col2]].dropna()
        n = len(group_data)
        
        if n >= 3:
            r, _ = stats.pearsonr(group_data[col1], group_data[col2])
            results.append({
                'group': str(group),
                'n': n,
                'r': round(r, 3),
                'r_squared': round(r**2, 3),
                'effect': classify_effect_size(r)
            })
    
    return pd.DataFrame(results)


# ==================== VISUALIZATIONS ====================

def create_correlation_heatmap(corr_matrix: pd.DataFrame, 
                                t: Dict,
                                language: str) -> go.Figure:
    """Create correlation heatmap."""
    # Translate labels
    labels = [t.get("columns_of_interest", {}).get(c, c) for c in corr_matrix.columns]
    
    fig = go.Figure(data=go.Heatmap(
        z=corr_matrix.values,
        x=labels,
        y=labels,
        colorscale='RdBu_r',
        zmid=0,
        text=np.round(corr_matrix.values, 2),
        texttemplate='%{text}',
        textfont={"size": 10},
        colorbar=dict(title='r')
    ))
    
    title = {
        "en": "Correlation Matrix (Pearson r)",
        "fr": "Matrice de Corrélation (Pearson r)",
        "ar": "مصفوفة الارتباط (Pearson r)"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=500,
        xaxis_tickangle=-45
    )
    
    return fig


def create_scatter_plot(df: pd.DataFrame,
                        x_var: str,
                        y_var: str,
                        t: Dict,
                        color_var: Optional[str] = None) -> go.Figure:
    """Create scatter plot with regression line."""
    df_clean = df[[x_var, y_var]].replace(MISSING_VALUES, np.nan).dropna()
    
    if color_var and color_var in df.columns:
        df_plot = df[[x_var, y_var, color_var]].replace(MISSING_VALUES, np.nan).dropna()
        fig = px.scatter(
            df_plot, x=x_var, y=y_var, color=color_var,
            trendline="ols",
            labels={
                x_var: t.get("columns_of_interest", {}).get(x_var, x_var),
                y_var: t.get("columns_of_interest", {}).get(y_var, y_var)
            }
        )
    else:
        fig = px.scatter(
            df_clean, x=x_var, y=y_var,
            trendline="ols",
            labels={
                x_var: t.get("columns_of_interest", {}).get(x_var, x_var),
                y_var: t.get("columns_of_interest", {}).get(y_var, y_var)
            }
        )
    
    fig.update_layout(height=450)
    return fig


def create_correlation_network(corr_details: pd.DataFrame,
                                threshold: float = 0.5,
                                language: str = "en") -> go.Figure:
    """Create network visualization of strong correlations."""
    strong = corr_details[corr_details['abs_r'] >= threshold]
    
    if strong.empty:
        return None
    
    # Get unique nodes
    nodes = list(set(strong['var1_label'].tolist() + strong['var2_label'].tolist()))
    node_map = {n: i for i, n in enumerate(nodes)}
    
    # Circular layout
    n_nodes = len(nodes)
    angles = np.linspace(0, 2*np.pi, n_nodes, endpoint=False)
    x_pos = np.cos(angles)
    y_pos = np.sin(angles)
    
    # Create figure
    fig = go.Figure()
    
    # Add edges
    for _, row in strong.iterrows():
        i1 = node_map[row['var1_label']]
        i2 = node_map[row['var2_label']]
        color = 'green' if row['pearson_r'] > 0 else 'red'
        width = abs(row['pearson_r']) * 5
        
        fig.add_trace(go.Scatter(
            x=[x_pos[i1], x_pos[i2]],
            y=[y_pos[i1], y_pos[i2]],
            mode='lines',
            line=dict(width=width, color=color),
            hoverinfo='text',
            text=f"r = {row['pearson_r']:.2f}",
            showlegend=False
        ))
    
    # Add nodes
    fig.add_trace(go.Scatter(
        x=x_pos, y=y_pos,
        mode='markers+text',
        marker=dict(size=30, color='lightblue', line=dict(width=2, color='darkblue')),
        text=nodes,
        textposition='middle center',
        textfont=dict(size=9),
        hoverinfo='text',
        showlegend=False
    ))
    
    title = {
        "en": f"Correlation Network (|r| ≥ {threshold})",
        "fr": f"Réseau de Corrélations (|r| ≥ {threshold})",
        "ar": f"شبكة الارتباطات (|r| ≥ {threshold})"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        showlegend=False,
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        height=500
    )
    
    return fig


# ==================== EDUCATIONAL INTERPRETATION ====================

def get_educational_interpretation(corr_details: pd.DataFrame, 
                                    t: Dict,
                                    language: str) -> str:
    """Generate educational interpretation of correlations."""
    if corr_details.empty:
        return t.get("no_correlations", "No correlations to interpret.")
    
    strong = corr_details[corr_details['abs_r'] >= 0.5]
    moderate = corr_details[(corr_details['abs_r'] >= 0.3) & (corr_details['abs_r'] < 0.5)]
    
    # Group by type
    within_egra = strong[strong['pair_type'] == 'within_egra']
    within_egma = strong[strong['pair_type'] == 'within_egma']
    cross = strong[strong['pair_type'] == 'cross_domain']
    
    interpretation = []
    
    # EGRA-EGRA
    if not within_egra.empty:
        header = {"en": "**Reading Skills (EGRA)**", "fr": "**Compétences en lecture (EGRA)**", "ar": "**مهارات القراءة (EGRA)**"}
        interpretation.append(header.get(language, header["en"]))
        for _, row in within_egra.iterrows():
            text = f"- {row['var1_label']} ↔ {row['var2_label']}: r = {row['pearson_r']:.2f} ({row['r_squared']*100:.0f}% shared variance)"
            interpretation.append(text)
    
    # EGMA-EGMA
    if not within_egma.empty:
        header = {"en": "**Math Skills (EGMA)**", "fr": "**Compétences en maths (EGMA)**", "ar": "**مهارات الرياضيات (EGMA)**"}
        interpretation.append("\n" + header.get(language, header["en"]))
        for _, row in within_egma.iterrows():
            text = f"- {row['var1_label']} ↔ {row['var2_label']}: r = {row['pearson_r']:.2f} ({row['r_squared']*100:.0f}% shared variance)"
            interpretation.append(text)
    
    # Cross-domain
    if not cross.empty:
        header = {"en": "**Cross-Domain (Reading-Math)**", "fr": "**Inter-domaines (Lecture-Maths)**", "ar": "**عبر المجالات (القراءة-الرياضيات)**"}
        interpretation.append("\n" + header.get(language, header["en"]))
        for _, row in cross.iterrows():
            text = f"- {row['var1_label']} ↔ {row['var2_label']}: r = {row['pearson_r']:.2f}"
            interpretation.append(text)
    
    return "\n".join(interpretation)


# ==================== MAIN FUNCTION ====================

def show_correlation(df: pd.DataFrame, language: str):
    """
    Correlation Analysis Module - Adapted for CENSUS context.
    
    Features:
    - Effect size focus (Cohen thresholds)
    - No misleading p-values for census
    - Subgroup analysis
    - Educational interpretation
    """
    t = translations[language]
    
    # ========== HEADER ==========
    header = AnalysisHeader(
        t.get("title_correlation", "Correlation Analysis"),
        language,
        icon="[LINK]"
    )
    
    census_note = {
        "en": "Census data: Correlations are population parameters. Effect sizes indicate practical significance.",
        "fr": "Données census : Les corrélations sont des paramètres de population. Les tailles d'effet indiquent la signification pratique.",
        "ar": "بيانات التعداد: الارتباطات هي معايير سكانية. أحجام التأثير تشير إلى الأهمية العملية."
    }
    
    header.render(
        description=census_note.get(language, census_note["en"]),
        metrics={"N (Population)": len(df)}
    )
    
    # ========== VARIABLE SELECTION ==========
    selector = VariableSelector(df, language, key_prefix="corr_")
    selected_egra, selected_egma = selector.render()
    selected_columns = selected_egra + selected_egma
    
    if len(selected_columns) < 2:
        show_warning(t.get("select_two_vars", "Please select at least 2 variables."))
        return
    
    # ========== COMPUTE CORRELATIONS ==========
    corr_matrix = compute_correlation_matrix(df, selected_columns)
    corr_details = compute_correlation_details(df, selected_columns, t)
    
    # ========== KPIs ==========
    st.subheader(f"{ICONS['stats']} {t.get('key_metrics', 'Key Metrics')}")
    
    n_pairs = len(corr_details)
    n_strong = len(corr_details[corr_details['abs_r'] >= 0.5])
    n_moderate = len(corr_details[(corr_details['abs_r'] >= 0.3) & (corr_details['abs_r'] < 0.5)])
    avg_r = corr_details['abs_r'].mean() if not corr_details.empty else 0
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(t.get("pairs_analyzed", "Pairs Analyzed"), n_pairs)
    col2.metric(t.get("strong_correlations", "Strong (|r|≥0.5)"), n_strong)
    col3.metric(t.get("moderate_correlations", "Moderate (|r|≥0.3)"), n_moderate)
    col4.metric(t.get("avg_correlation", "Avg |r|"), f"{avg_r:.2f}")
    
    render_divider()
    
    # ========== TABS ==========
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        f"[CHART] {t.get('heatmap_tab', 'Matrix')}",
        f"🔍 {t.get('interactive_tab', 'Interactive')}",
        f"⭐ {t.get('significant_tab', 'Strong Pairs')}",
        f"📚 {t.get('interpretation_tab', 'Interpretation')}",
        f"👥 {t.get('subgroup_tab', 'By Subgroup')}"
    ])
    
    # ========== TAB 1: HEATMAP ==========
    with tab1:
        fig_heatmap = create_correlation_heatmap(corr_matrix, t, language)
        st.plotly_chart(fig_heatmap, use_container_width=True)
    
    # ========== TAB 2: INTERACTIVE ==========
    with tab2:
        col1, col2 = st.columns(2)
        with col1:
            x_var = st.selectbox(
                t.get("x_variable", "X Variable"),
                selected_columns,
                format_func=lambda x: t.get("columns_of_interest", {}).get(x, x),
                key="corr_x"
            )
        with col2:
            y_options = [c for c in selected_columns if c != x_var]
            y_var = st.selectbox(
                t.get("y_variable", "Y Variable"),
                y_options,
                format_func=lambda x: t.get("columns_of_interest", {}).get(x, x),
                key="corr_y"
            )
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            fig_scatter = create_scatter_plot(df, x_var, y_var, t)
            st.plotly_chart(fig_scatter, use_container_width=True)
        
        with col2:
            # Census-adapted statistics (no p-values)
            st.markdown(f"### {t.get('correlation_stats', 'Statistics')}")
            
            valid_data = df[[x_var, y_var]].replace(MISSING_VALUES, np.nan).dropna()
            n = len(valid_data)
            
            if n >= 3:
                pearson_r, _ = stats.pearsonr(valid_data[x_var], valid_data[y_var])
                spearman_r, _ = stats.spearmanr(valid_data[x_var], valid_data[y_var])
                r_squared = pearson_r ** 2
                effect = classify_effect_size(pearson_r)
                effect_label = EFFECT_SIZE_LABELS.get(language, EFFECT_SIZE_LABELS["en"])[effect]
                
                st.metric("N (Population)", f"{n:,}")
                st.metric("Pearson r", f"{pearson_r:.3f}")
                st.metric("Spearman ρ", f"{spearman_r:.3f}")
                st.metric("R² (Shared Variance)", f"{r_squared:.1%}")
                st.metric(t.get("effect_size", "Effect Size"), effect_label)
                
                # Census context box
                st.info(t.get("census_note_stats", 
                    "[CHART] Census: These are population values. Effect size indicates practical significance."))
    
    # ========== TAB 3: STRONG PAIRS ==========
    with tab3:
        strong_pairs = corr_details[corr_details['abs_r'] >= 0.3]
        
        if not strong_pairs.empty:
            # Table
            display_df = strong_pairs[['var1_label', 'var2_label', 'pearson_r', 'r_squared', 'effect_size', 'n']].copy()
            display_df.columns = [
                t.get("variable_1", "Variable 1"),
                t.get("variable_2", "Variable 2"),
                "r",
                "R²",
                t.get("effect", "Effect"),
                "N"
            ]
            st.dataframe(display_df, use_container_width=True, hide_index=True)
            
            # Network
            fig_network = create_correlation_network(corr_details, 0.5, language)
            if fig_network:
                st.plotly_chart(fig_network, use_container_width=True)
        else:
            st.info(t.get("no_strong_pairs", "No pairs with |r| ≥ 0.3"))
    
    # ========== TAB 4: INTERPRETATION ==========
    with tab4:
        interpretation = get_educational_interpretation(corr_details, t, language)
        st.markdown(interpretation)
        
        render_divider()
        
        # AI interpretation
        ai_service = get_cross_ai_service(language)
        if ai_service.is_available:
            summary = corr_details[['var1_label', 'var2_label', 'pearson_r', 'effect_size']].head(10).to_string(index=False)
            ai_data = {
                "correlation_data": summary,
                "significant_correlations": f"{n_strong} strong, {n_moderate} moderate pairs"
            }
            render_ai_interpretation_section(ai_service, PromptTemplate.CORRELATION, ai_data, language)
    
    # ========== TAB 5: SUBGROUP ANALYSIS ==========
    with tab5:
        st.markdown(f"### {t.get('subgroup_correlations', 'Correlations by Subgroup')}")
        
        # Select pair
        col1, col2 = st.columns(2)
        with col1:
            x_sub = st.selectbox(
                t.get("variable_1", "Variable 1"),
                selected_columns,
                format_func=lambda x: t.get("columns_of_interest", {}).get(x, x),
                key="sub_x"
            )
        with col2:
            y_sub_options = [c for c in selected_columns if c != x_sub]
            y_sub = st.selectbox(
                t.get("variable_2", "Variable 2"),
                y_sub_options,
                format_func=lambda x: t.get("columns_of_interest", {}).get(x, x),
                key="sub_y"
            )
        
        # Gender analysis
        if 'stgender' in df.columns:
            st.markdown(f"**{t.get('by_gender', 'By Gender')}**")
            gender_corr = compute_correlations_by_subgroup(df, x_sub, y_sub, 'stgender')
            if not gender_corr.empty:
                st.dataframe(gender_corr, use_container_width=True, hide_index=True)
                gap = gender_corr['r'].max() - gender_corr['r'].min()
                st.info(f"📏 {t.get('gap_between_groups', 'Gap')}: {gap:.3f}")
        
        # School analysis
        if 'school' in df.columns and df['school'].nunique() <= 10:
            st.markdown(f"**{t.get('by_school', 'By School')}**")
            school_corr = compute_correlations_by_subgroup(df, x_sub, y_sub, 'school')
            if not school_corr.empty:
                st.dataframe(school_corr, use_container_width=True, hide_index=True)
    
    render_divider()
    
    # ========== EXPORT ==========
    export_bar = ExportBar(
        "correlation",
        language,
        ExportConfig(enable_excel=False, enable_word=True, enable_csv=True, show_ai_option=False)
    )
    
    csv_data = corr_details.to_csv(index=False).encode('utf-8-sig')
    
    word_key = "corr_word_export"
    excel_key = "corr_excel_export"
    
    def generate_word():
        doc = create_word_report_v3(corr_matrix, corr_details, t, language)
        buffer = BytesIO()
        doc.save(buffer)
        buffer.seek(0)
        st.session_state[word_key] = buffer.getvalue()
    
    def generate_excel():
        manager = ExportManager(language)
        sheets = {
            "Correlation_Matrix": corr_matrix.reset_index(),
            "Correlation_Details": corr_details[['var1_label', 'var2_label', 'pearson_r', 'spearman_r', 'r_squared', 'effect_size', 'n']]
        }
        st.session_state[excel_key] = manager.export_to_excel(sheets)
    
    export_bar.render(
        csv_data=csv_data,
        word_data=st.session_state.get(word_key),
        excel_data=st.session_state.get(excel_key),
        on_word=generate_word if word_key not in st.session_state else None,
        on_excel=generate_excel if excel_key not in st.session_state else None
    )


# ==================== WORD REPORT ====================

def create_word_report_v3(corr_matrix: pd.DataFrame,
                          corr_details: pd.DataFrame,
                          t: Dict,
                          language: str):
    """Create Word report with correlation analysis."""
    from docx import Document
    from docx.shared import Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    import tempfile
    import os
    
    doc = Document()
    
    # Title
    title = doc.add_heading(t.get("title_correlation", "Correlation Analysis - Census Data"), level=1)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Context
    doc.add_paragraph(
        "This report presents correlation analysis for census data. "
        "Values are population parameters. Interpretation based on effect size (Cohen, 1988)."
    )
    doc.add_paragraph("")
    
    # Strong correlations table
    strong = corr_details[corr_details['abs_r'] >= 0.3]
    if not strong.empty:
        doc.add_heading("Strong Correlations (|r| ≥ 0.3)", level=2)
        
        table = doc.add_table(rows=len(strong) + 1, cols=5)
        table.style = 'Table Grid'
        
        headers = ["Variable 1", "Variable 2", "r", "R²", "Effect"]
        for i, h in enumerate(headers):
            table.rows[0].cells[i].text = h
        
        for i, (_, row) in enumerate(strong.iterrows()):
            table.rows[i + 1].cells[0].text = row['var1_label']
            table.rows[i + 1].cells[1].text = row['var2_label']
            table.rows[i + 1].cells[2].text = f"{row['pearson_r']:.3f}"
            table.rows[i + 1].cells[3].text = f"{row['r_squared']:.3f}"
            table.rows[i + 1].cells[4].text = row['effect_size'].title()
    
    doc.add_paragraph("")
    
    # Effect size guide
    doc.add_heading("Effect Size Interpretation (Cohen, 1988)", level=2)
    doc.add_paragraph("• |r| < 0.1: Negligible")
    doc.add_paragraph("• |r| 0.1-0.3: Weak")
    doc.add_paragraph("• |r| 0.3-0.5: Moderate")
    doc.add_paragraph("• |r| 0.5-0.7: Strong")
    doc.add_paragraph("• |r| > 0.7: Very Strong")
    
    # Credits
    if CREDITS_AVAILABLE:
        add_credits_to_word_report(doc, language=language)
    
    return doc
