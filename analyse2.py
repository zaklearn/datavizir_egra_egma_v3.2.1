# ==================================================
# analyse2.py - Zero Scores Analysis (Census Adapted)
# Refactored with core modules - V3
# ==================================================

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from typing import Dict, List, Optional, Any, Tuple
from io import BytesIO

# Config
from config import translations

# Core modules
from core.ui_kit import (
    VariableSelector, ExportBar, ExportConfig,
    AnalysisHeader, ResultsContainer, ICONS,
    show_info, show_warning, show_error, render_divider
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

# RTI International Zero Score Severity Thresholds
SEVERITY_THRESHOLDS = {
    "acceptable": (0, 10),      # < 10%
    "monitor": (10, 20),        # 10-20%
    "concerning": (20, 30),     # 20-30%
    "critical": (30, 100)       # > 30%
}

SEVERITY_LABELS = {
    "en": {
        "acceptable": "[OK] Acceptable (<10%)",
        "monitor": "[NOTE] Monitor (10-20%)",
        "concerning": "[WARN] Concerning (20-30%)",
        "critical": "[CRIT] Critical (>30%)"
    },
    "fr": {
        "acceptable": "[OK] Acceptable (<10%)",
        "monitor": "[NOTE] À surveiller (10-20%)",
        "concerning": "[WARN] Préoccupant (20-30%)",
        "critical": "[CRIT] Critique (>30%)"
    },
    "ar": {
        "acceptable": "[OK] مقبول (<10%)",
        "monitor": "[NOTE] يحتاج متابعة (10-20%)",
        "concerning": "[WARN] مقلق (20-30%)",
        "critical": "[CRIT] حرج (>30%)"
    }
}

# Foundational skills weights (higher = more critical if zero)
FOUNDATIONAL_SKILLS = {
    'cwpm': {'weight': 3, 'type': 'egra'},
    'orf': {'weight': 3, 'type': 'egra'},
    'comprehension': {'weight': 3, 'type': 'egra'},
    'addition': {'weight': 2, 'type': 'egma'},
    'subtraction': {'weight': 2, 'type': 'egma'},
    'problems': {'weight': 2, 'type': 'egma'},
    'number_id': {'weight': 1, 'type': 'egma'},
    'clpm': {'weight': 1, 'type': 'egra'},
    'phoneme': {'weight': 1, 'type': 'egra'},
    'sound_word': {'weight': 1, 'type': 'egra'},
    'listening': {'weight': 1, 'type': 'egra'},
    'discrimin': {'weight': 1, 'type': 'egma'},
    'missing_number': {'weight': 1, 'type': 'egma'},
}


# ==================== ZERO SCORES CALCULATIONS ====================

def classify_severity(pct: float) -> str:
    """Classify zero score percentage by RTI severity level."""
    if pct < 10:
        return "acceptable"
    elif pct < 20:
        return "monitor"
    elif pct < 30:
        return "concerning"
    else:
        return "critical"


def compute_zero_scores_census(df: pd.DataFrame, 
                                columns: List[str],
                                t: Dict) -> pd.DataFrame:
    """
    Compute zero scores with proper NA handling for census data.
    Returns population parameters, not estimates.
    """
    results = []
    
    for col in columns:
        if col not in df.columns:
            continue
            
        # Clean data - exclude NA and missing values
        valid_data = df[col].dropna()
        valid_data = valid_data[~valid_data.isin(MISSING_VALUES)]
        
        n_total = len(df)
        n_valid = len(valid_data)
        n_missing = n_total - n_valid
        n_zeros = int((valid_data == 0).sum())
        pct_zeros = round((n_zeros / n_valid * 100), 2) if n_valid > 0 else np.nan
        
        severity = classify_severity(pct_zeros) if n_valid > 0 else "N/A"
        weight = FOUNDATIONAL_SKILLS.get(col, {}).get('weight', 1)
        
        results.append({
            'task_code': col,
            'task': t.get("columns_of_interest", {}).get(col, col),
            'n_population': n_valid,
            'n_missing': n_missing,
            'n_zeros': n_zeros,
            'pct_zeros': pct_zeros,
            'severity': severity,
            'weight': weight,
            'is_foundational': weight >= 2
        })
    
    return pd.DataFrame(results)


def analyze_multi_zero_students(df: pd.DataFrame, 
                                 columns: List[str]) -> Dict[str, Any]:
    """
    Identify students with multiple zeros (high-risk population).
    Census context: actual population distribution.
    """
    # Clean columns
    valid_cols = [c for c in columns if c in df.columns]
    if not valid_cols:
        return None
    
    # Count zeros per student (exclude NA)
    df_temp = df[valid_cols].copy()
    for col in valid_cols:
        df_temp[col] = df_temp[col].replace(MISSING_VALUES, np.nan)
    
    n_zeros = (df_temp == 0).sum(axis=1)
    n_tasks = df_temp.notna().sum(axis=1)
    
    N = len(df)
    
    distribution = {
        'zero_none': int((n_zeros == 0).sum()),
        'zero_1': int((n_zeros == 1).sum()),
        'zero_2_3': int(((n_zeros >= 2) & (n_zeros <= 3)).sum()),
        'zero_4_plus': int((n_zeros >= 4).sum()),
    }
    
    pct_distribution = {k: round(v / N * 100, 1) for k, v in distribution.items()}
    
    # High risk students (4+ zeros)
    high_risk_mask = n_zeros >= 4
    high_risk_count = int(high_risk_mask.sum())
    
    return {
        'distribution': distribution,
        'pct_distribution': pct_distribution,
        'high_risk_count': high_risk_count,
        'high_risk_pct': round(high_risk_count / N * 100, 1),
        'total_students': N,
        'n_tasks_analyzed': len(valid_cols)
    }


def zero_scores_by_subgroup(df: pd.DataFrame,
                             score_columns: List[str],
                             group_col: str,
                             t: Dict) -> Tuple[pd.DataFrame, float]:
    """
    Zero scores breakdown by subgroup.
    Census: differences are REAL population differences, not estimates.
    """
    if group_col not in df.columns:
        return None, 0
    
    results = []
    
    for group in df[group_col].dropna().unique():
        group_data = df[df[group_col] == group]
        n_group = len(group_data)
        
        for col in score_columns:
            if col not in df.columns:
                continue
            valid_data = group_data[col].dropna()
            valid_data = valid_data[~valid_data.isin(MISSING_VALUES)]
            
            n_valid = len(valid_data)
            n_zeros = int((valid_data == 0).sum())
            pct = round((n_zeros / n_valid * 100), 1) if n_valid > 0 else np.nan
            
            results.append({
                'group': str(group),
                'task': t.get("columns_of_interest", {}).get(col, col),
                'task_code': col,
                'n': n_valid,
                'n_zeros': n_zeros,
                'pct_zeros': pct
            })
    
    if not results:
        return None, 0
    
    result_df = pd.DataFrame(results)
    
    # Calculate max gap between groups per task
    gaps = result_df.groupby('task_code')['pct_zeros'].agg(['max', 'min'])
    max_gap = (gaps['max'] - gaps['min']).max()
    
    return result_df, round(max_gap, 1)


def compute_weighted_severity_index(zero_scores_df: pd.DataFrame) -> float:
    """
    Weighted severity index based on foundational skills.
    Higher = more critical situation.
    """
    if zero_scores_df.empty:
        return 0
    
    weighted_sum = 0
    total_weight = 0
    
    for _, row in zero_scores_df.iterrows():
        if pd.notna(row['pct_zeros']):
            weighted_sum += row['pct_zeros'] * row['weight']
            total_weight += row['weight']
    
    return round(weighted_sum / total_weight, 1) if total_weight > 0 else 0


# ==================== VISUALIZATIONS ====================

def create_zero_scores_chart(zero_scores_df: pd.DataFrame, 
                              t: Dict,
                              language: str) -> go.Figure:
    """Create horizontal bar chart with RTI threshold lines."""
    df_sorted = zero_scores_df.sort_values('pct_zeros', ascending=True).copy()
    
    # Color by severity
    colors = []
    for sev in df_sorted['severity']:
        if sev == 'acceptable':
            colors.append('#4CAF50')
        elif sev == 'monitor':
            colors.append('#FFC107')
        elif sev == 'concerning':
            colors.append('#FF9800')
        else:
            colors.append('#D32F2F')
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        x=df_sorted['pct_zeros'],
        y=df_sorted['task'],
        orientation='h',
        marker_color=colors,
        text=[f"{v:.1f}%" for v in df_sorted['pct_zeros']],
        textposition='outside'
    ))
    
    # RTI threshold lines
    thresholds = [(10, 'yellow', 'Acceptable'), (20, 'orange', 'Monitor'), (30, 'red', 'Critical')]
    for val, color, label in thresholds:
        fig.add_vline(x=val, line_dash="dash", line_color=color, opacity=0.7)
        fig.add_annotation(x=val, y=-0.5, text=label, showarrow=False,
                          font=dict(size=9, color=color), yshift=-10)
    
    title = {
        "en": "Percentage of Students with Zero Scores by Task",
        "fr": "Pourcentage d'élèves avec score zéro par tâche",
        "ar": "نسبة الطلاب بدرجة صفر حسب المهمة"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        xaxis_title=t.get("percentage_column", "Percentage (%)"),
        yaxis_title=t.get("task_column", "Task"),
        height=400,
        showlegend=False,
        xaxis=dict(range=[0, max(60, df_sorted['pct_zeros'].max() + 10)])
    )
    
    return fig


