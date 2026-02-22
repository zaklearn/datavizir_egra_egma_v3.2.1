# ==================================================
# analyse6.py - Reliability Analysis (Census Adapted)
# Refactored with core modules - V3
# ==================================================

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from typing import Dict, List, Optional
from io import BytesIO

# Config
from config import translations

# Core modules
from core.ui_kit import (
    ExportBar, ExportConfig, AnalysisHeader, ICONS,
    show_warning, show_info, render_divider
)
from core.cross_ai_service import (
    get_cross_ai_service, PromptTemplate,
    render_ai_interpretation_section
)
from core.export_manager import ExportManager

# Cronbach module
try:
    from cronbach_items import (
        calculate_cronbach_by_task,
        results_to_dataframe,
        get_cronbach_summary,
        item_analysis_to_dataframe,
        detect_available_tasks,
        cronbach_alpha_census,
        interpret_alpha,
        CronbachResult
    )
    CRONBACH_ITEMS_AVAILABLE = True
except ImportError:
    CRONBACH_ITEMS_AVAILABLE = False

# Credits
try:
    from credits import add_credits_to_word_report
    CREDITS_AVAILABLE = True
except ImportError:
    CREDITS_AVAILABLE = False


# ==================== TRANSLATIONS ====================

RELIABILITY_TRANSLATIONS = {
    "en": {
        "title": "Test Reliability Analysis",
        "census_note": "Census data: Alpha values are population parameters (not estimates).",
        "mode_title": "Calculation Mode",
        "mode_advanced": "[OK] Advanced (individual items) - Recommended",
        "mode_standard": "[CHART] Standard (aggregated tasks) [!]",
        "advanced_info": "Calculates Cronbach's Alpha PER TASK on individual items. Psychometrically correct method.",
        "standard_warning": "[!] Standard mode calculates Alpha on aggregated tasks (different constructs). Not psychometrically valid. Use Advanced mode with RAW file.",
        "items_detected": "tasks with items detected",
        "use_main_file": "Use items from current file",
        "upload_raw": "Load RAW file with items",
        "no_items": "No items detected in file",
        "results_title": "Cronbach's Alpha Results",
        "tasks_analyzed": "Tasks Analyzed",
        "mean_alpha": "Mean α",
        "mean_sem": "Mean SEM",
        "good_excellent": "Good/Excellent",
        "visualization": "Visualization",
        "item_analysis": "Item Analysis",
        "select_task": "Select task for item analysis",
        "item_total_title": "Item-Total Correlations & Alpha if Deleted",
        "weak_items": "Items with r < 0.3 may not contribute to construct",
        "interpretation": "Interpretation",
        "recommendations": "Recommendations",
        "rec_satisfactory": "Instruments show satisfactory internal consistency",
        "rec_confidence": "Results can be used with confidence",
        "rec_review": "Review items for tasks with low reliability",
        "rec_revise": "Consider revising problematic items",
        "export": "Export",
        "sem_explanation": "SEM = measurement error. Lower = more precise scores."
    },
    "fr": {
        "title": "Analyse de Fiabilité des Tests",
        "census_note": "Données census : Les valeurs Alpha sont des paramètres de population.",
        "mode_title": "Mode de Calcul",
        "mode_advanced": "[OK] Avancé (items individuels) - Recommandé",
        "mode_standard": "[CHART] Standard (tâches agrégées) [!]",
        "advanced_info": "Calcule l'Alpha de Cronbach PAR TÂCHE sur les items individuels. Méthode psychométrique correcte.",
        "standard_warning": "[!] Le mode standard calcule l'Alpha sur des tâches agrégées (construits différents). Non valide. Utilisez le mode Avancé avec fichier RAW.",
        "items_detected": "tâches avec items détectés",
        "use_main_file": "Utiliser les items du fichier actuel",
        "upload_raw": "Charger fichier RAW avec items",
        "no_items": "Aucun item détecté",
        "results_title": "Résultats Alpha de Cronbach",
        "tasks_analyzed": "Tâches Analysées",
        "mean_alpha": "α Moyen",
        "mean_sem": "SEM Moyen",
        "good_excellent": "Bon/Excellent",
        "visualization": "Visualisation",
        "item_analysis": "Analyse des Items",
        "select_task": "Sélectionner tâche pour analyse items",
        "item_total_title": "Corrélations Item-Total & Alpha si Supprimé",
        "weak_items": "Items avec r < 0.3 peuvent ne pas contribuer au construit",
        "interpretation": "Interprétation",
        "recommendations": "Recommandations",
        "rec_satisfactory": "Les instruments montrent une cohérence interne satisfaisante",
        "rec_confidence": "Les résultats peuvent être utilisés avec confiance",
        "rec_review": "Revoir les items des tâches à faible fiabilité",
        "rec_revise": "Envisager de réviser les items problématiques",
        "export": "Export",
        "sem_explanation": "SEM = erreur de mesure. Plus bas = scores plus précis."
    },
    "ar": {
        "title": "تحليل موثوقية الاختبار",
        "census_note": "بيانات التعداد: قيم ألفا هي معايير سكانية.",
        "mode_title": "وضع الحساب",
        "mode_advanced": "[OK] متقدم (عناصر فردية) - موصى به",
        "mode_standard": "[CHART] قياسي (مهام مجمعة) [!]",
        "advanced_info": "يحسب معامل ألفا لكل مهمة على العناصر الفردية.",
        "standard_warning": "[!] الوضع القياسي يحسب ألفا على مهام مجمعة. غير صالح. استخدم الوضع المتقدم.",
        "items_detected": "مهام مع عناصر مكتشفة",
        "use_main_file": "استخدام العناصر من الملف الحالي",
        "upload_raw": "تحميل ملف RAW",
        "no_items": "لم يتم اكتشاف عناصر",
        "results_title": "نتائج معامل كرونباخ ألفا",
        "tasks_analyzed": "المهام المحللة",
        "mean_alpha": "متوسط α",
        "mean_sem": "متوسط SEM",
        "good_excellent": "جيد/ممتاز",
        "visualization": "التصور",
        "item_analysis": "تحليل العناصر",
        "select_task": "اختر المهمة لتحليل العناصر",
        "item_total_title": "ارتباطات العنصر-الإجمالي",
        "weak_items": "العناصر مع r < 0.3 قد لا تساهم",
        "interpretation": "التفسير",
        "recommendations": "التوصيات",
        "rec_satisfactory": "الأدوات تظهر اتساقاً داخلياً مرضياً",
        "rec_confidence": "يمكن استخدام النتائج بثقة",
        "rec_review": "مراجعة العناصر للمهام ذات الموثوقية المنخفضة",
        "rec_revise": "النظر في مراجعة العناصر الإشكالية",
        "export": "تصدير",
        "sem_explanation": "SEM = خطأ القياس. أقل = درجات أدق."
    }
}

