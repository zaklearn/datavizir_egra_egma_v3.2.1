# ==================================================
# analyse1.py - Statistical Overview (Census Adapted)
# Refactored with core modules - V3
# ==================================================

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from typing import Dict, List, Optional, Any
from io import BytesIO

# Config
from config import translations

# Core modules
from core.ui_kit import (
    VariableSelector, ExportBar, ExportConfig,
    AnalysisHeader, ResultsContainer, ICONS,
    show_info, show_warning, render_divider
)
from core.cross_ai_service import (
    get_cross_ai_service, PromptTemplate,
    render_ai_interpretation_section
)
from core.export_manager import ExportManager
from core.data_service import get_data_service, MISSING_VALUES

# Credits
try:
    from credits import add_credits_to_word_report
    CREDITS_AVAILABLE = True
except ImportError:
    CREDITS_AVAILABLE = False


# ==================== CONSTANTS ====================

# RTI International EGRA Reading Performance Thresholds (cwpm)
EGRA_THRESHOLDS = {
    "non_reader": (0, 0),
    "emergent": (1, 19),
    "beginner": (20, 44),
    "established": (45, 60),
    "fluent": (61, float('inf'))
}

EGRA_LABELS = {
    "en": {
        "non_reader": "Non-readers (0 wpm)",
        "emergent": "Emergent (1-19 wpm)",
        "beginner": "Beginners (20-44 wpm)",
        "established": "Established (45-60 wpm)",
        "fluent": "Fluent (60+ wpm)"
    },
    "fr": {
        "non_reader": "Non-lecteurs (0 mpm)",
        "emergent": "Émergents (1-19 mpm)",
        "beginner": "Débutants (20-44 mpm)",
        "established": "Établis (45-60 mpm)",
        "fluent": "Fluents (60+ mpm)"
    },
    "ar": {
        "non_reader": "غير قارئين (0)",
        "emergent": "ناشئون (1-19)",
        "beginner": "مبتدئون (20-44)",
        "established": "متمكنون (45-60)",
        "fluent": "طلقاء (60+)"
    }
}


# ==================== CENSUS STATISTICS ====================

def compute_census_statistics(data: pd.Series) -> Dict[str, Any]:
    """
    Compute statistics adapted for CENSUS context (full population).
    Uses ddof=0 for population parameters.
    """
    clean_data = data.dropna()
    clean_data = clean_data[~clean_data.isin(MISSING_VALUES)]
    
    N = len(clean_data)
    if N == 0:
        return {}
    
    mean_val = clean_data.mean()
    std_val = clean_data.std(ddof=0)  # Population std (ddof=0)
    max_val = clean_data.max()
    
    stats = {
        # Population parameters
        "N": N,
        "mean": round(mean_val, 2),
        "std": round(std_val, 2),
        "var": round(clean_data.var(ddof=0), 2),
        
        # Percentiles
        "min": round(clean_data.min(), 2),
        "p10": round(clean_data.quantile(0.10), 2),
        "q1": round(clean_data.quantile(0.25), 2),
        "median": round(clean_data.quantile(0.50), 2),
        "q3": round(clean_data.quantile(0.75), 2),
        "p90": round(clean_data.quantile(0.90), 2),
        "max": round(max_val, 2),
        
        # Dispersion
        "range": round(max_val - clean_data.min(), 2),
        "iqr": round(clean_data.quantile(0.75) - clean_data.quantile(0.25), 2),
        "cv": round((std_val / mean_val) * 100, 2) if mean_val != 0 else np.nan,
        
        # Distribution shape
        "skewness": round(clean_data.skew(), 3),
        "kurtosis": round(clean_data.kurtosis(), 3),
        
        # Floor/Ceiling effects (critical for EGRA/EGMA)
        "floor_pct": round((clean_data == 0).sum() / N * 100, 2),
        "floor_n": int((clean_data == 0).sum()),
        "near_floor_pct": round((clean_data <= 10).sum() / N * 100, 2),
        "ceiling_pct": round((clean_data == max_val).sum() / N * 100, 2),
        "ceiling_n": int((clean_data == max_val).sum()),
    }
    
    return stats


