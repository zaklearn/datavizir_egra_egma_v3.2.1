# ==================================================
# analyse12.py - International Comparison (Census)
# Refactored V3 - % meeting benchmark, Learning Poverty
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


# ==================== INTERNATIONAL BENCHMARKS ====================
# Sources: RTI International, USAID, World Bank, UNESCO

INTERNATIONAL_BENCHMARKS = {
    # EGRA - Grade 2-3 End of Year
    "clpm": {"standard": 40, "label": "Letters/min", "source": "RTI"},
    "phoneme": {"standard": 8, "label": "Phonemes/10", "source": "RTI"},
    "sound_word": {"standard": 10, "label": "Words/min", "source": "RTI"},
    "cwpm": {"standard": 45, "label": "Words/min", "source": "RTI/USAID"},
    "orf": {"standard": 45, "label": "Words/min", "source": "RTI"},
    "listening": {"standard": 4, "label": "Score/5", "source": "RTI"},
    "comprehension": {"standard": 4, "label": "Score/5", "source": "RTI"},
    
    # EGMA - Grade 2-3
    "number_id": {"standard": 20, "label": "Correct/20", "source": "RTI"},
    "discrimin": {"standard": 8, "label": "Correct/10", "source": "RTI"},
    "missing_number": {"standard": 8, "label": "Correct/10", "source": "RTI"},
    "addition": {"standard": 16, "label": "Correct/20", "source": "RTI"},
    "subtraction": {"standard": 14, "label": "Correct/20", "source": "RTI"},
    "problems": {"standard": 4, "label": "Correct/5", "source": "World Bank"}
}

# Achievement status thresholds
ACHIEVEMENT_THRESHOLDS = {
    "excellent": 90,
    "satisfactory": 70,
    "concerning": 50
}


# ==================== BENCHMARK CALCULATIONS ====================

def percent_meeting_benchmark(df: pd.DataFrame, col: str, benchmark: float) -> Dict:
    """
    % students meeting or exceeding benchmark.
    Primary policy metric (World Bank Learning Poverty).
    """
    valid_data = df[col].dropna()
    valid_data = valid_data[~valid_data.isin(MISSING_VALUES)]
    
    n_total = len(valid_data)
    if n_total == 0:
        return {'n_total': 0, 'n_meeting': 0, 'pct_meeting': None, 'status': 'N/A'}
    
    n_meeting = int((valid_data >= benchmark).sum())
    pct = round(n_meeting / n_total * 100, 1)
    
    # Status classification
    if pct >= ACHIEVEMENT_THRESHOLDS["excellent"]:
        status = "[OK] Excellent"
    elif pct >= ACHIEVEMENT_THRESHOLDS["satisfactory"]:
        status = "[NOTE] Satisfactory"
    elif pct >= ACHIEVEMENT_THRESHOLDS["concerning"]:
        status = "[WARN] Concerning"
    else:
        status = "[CRIT] Critical"
    
    return {
        'n_total': n_total,
        'n_meeting': n_meeting,
        'n_below': n_total - n_meeting,
        'pct_meeting': pct,
        'pct_below': round(100 - pct, 1),
        'status': status
    }


def benchmark_distribution(df: pd.DataFrame, col: str, benchmark: float) -> Dict:
    """Distribution of students relative to benchmark."""
    valid_data = df[col].dropna()
    valid_data = valid_data[~valid_data.isin(MISSING_VALUES)]
    
    n = len(valid_data)
    if n == 0:
        return {}
    
    distribution = {
        'far_below': int((valid_data < benchmark * 0.5).sum()),
        'below': int(((valid_data >= benchmark * 0.5) & (valid_data < benchmark)).sum()),
        'at_level': int(((valid_data >= benchmark) & (valid_data < benchmark * 1.2)).sum()),
        'above': int((valid_data >= benchmark * 1.2).sum())
    }
    
    pct = {k: round(v / n * 100, 1) for k, v in distribution.items()}
    
    return {'counts': distribution, 'percentages': pct}


def benchmark_by_school(df: pd.DataFrame, col: str, benchmark: float, 
                        school_col: str = 'school') -> pd.DataFrame:
    """% meeting benchmark BY SCHOOL."""
    if school_col not in df.columns:
        return pd.DataFrame()
    
    results = []
    for school in df[school_col].dropna().unique():
        school_data = df[df[school_col] == school][col].dropna()
        school_data = school_data[~school_data.isin(MISSING_VALUES)]
        
        n = len(school_data)
        if n > 0:
            n_meeting = int((school_data >= benchmark).sum())
            pct = round(n_meeting / n * 100, 1)
            results.append({
                'school': school,
                'n': n,
                'mean': round(school_data.mean(), 1),
                'n_meeting': n_meeting,
                'pct_meeting': pct
            })
    
    return pd.DataFrame(results).sort_values('pct_meeting', ascending=False)