def create_subgroup_heatmap(subgroup_df: pd.DataFrame,
                             group_col_name: str,
                             language: str) -> go.Figure:
    """Create heatmap of zero scores by subgroup."""
    if subgroup_df is None or subgroup_df.empty:
        return None
    
    # Pivot for heatmap
    pivot = subgroup_df.pivot(index='task', columns='group', values='pct_zeros')
    
    title = {
        "en": f"Zero Scores (%) by {group_col_name}",
        "fr": f"Scores zéro (%) par {group_col_name}",
        "ar": f"الدرجات الصفرية (%) حسب {group_col_name}"
    }
    
    fig = go.Figure(data=go.Heatmap(
        z=pivot.values,
        x=pivot.columns,
        y=pivot.index,
        colorscale='RdYlGn_r',
        text=np.round(pivot.values, 1),
        texttemplate='%{text}%',
        textfont={"size": 10},
        colorbar=dict(title='%')
    ))
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=350
    )
    
    return fig


def create_multi_zero_chart(multi_zero_data: Dict, language: str) -> go.Figure:
    """Create pie chart for multi-zero distribution."""
    if not multi_zero_data:
        return None
    
    labels_map = {
        "en": ['No zeros', '1 zero', '2-3 zeros', '4+ zeros (High Risk)'],
        "fr": ['Aucun zéro', '1 zéro', '2-3 zéros', '4+ zéros (Risque élevé)'],
        "ar": ['بدون أصفار', 'صفر واحد', '2-3 أصفار', '4+ أصفار (خطر عالي)']
    }
    
    labels = labels_map.get(language, labels_map["en"])
    values = list(multi_zero_data['distribution'].values())
    colors = ['#4CAF50', '#8BC34A', '#FFC107', '#D32F2F']
    
    fig = go.Figure(data=[go.Pie(
        labels=labels,
        values=values,
        hole=0.4,
        marker_colors=colors,
        textinfo='percent+value',
        textposition='outside'
    )])
    
    title = {
        "en": "Distribution of Students by Number of Zero Scores",
        "fr": "Distribution des élèves par nombre de scores zéro",
        "ar": "توزيع الطلاب حسب عدد الدرجات الصفرية"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        height=400
    )
    
    return fig