def compute_all_census_stats(df: pd.DataFrame, columns: List[str]) -> pd.DataFrame:
    """Compute census statistics for multiple columns."""
    all_stats = {}
    
    for col in columns:
        if col in df.columns:
            all_stats[col] = compute_census_statistics(df[col])
    
    stats_df = pd.DataFrame(all_stats).T
    stats_df.index.name = "Variable"
    
    return stats_df


def classify_reading_performance(df: pd.DataFrame, 
                                  cwpm_col: str = "cwpm",
                                  language: str = "en") -> Optional[Dict[str, Any]]:
    """
    Classify students by EGRA reading performance levels (RTI standards).
    For CENSUS: actual population distribution.
    """
    if cwpm_col not in df.columns:
        return None
    
    data = df[cwpm_col].dropna()
    data = data[~data.isin(MISSING_VALUES)]
    N = len(data)
    
    if N == 0:
        return None
    
    labels = EGRA_LABELS.get(language, EGRA_LABELS["en"])
    
    classification = {
        "non_reader": int((data == 0).sum()),
        "emergent": int(((data >= 1) & (data <= 19)).sum()),
        "beginner": int(((data >= 20) & (data <= 44)).sum()),
        "established": int(((data >= 45) & (data <= 60)).sum()),
        "fluent": int((data > 60).sum()),
    }
    
    percentages = {k: round(v / N * 100, 1) for k, v in classification.items()}
    
    return {
        "counts": classification,
        "percentages": percentages,
        "labels": labels,
        "total": N
    }


# ==================== VISUALIZATIONS ====================

def create_distribution_plot(data: pd.Series, 
                             title: str,
                             show_percentiles: bool = True) -> go.Figure:
    """Create density histogram with box plot and percentile markers."""
    clean_data = data.dropna()
    clean_data = clean_data[~clean_data.isin(MISSING_VALUES)]
    
    fig = px.histogram(
        clean_data,
        nbins=25,
        marginal="box",
        opacity=0.7,
        color_discrete_sequence=["#3366CC"]
    )
    
    fig.update_layout(
        title=title,
        showlegend=False,
        height=400
    )
    
    # Add percentile lines
    if show_percentiles and len(clean_data) > 0:
        for pct, color, dash in [(0.25, "green", "dash"), 
                                   (0.50, "orange", "solid"), 
                                   (0.75, "red", "dash")]:
            val = clean_data.quantile(pct)
            fig.add_vline(x=val, line_dash=dash, line_color=color, 
                         annotation_text=f"P{int(pct*100)}", opacity=0.7)
    
    return fig


def create_performance_pie(classification: Dict, language: str = "en") -> go.Figure:
    """Create pie chart for EGRA reading performance classification."""
    labels = list(classification["labels"].values())
    values = list(classification["counts"].values())
    
    colors = ["#D32F2F", "#FF9800", "#FFC107", "#8BC34A", "#4CAF50"]
    
    fig = go.Figure(data=[go.Pie(
        labels=labels,
        values=values,
        hole=0.4,
        marker_colors=colors,
        textinfo="percent+value",
        textposition="outside"
    )])
    
    title = {
        "en": "Reading Performance Distribution (RTI Standards)",
        "fr": "Distribution des Performances en Lecture (Standards RTI)",
        "ar": "توزيع أداء القراءة (معايير RTI)"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=450,
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=-0.2)
    )
    
    return fig


def create_comparison_boxplot(df: pd.DataFrame, 
                              columns: List[str],
                              t: Dict) -> go.Figure:
    """Create comparative box plots for multiple variables."""
    fig = go.Figure()
    
    for col in columns:
        if col in df.columns:
            clean_data = df[col].dropna()
            clean_data = clean_data[~clean_data.isin(MISSING_VALUES)]
            
            fig.add_trace(go.Box(
                y=clean_data,
                name=t.get("columns_of_interest", {}).get(col, col),
                boxmean='sd'
            ))
    
    fig.update_layout(
        title=t.get("comparison_boxplot", "Comparative Distribution"),
        height=500,
        showlegend=False
    )
    
    return fig


# ==================== MAIN FUNCTION ====================