def benchmark_equity_gap(df: pd.DataFrame, col: str, benchmark: float,
                          group_col: str) -> Dict:
    """Equity gap in benchmark achievement between groups."""
    if group_col not in df.columns:
        return {}
    
    results = {}
    for group in df[group_col].dropna().unique():
        group_data = df[df[group_col] == group][col].dropna()
        group_data = group_data[~group_data.isin(MISSING_VALUES)]
        
        if len(group_data) > 0:
            pct = round((group_data >= benchmark).sum() / len(group_data) * 100, 1)
            results[str(group)] = pct
    
    if len(results) >= 2:
        gap = max(results.values()) - min(results.values())
        if gap < 10:
            equity_status = "[OK] Equitable"
        elif gap < 20:
            equity_status = "[WARN] Moderate gap"
        else:
            equity_status = "[CRIT] Inequitable"
    else:
        gap = 0
        equity_status = "N/A"
    
    return {'by_group': results, 'gap': round(gap, 1), 'status': equity_status}


# ==================== VISUALIZATIONS ====================

def create_comparison_chart(comparison_df: pd.DataFrame, language: str) -> go.Figure:
    """Bar chart: Local mean vs Benchmark."""
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        name='Local',
        x=comparison_df['variable'],
        y=comparison_df['local_mean'],
        marker_color='#2196F3'
    ))
    
    fig.add_trace(go.Bar(
        name='Benchmark',
        x=comparison_df['variable'],
        y=comparison_df['benchmark'],
        marker_color='#4CAF50'
    ))
    
    title = {
        "en": "Local Mean vs International Benchmark",
        "fr": "Moyenne Locale vs Benchmark International",
        "ar": "المتوسط المحلي مقابل المعيار الدولي"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        barmode='group',
        height=400,
        xaxis_tickangle=-45
    )
    
    return fig


def create_pct_meeting_chart(achievement_df: pd.DataFrame, language: str) -> go.Figure:
    """Bar chart: % students meeting benchmark."""
    colors = []
    for pct in achievement_df['pct_meeting']:
        if pct is None:
            colors.append('gray')
        elif pct >= 90:
            colors.append('#4CAF50')
        elif pct >= 70:
            colors.append('#FFC107')
        elif pct >= 50:
            colors.append('#FF9800')
        else:
            colors.append('#D32F2F')
    
    fig = go.Figure(go.Bar(
        x=achievement_df['variable'],
        y=achievement_df['pct_meeting'],
        marker_color=colors,
        text=[f"{p:.0f}%" if p else "N/A" for p in achievement_df['pct_meeting']],
        textposition='outside'
    ))
    
    # Reference lines
    fig.add_hline(y=90, line_dash="solid", line_color="green",
                  annotation_text="90% Excellent")
    fig.add_hline(y=70, line_dash="dash", line_color="orange",
                  annotation_text="70% Satisfactory")
    fig.add_hline(y=50, line_dash="dot", line_color="red",
                  annotation_text="50% Concerning")
    
    title = {
        "en": "% Students Meeting International Benchmark",
        "fr": "% Élèves Atteignant le Benchmark International",
        "ar": "% الطلاب الذين يستوفون المعيار الدولي"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=450,
        yaxis_range=[0, 110],
        yaxis_title="%",
        xaxis_tickangle=-45
    )
    
    return fig


def create_distribution_chart(df: pd.DataFrame, col: str, benchmark: float,
                               col_name: str, language: str) -> go.Figure:
    """Histogram with benchmark line."""
    valid_data = df[col].dropna()
    valid_data = valid_data[~valid_data.isin(MISSING_VALUES)]
    
    fig = go.Figure()
    
    fig.add_trace(go.Histogram(
        x=valid_data,
        nbinsx=30,
        marker_color='#2196F3',
        opacity=0.7
    ))
    
    fig.add_vline(x=benchmark, line_width=3, line_color="red",
                  annotation_text=f"Benchmark: {benchmark}")
    
    title = {
        "en": f"Distribution: {col_name}",
        "fr": f"Distribution: {col_name}",
        "ar": f"التوزيع: {col_name}"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=350,
        xaxis_title=col_name,
        yaxis_title="Count"
    )
    
    return fig