# ==================== MAIN FUNCTION ====================

def show_zero_scores(df: pd.DataFrame, language: str):
    """
    Zero Scores Analysis Module - Adapted for CENSUS context.
    
    Features:
    - RTI severity thresholds (10/20/30%)
    - Multi-zero student profiles
    - Subgroup analysis (gender, school)
    - Weighted severity index
    - AI interpretation
    """
    t = translations[language]
    
    # ========== HEADER ==========
    header = AnalysisHeader(
        t.get("analysis2_title", "Zero Scores Analysis"),
        language,
        icon="[TARGET]"
    )
    
    census_note = {
        "en": "Census data: Zero score percentages are population parameters (not estimates).",
        "fr": "Données census : Les pourcentages de scores zéro sont des paramètres de population.",
        "ar": "بيانات التعداد: نسب الدرجات الصفرية هي معايير سكانية."
    }
    
    header.render(
        description=census_note.get(language, census_note["en"]),
        metrics={"N (Population)": len(df)}
    )
    
    # ========== VARIABLE SELECTION ==========
    selector = VariableSelector(df, language, key_prefix="zero_")
    selected_egra, selected_egma = selector.render()
    selected_columns = selected_egra + selected_egma
    
    if not selected_columns:
        show_warning(t.get("warning_select_task", "Please select at least one task."))
        return
    
    # ========== COMPUTE ALL STATISTICS ==========
    zero_scores_df = compute_zero_scores_census(df, selected_columns, t)
    multi_zero_data = analyze_multi_zero_students(df, selected_columns)
    severity_index = compute_weighted_severity_index(zero_scores_df)
    
    # ========== SECTION 1: KPIs ==========
    st.subheader(f"{ICONS['stats']} {t.get('key_metrics', 'Key Metrics')}")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            t.get("population", "Population"),
            f"{len(df):,}"
        )
    
    with col2:
        if multi_zero_data:
            at_least_one = multi_zero_data['total_students'] - multi_zero_data['distribution']['zero_none']
            pct = round(at_least_one / multi_zero_data['total_students'] * 100, 1)
            st.metric(
                t.get("students_with_zeros", "Students with ≥1 zero"),
                f"{at_least_one:,}",
                f"{pct}%"
            )
    
    with col3:
        if multi_zero_data:
            st.metric(
                t.get("high_risk_students", "High Risk (4+ zeros)"),
                f"{multi_zero_data['high_risk_count']:,}",
                f"{multi_zero_data['high_risk_pct']}%",
                delta_color="inverse"
            )
    
    with col4:
        st.metric(
            t.get("severity_index", "Severity Index"),
            f"{severity_index:.1f}",
            "Critical" if severity_index > 20 else ("Warning" if severity_index > 10 else "OK"),
            delta_color="inverse" if severity_index > 10 else "normal"
        )
    
    render_divider()
    
    # ========== SECTION 2: ZERO SCORES BY TASK ==========
    st.subheader(f"{ICONS['table']} {t.get('table_zero_scores', 'Zero Scores by Task')}")
    
    # Display table with severity colors
    display_df = zero_scores_df[['task', 'n_population', 'n_zeros', 'pct_zeros', 'severity']].copy()
    display_df.columns = [
        t.get("task_column", "Task"),
        "N",
        t.get("count_column", "Zero Count"),
        t.get("percentage_column", "% Zero"),
        t.get("severity_column", "Severity")
    ]
    
    # Apply severity labels
    severity_labels = SEVERITY_LABELS.get(language, SEVERITY_LABELS["en"])
    display_df[t.get("severity_column", "Severity")] = display_df[t.get("severity_column", "Severity")].map(
        lambda x: severity_labels.get(x, x)
    )
    
    st.dataframe(display_df, use_container_width=True, hide_index=True)
    
    # Chart
    fig_bars = create_zero_scores_chart(zero_scores_df, t, language)
    st.plotly_chart(fig_bars, use_container_width=True)
    
    # Foundational skills warning
    critical_foundational = zero_scores_df[
        (zero_scores_df['is_foundational']) & (zero_scores_df['pct_zeros'] >= 20)
    ]
    if not critical_foundational.empty:
        tasks = ", ".join(critical_foundational['task'].tolist())
        st.error(f"[!] {t.get('foundational_alert', 'Critical foundational skills affected')}: {tasks}")
    
    render_divider()
    
    # ========== SECTION 3: MULTI-ZERO PROFILES ==========
    if multi_zero_data:
        st.subheader(f"👥 {t.get('multi_zero_title', 'Student Risk Profiles')}")
        
        col1, col2 = st.columns([1, 1])
        
        with col1:
            fig_pie = create_multi_zero_chart(multi_zero_data, language)
            if fig_pie:
                st.plotly_chart(fig_pie, use_container_width=True)
        
        with col2:
            # Summary table
            profile_labels = {
                "en": ["No zeros", "1 zero", "2-3 zeros", "4+ zeros (High Risk)"],
                "fr": ["Aucun zéro", "1 zéro", "2-3 zéros", "4+ zéros (Risque élevé)"],
                "ar": ["بدون أصفار", "صفر واحد", "2-3 أصفار", "4+ أصفار (خطر)"]
            }
            labels = profile_labels.get(language, profile_labels["en"])
            
            profile_df = pd.DataFrame({
                t.get("profile", "Profile"): labels,
                "N": list(multi_zero_data['distribution'].values()),
                "%": list(multi_zero_data['pct_distribution'].values())
            })
            st.dataframe(profile_df, use_container_width=True, hide_index=True)
            
            if multi_zero_data['high_risk_pct'] > 10:
                st.error(f"[!] {multi_zero_data['high_risk_pct']}% {t.get('high_risk_warning', 'of students are at high risk')}")
        
        render_divider()
    
    # ========== SECTION 4: SUBGROUP ANALYSIS ==========
    st.subheader(f"[CHART] {t.get('subgroup_analysis', 'Subgroup Analysis')}")
    
    tab1, tab2 = st.tabs([
        f"[GEN] {t.get('by_gender', 'By Gender')}", 
        f"[SCH] {t.get('by_school', 'By School')}"
    ])
    
    with tab1:
        if 'stgender' in df.columns:
            gender_df, gender_gap = zero_scores_by_subgroup(df, selected_columns, 'stgender', t)
            if gender_df is not None:
                fig_gender = create_subgroup_heatmap(gender_df, t.get("gender", "Gender"), language)
                if fig_gender:
                    st.plotly_chart(fig_gender, use_container_width=True)
                st.info(f"📏 {t.get('max_gap', 'Maximum gap between groups')}: {gender_gap}%")
        else:
            st.info(t.get("no_gender_column", "Gender column (stgender) not available"))
    
    with tab2:
        if 'school' in df.columns:
            n_schools = df['school'].nunique()
            if n_schools <= 15:  # Only show if manageable number
                school_df, school_gap = zero_scores_by_subgroup(df, selected_columns, 'school', t)
                if school_df is not None:
                    fig_school = create_subgroup_heatmap(school_df, t.get("school", "School"), language)
                    if fig_school:
                        st.plotly_chart(fig_school, use_container_width=True)
                    st.info(f"📏 {t.get('max_gap', 'Maximum gap between schools')}: {school_gap}%")
            else:
                st.info(f"{n_schools} {t.get('too_many_schools', 'schools - use filters for detailed view')}")
        else:
            st.info(t.get("no_school_column", "School column not available"))
    
    render_divider()
    
    # ========== SECTION 5: AI INTERPRETATION ==========
    st.subheader(f"{ICONS['ai']} {t.get('ai_interpretation', 'AI Interpretation')}")
    
    ai_service = get_cross_ai_service(language)
    
    if ai_service.is_available:
        # Prepare data for AI
        zero_summary = zero_scores_df[['task', 'pct_zeros', 'severity']].to_string(index=False)
        
        ai_data = {
            "zero_scores_data": zero_summary,
            "n_students": len(df)
        }
        
        render_ai_interpretation_section(ai_service, PromptTemplate.ZERO_SCORES, ai_data, language)
    else:
        st.info(t.get("no_ai_configured", "Configure AI in sidebar for automatic interpretation"))
    
    render_divider()
    
    # ========== SECTION 6: EXPORT ==========
    export_bar = ExportBar(
        "zero_scores",
        language,
        ExportConfig(enable_excel=False, enable_word=True, enable_csv=True, show_ai_option=False)
    )
    
    # Prepare export data
    csv_data = zero_scores_df.to_csv(index=False).encode('utf-8-sig')
    
    # Session state for generated exports
    word_key = "zero_word_export"
    excel_key = "zero_excel_export"
    
    def generate_word():
        doc = create_word_report_v3(
            df, zero_scores_df, multi_zero_data, fig_bars,
            t, language
        )
        buffer = BytesIO()
        doc.save(buffer)
        buffer.seek(0)
        st.session_state[word_key] = buffer.getvalue()
    
    def generate_excel():
        manager = ExportManager(language)
        sheets = {
            "Zero_Scores": zero_scores_df,
        }
        if multi_zero_data:
            profile_df = pd.DataFrame({
                "Profile": ["No zeros", "1 zero", "2-3 zeros", "4+ zeros"],
                "Count": list(multi_zero_data['distribution'].values()),
                "Percentage": list(multi_zero_data['pct_distribution'].values())
            })
            sheets["Risk_Profiles"] = profile_df
        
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
                          zero_scores_df: pd.DataFrame,
                          multi_zero_data: Optional[Dict],
                          fig: go.Figure,
                          t: Dict,
                          language: str):
    """Create Word report with zero scores analysis."""
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    import tempfile
    import os
    
    doc = Document()
    
    # Title
    title = doc.add_heading(t.get("analysis2_title", "Zero Scores Analysis - Census Data"), level=1)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Context
    doc.add_paragraph(
        "This report analyzes zero scores (floor effect) across assessment tasks. "
        "All percentages represent true population values (census data)."
    )
    doc.add_paragraph(f"Total Population: {len(df):,} students")
    doc.add_paragraph("")
    
    # Summary metrics
    doc.add_heading("Key Metrics", level=2)
    if multi_zero_data:
        doc.add_paragraph(f"• Students with at least one zero: {multi_zero_data['total_students'] - multi_zero_data['distribution']['zero_none']:,}")
        doc.add_paragraph(f"• High-risk students (4+ zeros): {multi_zero_data['high_risk_count']:,} ({multi_zero_data['high_risk_pct']}%)")
    doc.add_paragraph("")
    
    # Zero scores table
    doc.add_heading("Zero Scores by Task", level=2)
    
    table_data = zero_scores_df[['task', 'n_population', 'n_zeros', 'pct_zeros', 'severity']]
    table = doc.add_table(rows=len(table_data) + 1, cols=5)
    table.style = 'Table Grid'
    
    headers = ["Task", "N", "Zero Count", "% Zero", "Severity"]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    
    for i, (_, row) in enumerate(table_data.iterrows()):
        table.rows[i + 1].cells[0].text = str(row['task'])
        table.rows[i + 1].cells[1].text = str(row['n_population'])
        table.rows[i + 1].cells[2].text = str(row['n_zeros'])
        table.rows[i + 1].cells[3].text = f"{row['pct_zeros']:.1f}%"
        table.rows[i + 1].cells[4].text = row['severity'].title()
    
    doc.add_paragraph("")
    
    # Chart
    doc.add_heading("Visualization", level=2)
    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            img_path = os.path.join(tmp_dir, "zero_scores.png")
            fig.write_image(img_path, width=900, height=500)
            doc.add_picture(img_path, width=Inches(6))
    except Exception as e:
        doc.add_paragraph(f"Chart generation error: {str(e)}")
    
    doc.add_paragraph("")
    
    # RTI thresholds reference
    doc.add_heading("RTI Severity Thresholds", level=2)
    doc.add_paragraph("• < 10%: Acceptable")
    doc.add_paragraph("• 10-20%: Monitor")
    doc.add_paragraph("• 20-30%: Concerning")
    doc.add_paragraph("• > 30%: Critical")
    
    # Credits
    if CREDITS_AVAILABLE:
        add_credits_to_word_report(doc, language=language)
    
    return doc