def _t(language: str, key: str) -> str:
    return RELIABILITY_TRANSLATIONS.get(language, RELIABILITY_TRANSLATIONS["en"]).get(key, key)


# ==================== VISUALIZATIONS ====================

def create_alpha_bar_chart(results: List[CronbachResult], language: str) -> go.Figure:
    """Create bar chart with threshold lines."""
    tasks = [r.task_name for r in results]
    alphas = [r.alpha if r.alpha else 0 for r in results]
    colors = [r.color for r in results]
    
    fig = go.Figure()
    
    fig.add_trace(go.Bar(
        x=tasks,
        y=alphas,
        marker_color=colors,
        text=[f"{a:.2f}" if a else "N/A" for a in alphas],
        textposition="outside"
    ))
    
    # Threshold lines
    fig.add_hline(y=0.7, line_dash="dash", line_color="orange",
                  annotation_text="0.7 (Acceptable)")
    fig.add_hline(y=0.8, line_dash="dash", line_color="green",
                  annotation_text="0.8 (Good)")
    
    title = {
        "en": "Cronbach's Alpha by Task",
        "fr": "Alpha de Cronbach par Tâche",
        "ar": "معامل ألفا حسب المهمة"
    }
    
    fig.update_layout(
        title=title.get(language, title["en"]),
        yaxis_range=[0, 1.1],
        height=450,
        yaxis_title="α",
        xaxis_tickangle=-45
    )
    
    return fig