def show_statistical_overview(df: pd.DataFrame, language: str):
    """
    Statistical Overview Module - Adapted for CENSUS context.
    
    Features:
    - Population statistics (ddof=0)
    - Floor/Ceiling effects
    - CV for cross-task comparison
    - EGRA reading performance classification
    - AI interpretation
    """
    t = translations[language]
    data_service = get_data_service(language)
    
    # ========== HEADER ==========
    header = AnalysisHeader(
        t.get("analysis1_title", "Statistical Overview"),
        language,
        icon="[CHART]"
    )
    
    census_note = {
        "en": "Census data: Statistics represent the complete assessed population.",
        "fr": "Données census : Les statistiques représentent la population complète évaluée.",
        "ar": "بيانات التعداد: تمثل الإحصائيات السكان الكاملين الذين تم تقييمهم."
    }
    
    header.render(
        description=census_note.get(language, census_note["en"]),
        metrics={"N (Population)": len(df)}
    )
    
    # ========== VARIABLE SELECTION ==========
    selector = VariableSelector(df, language, key_prefix="stat_")
    selected_egra, selected_egma = selector.render()
    selected_columns = selected_egra + selected_egma
    
    if not selected_columns:
        show_warning(t.get("warning_select_variable", "Please select at least one variable."))
        return
    
    # ========== SECTION 1: KPIs SYNTHÉTIQUES ==========
    st.subheader(f"{ICONS['stats']} {t.get('key_metrics', 'Key Metrics')}")
    
    # Compute census stats for all selected
    census_stats = compute_all_census_stats(df, selected_columns)
    
    # Display KPIs for first fluency variable (cwpm or orf)
    fluency_cols = [c for c in ["cwpm", "orf", "clpm"] if c in selected_columns]
    
    if fluency_cols:
        primary_col = fluency_cols[0]
        stats = census_stats.loc[primary_col] if primary_col in census_stats.index else {}
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                t.get("population", "Population"),
                f"{stats.get('N', 0):,}"
            )
        
        with col2:
            st.metric(
                f"{t.get('columns_of_interest', {}).get(primary_col, primary_col)} (μ)",
                f"{stats.get('mean', 0):.1f}"
            )
        
        with col3:
            floor_pct = stats.get('floor_pct', 0)
            st.metric(
                t.get("floor_effect", "Floor Effect (0)"),
                f"{floor_pct:.1f}%",
                delta="Critical" if floor_pct > 20 else None,
                delta_color="inverse"
            )
        
        with col4:
            cv = stats.get('cv', 0)
            st.metric(
                "CV (%)",
                f"{cv:.1f}%",
                help=t.get("cv_help", "Coefficient of Variation - measure of relative variability")
            )
    
    render_divider()
    
    # ========== SECTION 2: CLASSIFICATION EGRA (si cwpm présent) ==========
    classification = None
    if "cwpm" in selected_columns or "orf" in selected_columns:
        cwpm_col = "cwpm" if "cwpm" in df.columns else "orf"
        classification = classify_reading_performance(df, cwpm_col, language)
        
        if classification:
            st.subheader(f"{ICONS['egra']} {t.get('reading_classification', 'Reading Performance Classification')}")
            
            col1, col2 = st.columns([1, 1])
            
            with col1:
                # Pie chart
                fig_pie = create_performance_pie(classification, language)
                st.plotly_chart(fig_pie, use_container_width=True)
            
            with col2:
                # Summary table
                class_df = pd.DataFrame({
                    t.get("level", "Level"): list(classification["labels"].values()),
                    "N": list(classification["counts"].values()),
                    "%": list(classification["percentages"].values())
                })
                st.dataframe(class_df, use_container_width=True, hide_index=True)
                
                # Alert if high non-readers
                non_reader_pct = classification["percentages"]["non_reader"]
                if non_reader_pct > 20:
                    st.error(f"[!] {non_reader_pct}% {t.get('non_readers_alert', 'of students cannot read a single word')}")
                elif non_reader_pct > 10:
                    st.warning(f"[!] {non_reader_pct}% {t.get('non_readers_warning', 'non-readers detected')}")
            
            render_divider()
    
    # ========== SECTION 3: TABLEAU STATISTIQUES COMPLÈTES ==========
    st.subheader(f"{ICONS['table']} {t.get('complete_statistics', 'Complete Census Statistics')}")
    
    # Format display
    display_stats = census_stats.copy()
    
    # Translate column names
    display_stats.index = [t.get("columns_of_interest", {}).get(c, c) for c in display_stats.index]
    
    # Rename columns for clarity
    col_labels = {
        "N": "N",
        "mean": "μ (Mean)",
        "std": "σ (Std)",
        "cv": "CV (%)",
        "floor_pct": "Floor (%)",
        "ceiling_pct": "Ceiling (%)",
        "skewness": "Skewness",
        "kurtosis": "Kurtosis",
        "median": "Median",
        "q1": "Q1",
        "q3": "Q3",
        "p90": "P90"
    }
    display_stats = display_stats.rename(columns=col_labels)
    
    # Select key columns for display
    key_cols = ["N", "μ (Mean)", "σ (Std)", "CV (%)", "Median", "Q1", "Q3", "P90", "Floor (%)", "Ceiling (%)", "Skewness", "Kurtosis"]
    key_cols = [c for c in key_cols if c in display_stats.columns]
    
    st.dataframe(display_stats[key_cols], use_container_width=True)
    
    render_divider()
    
    # ========== SECTION 4: DISTRIBUTIONS ==========
    st.subheader(f"{ICONS['chart']} {t.get('distribution_scores', 'Distribution of Scores')}")
    
    # Comparative boxplot
    if len(selected_columns) > 1:
        fig_box = create_comparison_boxplot(df, selected_columns, t)
        st.plotly_chart(fig_box, use_container_width=True)
    
    # Individual distributions
    with st.expander(t.get("detailed_distributions", "[STAT] Detailed Distributions"), expanded=False):
        for column in selected_columns:
            col_name = t.get("columns_of_interest", {}).get(column, column)
            
            col1, col2 = st.columns([1, 2])
            
            with col1:
                # Mini stats
                if column in census_stats.index:
                    col_stats = census_stats.loc[column]
                    st.markdown(f"**{col_name}**")
                    st.write(f"μ = {col_stats['mean']:.2f}, σ = {col_stats['std']:.2f}")
                    st.write(f"Floor: {col_stats['floor_pct']:.1f}%, CV: {col_stats['cv']:.1f}%")
                    st.write(f"Skew: {col_stats['skewness']:.2f}, Kurt: {col_stats['kurtosis']:.2f}")
            
            with col2:
                # Histogram
                fig = create_distribution_plot(
                    df[column],
                    f"{t.get('distribution_of', 'Distribution of')} {col_name}"
                )
                st.plotly_chart(fig, use_container_width=True)
            
            st.markdown("---")
    
    render_divider()
    
    # ========== SECTION 5: AI INTERPRETATION ==========
    st.subheader(f"{ICONS['ai']} {t.get('ai_interpretation', 'AI Interpretation')}")
    
    ai_service = get_cross_ai_service(language)
    
    if ai_service.is_available:
        # Prepare data for AI
        stats_summary = census_stats.to_string()
        
        classification_text = ""
        if classification:
            classification_text = f"\nReading Classification: {classification['percentages']}"
        
        ai_data = {
            "data_summary": f"Census population: {len(df)} students, Variables: {', '.join(selected_columns)}",
            "statistics": stats_summary + classification_text
        }
        
        render_ai_interpretation_section(ai_service, PromptTemplate.STATISTICAL, ai_data, language)
    else:
        st.info(t.get("no_ai_configured", "Configure AI in sidebar for automatic interpretation"))
    
    render_divider()
    
    # ========== SECTION 6: EXPORT ==========
    export_bar = ExportBar(
        "statistical_overview",
        language,
        ExportConfig(enable_excel=False, enable_word=True, enable_csv=True, show_ai_option=False)
    )
    
    # Prepare export data
    csv_data = census_stats.to_csv().encode('utf-8-sig')
    
    # Session state for generated exports
    word_key = "stat_word_export"
    excel_key = "stat_excel_export"
    
    def generate_word():
        doc = create_word_report_v3(
            df, census_stats, selected_columns, 
            classification,
            t, language
        )
        buffer = BytesIO()
        doc.save(buffer)
        buffer.seek(0)
        st.session_state[word_key] = buffer.getvalue()
    
    def generate_excel():
        manager = ExportManager(language)
        sheets = {
            "Census_Statistics": census_stats.reset_index(),
        }
        if classification:
            class_df = pd.DataFrame({
                "Level": list(classification["labels"].values()),
                "Count": list(classification["counts"].values()),
                "Percentage": list(classification["percentages"].values())
            })
            sheets["Reading_Classification"] = class_df
        
        st.session_state[excel_key] = manager.export_to_excel(sheets)
    
    export_bar.render(
        csv_data=csv_data,
        word_data=st.session_state.get(word_key),
        excel_data=st.session_state.get(excel_key),
        on_word=generate_word if word_key not in st.session_state else None,
        on_excel=generate_excel if excel_key not in st.session_state else None
    )