def create_school_benchmark_chart(school_df: pd.DataFrame, language: str) -> go.Figure:
    """Bar chart: % meeting by school."""
    if school_df.empty:
        return None
    
    colors = ['#4CAF50' if p >= 70 else '#FFC107' if p >= 50 else '#D32F2F' 
              for p in school_df['pct_meeting']]
    
    fig = go.Figure(go.Bar(
        x=school_df['school'],
        y=school_df['pct_meeting'],
        marker_color=colors,
        text=[f"{p:.0f}%" for p in school_df['pct_meeting']],
        textposition='outside'
    ))
    
    fig.add_hline(y=70, line_dash="dash", line_color="orange")
    
    title = {
        "en": "% Meeting Benchmark by School",
        "fr": "% Atteignant le Benchmark par École",
        "ar": "% الذين يستوفون المعيار حسب المدرسة"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=400,
        xaxis_tickangle=-45
    )
    
    return fig


# ==================== MAIN FUNCTION ====================

def show_international_comparison(df: pd.DataFrame, language: str):
    """
    International Comparison Module - Census.
    Compares local data to RTI/USAID/UNESCO benchmarks.
    """
    t = translations[language]
    
    # ========== HEADER ==========
    header = AnalysisHeader(
        t.get("title_international", "International Comparison"),
        language, icon="[INT]"
    )
    
    census_note = {
        "en": "Census data: Values are population parameters compared to international standards.",
        "fr": "Données census : Paramètres de population comparés aux standards internationaux.",
        "ar": "بيانات التعداد: معايير السكان مقارنة بالمعايير الدولية."
    }
    
    header.render(
        description=census_note.get(language, census_note["en"]),
        metrics={"N (Population)": len(df)}
    )
    
    # ========== VARIABLE SELECTION ==========
    selector = VariableSelector(df, language, key_prefix="intl_")
    selected_egra, selected_egma = selector.render()
    
    # Filter to variables with benchmarks
    available = [c for c in selected_egra + selected_egma if c in INTERNATIONAL_BENCHMARKS]
    
    if not available:
        show_warning(t.get("no_benchmark_vars", "No variables with international benchmarks selected."))
        return
    
    # ========== COMPUTE STATISTICS ==========
    comparison_data = []
    achievement_data = []
    
    for col in available:
        col_name = t.get("columns_of_interest", {}).get(col, col)
        benchmark = INTERNATIONAL_BENCHMARKS[col]["standard"]
        
        valid_data = df[col].dropna()
        valid_data = valid_data[~valid_data.isin(MISSING_VALUES)]
        
        local_mean = round(valid_data.mean(), 2) if len(valid_data) > 0 else None
        local_std = round(valid_data.std(ddof=0), 2) if len(valid_data) > 0 else None
        pct_of_benchmark = round(local_mean / benchmark * 100, 1) if local_mean and benchmark else None
        
        achievement = percent_meeting_benchmark(df, col, benchmark)
        
        comparison_data.append({
            'variable': col_name,
            'variable_code': col,
            'local_mean': local_mean,
            'local_std': local_std,
            'benchmark': benchmark,
            'pct_of_benchmark': pct_of_benchmark,
            'source': INTERNATIONAL_BENCHMARKS[col]["source"]
        })
        
        achievement_data.append({
            'variable': col_name,
            'variable_code': col,
            'benchmark': benchmark,
            'n_total': achievement['n_total'],
            'n_meeting': achievement['n_meeting'],
            'pct_meeting': achievement['pct_meeting'],
            'status': achievement['status']
        })
    
    comparison_df = pd.DataFrame(comparison_data)
    achievement_df = pd.DataFrame(achievement_data)
    
    # ========== KPIs ==========
    st.subheader(f"{ICONS['stats']} {t.get('key_metrics', 'Key Metrics')}")
    
    col1, col2, col3, col4 = st.columns(4)
    
    col1.metric(t.get("population", "Population"), f"{len(df):,}")
    
    avg_pct_meeting = achievement_df['pct_meeting'].mean() if achievement_df['pct_meeting'].notna().any() else 0
    col2.metric(t.get("avg_meeting", "Avg % Meeting"), f"{avg_pct_meeting:.1f}%")
    
    learning_poverty = 100 - avg_pct_meeting
    col3.metric(
        t.get("learning_poverty", "Learning Poverty"),
        f"{learning_poverty:.1f}%",
        help="World Bank: % not meeting minimum proficiency"
    )
    
    n_critical = len(achievement_df[achievement_df['status'] == "[CRIT] Critical"])
    col4.metric(t.get("critical_vars", "Critical Areas"), n_critical)
    
    render_divider()
    
    # ========== TABS ==========
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        f"[CHART] {t.get('means_comparison', 'Means')}",
        f"[TARGET] {t.get('pct_meeting', '% Meeting')}",
        f"[STAT] {t.get('distribution', 'Distribution')}",
        f"[SCH] {t.get('by_school', 'By School')}",
        f"[GEN] {t.get('equity', 'Equity')}"
    ])
    
    # TAB 1: Means Comparison
    with tab1:
        display_comp = comparison_df[['variable', 'local_mean', 'local_std', 'benchmark', 'pct_of_benchmark', 'source']].copy()
        display_comp.columns = [
            t.get("variable", "Variable"),
            t.get("local_mean", "Local Mean"),
            t.get("std", "Std Dev"),
            t.get("benchmark", "Benchmark"),
            t.get("pct_of_benchmark", "% of Benchmark"),
            t.get("source", "Source")
        ]
        st.dataframe(display_comp, use_container_width=True, hide_index=True)
        
        fig_comp = create_comparison_chart(comparison_df, language)
        st.plotly_chart(fig_comp, use_container_width=True)
    
    # TAB 2: % Meeting Benchmark
    with tab2:
        st.markdown(f"**{t.get('meeting_explanation', '% of students scoring at or above international benchmark')}**")
        
        display_ach = achievement_df[['variable', 'benchmark', 'n_total', 'n_meeting', 'pct_meeting', 'status']].copy()
        display_ach.columns = [
            t.get("variable", "Variable"),
            t.get("benchmark", "Benchmark"),
            "N Total",
            "N Meeting",
            "% Meeting",
            t.get("status", "Status")
        ]
        st.dataframe(display_ach, use_container_width=True, hide_index=True)
        
        fig_ach = create_pct_meeting_chart(achievement_df, language)
        st.plotly_chart(fig_ach, use_container_width=True)
        
        # Alert for critical areas
        critical = achievement_df[achievement_df['status'] == "[CRIT] Critical"]
        if not critical.empty:
            vars_list = ", ".join(critical['variable'].tolist())
            st.error(f"[!] {t.get('critical_alert', 'Critical areas (<50% meeting)')}: {vars_list}")
    
    # TAB 3: Distribution
    with tab3:
        dist_var = st.selectbox(
            t.get("select_variable", "Variable"),
            available,
            format_func=lambda x: t.get("columns_of_interest", {}).get(x, x),
            key="dist_var"
        )
        
        benchmark = INTERNATIONAL_BENCHMARKS[dist_var]["standard"]
        col_name = t.get("columns_of_interest", {}).get(dist_var, dist_var)
        
        fig_dist = create_distribution_chart(df, dist_var, benchmark, col_name, language)
        st.plotly_chart(fig_dist, use_container_width=True)
        
        # Distribution breakdown
        dist = benchmark_distribution(df, dist_var, benchmark)
        if dist:
            dist_labels = {
                "en": ["Far Below (<50%)", "Below (50-99%)", "At Level (100-119%)", "Above (≥120%)"],
                "fr": ["Très en-dessous (<50%)", "En-dessous (50-99%)", "Au niveau (100-119%)", "Au-dessus (≥120%)"],
                "ar": ["أقل بكثير (<50%)", "أقل (50-99%)", "في المستوى (100-119%)", "أعلى (≥120%)"]
            }
            labels = dist_labels.get(language, dist_labels["en"])
            
            dist_df = pd.DataFrame({
                t.get("level", "Level"): labels,
                "N": list(dist['counts'].values()),
                "%": list(dist['percentages'].values())
            })
            st.dataframe(dist_df, use_container_width=True, hide_index=True)
    
    # TAB 4: By School
    with tab4:
        if 'school' in df.columns:
            school_var = st.selectbox(
                t.get("select_variable", "Variable"),
                available,
                format_func=lambda x: t.get("columns_of_interest", {}).get(x, x),
                key="school_var"
            )
            
            benchmark = INTERNATIONAL_BENCHMARKS[school_var]["standard"]
            school_df = benchmark_by_school(df, school_var, benchmark, 'school')
            
            if not school_df.empty:
                st.dataframe(school_df, use_container_width=True, hide_index=True)
                
                fig_school = create_school_benchmark_chart(school_df, language)
                if fig_school:
                    st.plotly_chart(fig_school, use_container_width=True)
                
                # Alert
                low_schools = school_df[school_df['pct_meeting'] < 50]
                if not low_schools.empty:
                    schools = ", ".join(low_schools['school'].tolist())
                    st.error(f"[!] {t.get('low_schools', 'Schools <50% meeting')}: {schools}")
        else:
            st.info(t.get("no_school", "School column not available"))
    
    # TAB 5: Equity
    with tab5:
        equity_var = st.selectbox(
            t.get("select_variable", "Variable"),
            available,
            format_func=lambda x: t.get("columns_of_interest", {}).get(x, x),
            key="equity_var"
        )
        
        benchmark = INTERNATIONAL_BENCHMARKS[equity_var]["standard"]
        
        # By gender
        gender_col = next((c for c in ['stgender', 'gender'] if c in df.columns), None)
        if gender_col:
            st.markdown(f"**{t.get('by_gender', 'By Gender')}**")
            equity = benchmark_equity_gap(df, equity_var, benchmark, gender_col)
            if equity:
                eq_df = pd.DataFrame({
                    t.get("group", "Group"): list(equity['by_group'].keys()),
                    "% Meeting": list(equity['by_group'].values())
                })
                st.dataframe(eq_df, use_container_width=True, hide_index=True)
                st.info(f"📏 {t.get('equity_gap', 'Equity Gap')}: {equity['gap']}% - {equity['status']}")
    
    render_divider()
    
    # ========== AI ==========
    st.subheader(f"{ICONS['ai']} AI Interpretation")
    ai_service = get_cross_ai_service(language)
    
    if ai_service.is_available:
        summary = achievement_df[['variable', 'pct_meeting', 'status']].to_string(index=False)
        ai_data = {"benchmark_data": summary, "learning_poverty": learning_poverty}
        render_ai_interpretation_section(ai_service, PromptTemplate.INTERNATIONAL, ai_data, language)
    
    render_divider()
    
    # ========== EXPORT ==========
    export_bar = ExportBar("international", language,
                           ExportConfig(enable_excel=False, enable_word=True, enable_csv=True))
    
    export_df = comparison_df.merge(
        achievement_df[['variable', 'pct_meeting', 'status']], on='variable'
    )
    csv_data = export_df.to_csv(index=False).encode('utf-8-sig')
    
    word_key = "intl_word"
    excel_key = "intl_excel"
    
    def gen_word():
        doc = _create_word_report(comparison_df, achievement_df, t, language)
        buf = BytesIO()
        doc.save(buf)
        buf.seek(0)
        st.session_state[word_key] = buf.getvalue()
    
    def gen_excel():
        manager = ExportManager(language)
        sheets = {"Comparison": comparison_df, "Achievement": achievement_df}
        st.session_state[excel_key] = manager.export_to_excel(sheets)
    
    export_bar.render(
        csv_data=csv_data,
        word_data=st.session_state.get(word_key),
        excel_data=st.session_state.get(excel_key),
        on_word=gen_word if word_key not in st.session_state else None,
        on_excel=gen_excel if excel_key not in st.session_state else None
    )