def create_item_analysis_chart(item_df: pd.DataFrame, task_name: str) -> go.Figure:
    """Create item-total correlation chart."""
    if item_df.empty:
        return None
    
    fig = go.Figure()
    
    colors = ['red' if f else 'steelblue' for f in item_df['Flag']]
    
    fig.add_trace(go.Bar(
        x=item_df['Item'],
        y=item_df['Item-Total r'],
        marker_color=colors,
        text=[f"{r:.2f}" for r in item_df['Item-Total r']],
        textposition="outside"
    ))
    
    fig.add_hline(y=0.3, line_dash="dash", line_color="red",
                  annotation_text="0.3 threshold")
    
    fig.update_layout(
        title=f"Item-Total Correlations: {task_name}",
        height=400,
        yaxis_title="r",
        xaxis_tickangle=-45
    )
    
    return fig


# ==================== MAIN FUNCTION ====================

def show_reliability(df: pd.DataFrame, language: str):
    """
    Reliability Analysis Module - Census Adapted.
    
    Features:
    - Cronbach Alpha (ddof=0 for census)
    - SEM (Standard Error of Measurement)
    - Item-total correlations
    - Alpha if item deleted
    """
    t = translations[language]
    tr = lambda k: _t(language, k)
    
    # ========== HEADER ==========
    header = AnalysisHeader(tr("title"), language, icon="🔬")
    header.render(
        description=tr("census_note"),
        metrics={"N (Population)": len(df)}
    )
    
    if not CRONBACH_ITEMS_AVAILABLE:
        st.error("cronbach_items.py module not available")
        return
    
    # ========== MODE SELECTION ==========
    st.subheader(f"⚙️ {tr('mode_title')}")
    
    # Detect items
    items_in_main = detect_available_tasks(df)
    egra_cols = [c for c in ["clpm", "phoneme", "sound_word", "cwpm", "listening", "orf", "comprehension"] if c in df.columns]
    egma_cols = [c for c in ["number_id", "discrimin", "missing_number", "addition", "subtraction", "problems"] if c in df.columns]
    
    mode = st.radio(
        tr("mode_title"),
        options=["advanced", "standard"],
        format_func=lambda x: tr(f"mode_{x}"),
        horizontal=True,
        label_visibility="collapsed"
    )
    
    render_divider()
    
    if mode == "advanced":
        _show_advanced_mode(df, items_in_main, language)
    else:
        _show_standard_mode(df, egra_cols, egma_cols, language)