# ==================== WORD REPORT ====================

def create_word_report_v3(df: pd.DataFrame,
                          census_stats: pd.DataFrame,
                          selected_columns: List[str],
                          classification: Optional[Dict],
                          t: Dict,
                          language: str):
    """Create Word report with census statistics."""
    from docx import Document
    from docx.shared import Inches, Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    import tempfile
    import os
    
    doc = Document()
    
    # Title
    title = doc.add_heading(t.get("title_statistics", "Statistical Overview - Census Analysis"), level=1)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Census context
    doc.add_paragraph(
        "This report presents population statistics (census data). "
        "All values represent true population parameters (μ, σ) rather than sample estimates."
    )
    doc.add_paragraph(f"Total Population: {len(df):,} students")
    doc.add_paragraph("")
    
    # Statistics table
    doc.add_heading(t.get("complete_statistics", "Census Statistics"), level=2)
    
    # Select key columns
    key_cols = ["N", "mean", "std", "cv", "floor_pct", "skewness"]
    key_cols = [c for c in key_cols if c in census_stats.columns]
    stats_display = census_stats[key_cols].round(2)
    
    table = doc.add_table(rows=len(stats_display) + 1, cols=len(key_cols) + 1)
    table.style = 'Table Grid'
    
    # Headers
    headers = ["Variable"] + ["N", "Mean (μ)", "Std (σ)", "CV (%)", "Floor (%)", "Skewness"][:len(key_cols)]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    
    # Data
    for i, (idx, row) in enumerate(stats_display.iterrows()):
        table.rows[i + 1].cells[0].text = t.get("columns_of_interest", {}).get(idx, idx)
        for j, val in enumerate(row):
            table.rows[i + 1].cells[j + 1].text = str(val)
    
    doc.add_paragraph("")
    
    # Classification table if available
    if classification:
        doc.add_heading("Reading Performance Classification (RTI Standards)", level=2)
        
        class_table = doc.add_table(rows=6, cols=3)
        class_table.style = 'Table Grid'
        class_table.rows[0].cells[0].text = "Level"
        class_table.rows[0].cells[1].text = "Count"
        class_table.rows[0].cells[2].text = "Percentage"
        
        for i, (level, count) in enumerate(classification["counts"].items()):
            class_table.rows[i + 1].cells[0].text = classification["labels"][level]
            class_table.rows[i + 1].cells[1].text = str(count)
            class_table.rows[i + 1].cells[2].text = f"{classification['percentages'][level]}%"
        
        doc.add_paragraph("")
    
    # Add charts
    doc.add_heading(t.get("distribution_scores", "Distribution of Scores"), level=2)
    
    with tempfile.TemporaryDirectory() as tmp_dir:
        for col in selected_columns[:4]:  # Limit to 4 charts
            if col in df.columns:
                col_name = t.get("columns_of_interest", {}).get(col, col)
                doc.add_heading(col_name, level=3)
                
                try:
                    fig = create_distribution_plot(df[col], f"Distribution: {col_name}")
                    img_path = os.path.join(tmp_dir, f"{col}.png")
                    fig.write_image(img_path, width=800, height=400)
                    doc.add_picture(img_path, width=Inches(6))
                except Exception as e:
                    doc.add_paragraph(f"Chart generation error: {str(e)}")
                doc.add_paragraph("")
    
    # Credits
    if CREDITS_AVAILABLE:
        add_credits_to_word_report(doc, language=language)
    
    return doc