# ==================== WORD REPORT ====================

def _create_word_report(comparison_df: pd.DataFrame, achievement_df: pd.DataFrame,
                        t: Dict, language: str):
    """Create Word report."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    
    doc = Document()
    
    title = doc.add_heading("International Comparison Report - Census Data", level=1)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph("Sources: RTI International, USAID, World Bank, UNESCO")
    doc.add_paragraph("")
    
    # Learning Poverty
    avg_meeting = achievement_df['pct_meeting'].mean() if achievement_df['pct_meeting'].notna().any() else 0
    learning_poverty = 100 - avg_meeting
    doc.add_heading("Key Finding", level=2)
    doc.add_paragraph(f"Learning Poverty: {learning_poverty:.1f}% of students not meeting minimum proficiency")
    doc.add_paragraph("")
    
    # Achievement table
    doc.add_heading("% Students Meeting International Benchmarks", level=2)
    
    table = doc.add_table(rows=len(achievement_df) + 1, cols=5)
    table.style = 'Table Grid'
    
    headers = ["Variable", "Benchmark", "N Total", "% Meeting", "Status"]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    
    for i, (_, row) in enumerate(achievement_df.iterrows()):
        cells = table.rows[i + 1].cells
        cells[0].text = row['variable']
        cells[1].text = str(row['benchmark'])
        cells[2].text = str(row['n_total'])
        cells[3].text = f"{row['pct_meeting']:.1f}%" if row['pct_meeting'] else "N/A"
        cells[4].text = row['status']
    
    doc.add_paragraph("")
    doc.add_heading("References", level=2)
    doc.add_paragraph("• RTI International (2016). EGRA/EGMA Toolkit")
    doc.add_paragraph("• World Bank (2019). Learning Poverty Brief")
    doc.add_paragraph("• UNESCO SDG 4.1.1 Minimum Proficiency Standards")
    
    if CREDITS_AVAILABLE:
        add_credits_to_word_report(doc, language=language)
    
    return doc