def _show_advanced_mode(df: pd.DataFrame, items_in_main: Dict, language: str):
    """Advanced mode with item analysis."""
    tr = lambda k: _t(language, k)
    
    st.info(tr("advanced_info"))
    
    df_to_analyze = None
    
    if items_in_main:
        st.success(f"[OK] {len(items_in_main)} {tr('items_detected')}")
        for task, items in items_in_main.items():
            st.caption(f"  • {task}: {len(items)} items")
        
        if st.checkbox(tr("use_main_file"), value=True):
            df_to_analyze = df
    
    if df_to_analyze is None:
        st.markdown("---")
        raw_file = st.file_uploader(tr("upload_raw"), type=["xlsx", "xls", "csv"], key="rel_raw")
        
        if raw_file:
            try:
                df_to_analyze = pd.read_csv(raw_file) if raw_file.name.endswith('.csv') else pd.read_excel(raw_file)
                items_found = detect_available_tasks(df_to_analyze)
                if items_found:
                    st.success(f"[OK] {len(items_found)} {tr('items_detected')}")
                else:
                    st.warning(tr("no_items"))
                    df_to_analyze = None
            except Exception as e:
                st.error(f"Error: {str(e)[:100]}")
    
    if df_to_analyze is None:
        return
    
    # ========== CALCULATE ==========
    with st.spinner("Calculating..."):
        results = calculate_cronbach_by_task(df_to_analyze, include_item_analysis=True)
    
    if not results:
        st.warning("No results")
        return
    
    # ========== RESULTS ==========
    st.subheader(f"[CHART] {tr('results_title')}")
    
    df_results = results_to_dataframe(results)
    st.dataframe(df_results, use_container_width=True, hide_index=True)
    
    # KPIs
    summary = get_cronbach_summary(results)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(tr("tasks_analyzed"), summary["n_tasks"])
    col2.metric(tr("mean_alpha"), f"{summary['mean_alpha']:.3f}" if summary['mean_alpha'] else "N/A")
    col3.metric(tr("mean_sem"), f"{summary['mean_sem']:.2f}" if summary['mean_sem'] else "N/A",
                help=tr("sem_explanation"))
    col4.metric(tr("good_excellent"), summary["excellent_count"])
    
    render_divider()
    
    # ========== TABS ==========
    tab1, tab2, tab3, tab4 = st.tabs([
        f"[STAT] {tr('visualization')}",
        f"🔍 {tr('item_analysis')}",
        f"📝 {tr('interpretation')}",
        f"{ICONS['ai']} AI"
    ])
    
    with tab1:
        fig = create_alpha_bar_chart(results, language)
        st.plotly_chart(fig, use_container_width=True)
    
    with tab2:
        # Select task
        task_options = [r.task_name for r in results if r.item_analysis]
        if task_options:
            selected_task = st.selectbox(tr("select_task"), task_options)
            
            selected_result = next((r for r in results if r.task_name == selected_task), None)
            if selected_result:
                st.markdown(f"**{tr('item_total_title')}**")
                
                item_df = item_analysis_to_dataframe(selected_result)
                if not item_df.empty:
                    st.dataframe(item_df, use_container_width=True, hide_index=True)
                    
                    # Chart
                    fig_items = create_item_analysis_chart(item_df, selected_task)
                    if fig_items:
                        st.plotly_chart(fig_items, use_container_width=True)
                    
                    # Warnings
                    weak = item_df[item_df['Flag'] != '']
                    if not weak.empty:
                        st.warning(f"[!] {len(weak)} {tr('weak_items')}")
        else:
            st.info("No item analysis available")
    
    with tab3:
        _show_interpretation(results, language)
    
    with tab4:
        ai_service = get_cross_ai_service(language)
        if ai_service.is_available:
            summary_text = df_results.to_string(index=False)
            ai_data = {
                "reliability_data": summary_text,
                "n_tasks": summary["n_tasks"],
                "mean_alpha": summary["mean_alpha"]
            }
            render_ai_interpretation_section(ai_service, PromptTemplate.RELIABILITY, ai_data, language)
        else:
            st.info("Configure AI in sidebar")
    
    render_divider()
    
    # ========== EXPORT ==========
    _show_export(results, df_results, language)


def _show_standard_mode(df: pd.DataFrame, egra_cols: List[str], egma_cols: List[str], language: str):
    """Standard mode on aggregated tasks (with warning)."""
    tr = lambda k: _t(language, k)
    
    st.warning(tr("standard_warning"))
    
    results = []
    
    if egra_cols:
        alpha = cronbach_alpha_census(df[egra_cols].replace(-1, np.nan))
        interp, color = interpret_alpha(alpha)
        results.append({
            "Group": "EGRA", "N Tasks": len(egra_cols), "N": len(df),
            "Alpha": f"{alpha:.3f}" if alpha else "N/A", "Level": interp
        })
    
    if egma_cols:
        alpha = cronbach_alpha_census(df[egma_cols].replace(-1, np.nan))
        interp, color = interpret_alpha(alpha)
        results.append({
            "Group": "EGMA", "N Tasks": len(egma_cols), "N": len(df),
            "Alpha": f"{alpha:.3f}" if alpha else "N/A", "Level": interp
        })
    
    if results:
        df_results = pd.DataFrame(results)
        st.dataframe(df_results, use_container_width=True, hide_index=True)
        
        csv = df_results.to_csv(index=False).encode('utf-8-sig')
        st.download_button("[CSV] CSV", csv, "cronbach_standard.csv", "text/csv")


def _show_interpretation(results: List[CronbachResult], language: str):
    """Show interpretation."""
    tr = lambda k: _t(language, k)
    
    excellent = [r for r in results if r.alpha and r.alpha >= 0.8]
    acceptable = [r for r in results if r.alpha and 0.7 <= r.alpha < 0.8]
    poor = [r for r in results if r.alpha and r.alpha < 0.7]
    
    if excellent:
        st.success(f"**Good/Excellent (α ≥ 0.8):** {', '.join([r.task_name for r in excellent])}")
    if acceptable:
        st.info(f"**Acceptable (0.7-0.8):** {', '.join([r.task_name for r in acceptable])}")
    if poor:
        st.warning(f"**Needs Improvement (α < 0.7):** {', '.join([r.task_name for r in poor])}")
    
    st.markdown(f"**{tr('recommendations')}**")
    if not poor:
        st.markdown(f"- {tr('rec_satisfactory')}")
        st.markdown(f"- {tr('rec_confidence')}")
    else:
        st.markdown(f"- {tr('rec_review')}")
        st.markdown(f"- {tr('rec_revise')}")


def _show_export(results: List[CronbachResult], df_results: pd.DataFrame, language: str):
    """Export section."""
    tr = lambda k: _t(language, k)
    
    export_bar = ExportBar(
        "reliability",
        language,
        ExportConfig(enable_excel=False, enable_word=True, enable_csv=True)
    )
    
    csv_data = df_results.to_csv(index=False).encode('utf-8-sig')
    
    word_key = "rel_word"
    excel_key = "rel_excel"
    
    def gen_word():
        doc = _create_word_report(results, df_results, language)
        buf = BytesIO()
        doc.save(buf)
        buf.seek(0)
        st.session_state[word_key] = buf.getvalue()
    
    def gen_excel():
        manager = ExportManager(language)
        sheets = {"Reliability": df_results}
        # Add item analysis
        for r in results[:3]:  # First 3 tasks
            if r.item_analysis:
                item_df = item_analysis_to_dataframe(r)
                if not item_df.empty:
                    sheets[f"Items_{r.task_id}"] = item_df
        st.session_state[excel_key] = manager.export_to_excel(sheets)
    
    export_bar.render(
        csv_data=csv_data,
        word_data=st.session_state.get(word_key),
        excel_data=st.session_state.get(excel_key),
        on_word=gen_word if word_key not in st.session_state else None,
        on_excel=gen_excel if excel_key not in st.session_state else None
    )


def _create_word_report(results: List[CronbachResult], 
                        df_results: pd.DataFrame,
                        language: str):
    """Create Word report."""
    from docx import Document
    from docx.shared import Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    
    doc = Document()
    
    title = doc.add_heading("Reliability Analysis (Cronbach's Alpha) - Census Data", level=1)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    doc.add_paragraph(
        "Census context: Alpha values are population parameters. "
        "SEM indicates measurement precision."
    )
    doc.add_paragraph("")
    
    # Results table
    doc.add_heading("Results by Task", level=2)
    table = doc.add_table(rows=len(results) + 1, cols=6)
    table.style = 'Table Grid'
    
    headers = ["Task", "Category", "N Items", "α", "SEM", "Level"]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].text = h
    
    for i, r in enumerate(results):
        row = table.rows[i + 1].cells
        row[0].text = r.task_name
        row[1].text = r.category
        row[2].text = str(r.n_items)
        row[3].text = f"{r.alpha:.3f}" if r.alpha else "N/A"
        row[4].text = f"{r.sem:.2f}" if r.sem else "N/A"
        row[5].text = r.interpretation
    
    doc.add_paragraph("")
    
    # Interpretation guide
    doc.add_heading("Interpretation (George & Mallery, 2003)", level=2)
    doc.add_paragraph("• α ≥ 0.9: Excellent")
    doc.add_paragraph("• 0.8-0.9: Good")
    doc.add_paragraph("• 0.7-0.8: Acceptable")
    doc.add_paragraph("• 0.6-0.7: Questionable")
    doc.add_paragraph("• < 0.6: Poor/Unacceptable")
    
    if CREDITS_AVAILABLE:
        add_credits_to_word_report(doc, language=language)
    
    return doc
