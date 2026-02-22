"""
master_report_main.py - Master Synthesis Report Module
DataVizir EGRA/EGMA v3.2.1 - CENSUS ADAPTED

Professional synthesis reports with census-appropriate metrics:
- Cohen's d for group comparisons (gender, language)
- Eta² for multi-group comparisons (schools)
- GPI (Gender Parity Index) UNESCO standard
- % Meeting Benchmark + Learning Poverty (World Bank)
- SEM (Standard Error of Measurement)
- Floor/Ceiling effects (RTI)
- NO hypothesis tests (p-values inappropriate for census)
"""

import streamlit as st
import pandas as pd
import numpy as np
import gc
from io import BytesIO
from datetime import datetime
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
import logging

# Word/Excel
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from openpyxl import Workbook
from openpyxl.utils.dataframe import dataframe_to_rows

# Config
from config import translations, egra_columns, egma_columns

# Core modules
try:
    from core.cross_ai_service import get_cross_ai_service
    CORE_AI_AVAILABLE = True
except ImportError:
    CORE_AI_AVAILABLE = False

# Credits
try:
    from credits import add_credits_to_word_report
    CREDITS_AVAILABLE = True
except ImportError:
    CREDITS_AVAILABLE = False

logger = logging.getLogger(__name__)

# ==============================================================================
# CONSTANTS - CENSUS THRESHOLDS
# ==============================================================================

GPI_PARITY_LOW, GPI_PARITY_HIGH = 0.97, 1.03
ZERO_THRESHOLDS = {"ok": 10, "warning": 20, "critical": 30}
RTI_LEVELS = [(0, 0, "Non-reader"), (1, 19, "Emergent"), (20, 44, "Beginner"), (45, 999, "Established")]

BENCHMARKS = {
    "clpm": 40, "phoneme": 8, "sound_word": 10, "cwpm": 45, "orf": 45,
    "listening": 4, "comprehension": 4, "number_id": 20, "discrimin": 8,
    "missing_number": 8, "addition": 16, "subtraction": 14, "problems": 4
}

ALPHA_THRESHOLDS = [(0.9, "Excellent"), (0.8, "Good"), (0.7, "Acceptable"),
                    (0.6, "Questionable"), (0.0, "Poor")]

MISSING_VALUES = [-1, -99, 999, -999, '', ' ', None]

# ==============================================================================
# TRANSLATIONS
# ==============================================================================

MASTER_TR = {
    "en": {
        "title": "[TARGET] Master Synthesis Report",
        "intro": "Generate a census-adapted report with effect sizes, GPI, and Learning Poverty metrics.",
        "census_note": "[CHART] Census Data: All metrics are population parameters. Effect sizes measure practical significance.",
        "select_analyses": "[TABLE] Select Analyses",
        "analysis_1": "[CHART] Statistical Overview",
        "analysis_2": "[!] Zero Scores Analysis",
        "analysis_3": "[LINK] Correlation Analysis",
        "analysis_4": "[TARGET] Reliability (Cronbach + SEM)",
        "analysis_5": "[SCH] School Performance (Eta²)",
        "analysis_6": "[GEN] Gender Gap (Cohen's d + GPI)",
        "analysis_7": "[INT] International Benchmarks",
        "analysis_8": "[LANG] Language Effect (Cohen's d)",
        "ai_options": "[AI] AI Options",
        "include_ai": "Include AI Executive Summary",
        "export_format": "📁 Export Format",
        "format_word": "Word", "format_excel": "Excel", "format_both": "Both",
        "generate_btn": "[GO] Generate Report",
        "generating": "Generating...",
        "success": "[OK] Report generated!",
        "download_word": "📝 Download Word",
        "download_excel": "[CHART] Download Excel",
        "preview": "[TABLE] Preview",
        "new_report": "[REFRESH] New Report",
        "students": "Students", "schools": "Schools",
    },
    "fr": {
        "title": "[TARGET] Rapport de Synthèse",
        "intro": "Rapport census avec tailles d'effet, GPI et Learning Poverty.",
        "census_note": "[CHART] Données Census : Paramètres de population. Tailles d'effet = importance pratique.",
        "select_analyses": "[TABLE] Sélectionner Analyses",
        "analysis_1": "[CHART] Aperçu Statistique",
        "analysis_2": "[!] Scores Zéro",
        "analysis_3": "[LINK] Corrélations",
        "analysis_4": "[TARGET] Fiabilité (Cronbach + SEM)",
        "analysis_5": "[SCH] Écoles (Eta²)",
        "analysis_6": "[GEN] Genre (Cohen's d + GPI)",
        "analysis_7": "[INT] Benchmarks Internationaux",
        "analysis_8": "[LANG] Langue (Cohen's d)",
        "ai_options": "[AI] Options IA",
        "include_ai": "Inclure synthèse IA",
        "export_format": "📁 Format",
        "format_word": "Word", "format_excel": "Excel", "format_both": "Les deux",
        "generate_btn": "[GO] Générer",
        "generating": "Génération...",
        "success": "[OK] Rapport généré !",
        "download_word": "📝 Télécharger Word",
        "download_excel": "[CHART] Télécharger Excel",
        "preview": "[TABLE] Aperçu",
        "new_report": "[REFRESH] Nouveau",
        "students": "Élèves", "schools": "Écoles",
    },
    "ar": {
        "title": "[TARGET] تقرير التوليف",
        "intro": "تقرير مع أحجام التأثير ومؤشرات اليونسكو.",
        "census_note": "[CHART] بيانات التعداد: معايير سكانية.",
        "select_analyses": "[TABLE] اختر التحليلات",
        "analysis_1": "[CHART] نظرة إحصائية",
        "analysis_2": "[!] الدرجات الصفرية",
        "analysis_3": "[LINK] الارتباطات",
        "analysis_4": "[TARGET] الموثوقية",
        "analysis_5": "[SCH] المدارس",
        "analysis_6": "[GEN] الجنس",
        "analysis_7": "[INT] المعايير الدولية",
        "analysis_8": "[LANG] اللغة",
        "ai_options": "[AI] خيارات AI",
        "include_ai": "تضمين ملخص AI",
        "export_format": "📁 التنسيق",
        "format_word": "Word", "format_excel": "Excel", "format_both": "كلاهما",
        "generate_btn": "[GO] إنشاء",
        "generating": "جاري الإنشاء...",
        "success": "[OK] تم الإنشاء!",
        "download_word": "📝 تحميل Word",
        "download_excel": "[CHART] تحميل Excel",
        "preview": "[TABLE] معاينة",
        "new_report": "[REFRESH] جديد",
        "students": "الطلاب", "schools": "المدارس",
    }
}

def t(lang: str, key: str) -> str:
    return MASTER_TR.get(lang, MASTER_TR["en"]).get(key, key)

# ==============================================================================
# DATA STRUCTURES
# ==============================================================================

@dataclass
class AnalysisResult:
    id: str
    title: str
    table: Optional[pd.DataFrame] = None
    stats: Dict[str, Any] = field(default_factory=dict)
    interpretation: str = ""

@dataclass
class ReportData:
    title: str
    generated_at: datetime
    kpis: Dict[str, Any]
    analyses: Dict[str, AnalysisResult]
    ai_summary: str = ""
    language: str = "en"

# ==============================================================================
# CENSUS STATISTICAL FUNCTIONS
# ==============================================================================

def clean_data(series: pd.Series) -> pd.Series:
    return series.replace(MISSING_VALUES, np.nan).dropna()

def cohens_d(group1: pd.Series, group2: pd.Series) -> Dict:
    """Cohen's d - Census: TRUE effect size (ddof=0)."""
    g1, g2 = clean_data(group1), clean_data(group2)
    n1, n2 = len(g1), len(g2)
    
    if n1 < 2 or n2 < 2:
        return {"d": None, "magnitude": "N/A", "n1": n1, "n2": n2}
    
    mean1, mean2 = g1.mean(), g2.mean()
    pooled_std = np.sqrt((n1 * g1.var(ddof=0) + n2 * g2.var(ddof=0)) / (n1 + n2))
    d = (mean1 - mean2) / pooled_std if pooled_std > 0 else 0
    
    abs_d = abs(d)
    mag = "Large" if abs_d >= 0.8 else "Medium" if abs_d >= 0.5 else "Small" if abs_d >= 0.2 else "Negligible"
    
    return {"d": round(d, 3), "magnitude": mag, "mean1": round(mean1, 2), "mean2": round(mean2, 2), "n1": n1, "n2": n2}

def eta_squared(df: pd.DataFrame, score_col: str, group_col: str) -> Dict:
    """Eta² - Census: TRUE variance explained."""
    data = df[[score_col, group_col]].dropna()
    data = data[~data[score_col].isin(MISSING_VALUES)]
    
    if len(data) < 3:
        return {"eta2": None, "magnitude": "N/A"}
    
    grand_mean = data[score_col].mean()
    ss_total = ((data[score_col] - grand_mean) ** 2).sum()
    
    if ss_total == 0:
        return {"eta2": 0, "magnitude": "Negligible"}
    
    group_stats = data.groupby(group_col)[score_col].agg(['mean', 'count'])
    ss_between = sum(row['count'] * (row['mean'] - grand_mean) ** 2 for _, row in group_stats.iterrows())
    eta2 = ss_between / ss_total
    
    mag = "Large" if eta2 >= 0.14 else "Medium" if eta2 >= 0.06 else "Small" if eta2 >= 0.01 else "Negligible"
    return {"eta2": round(eta2, 4), "magnitude": mag, "n_groups": len(group_stats)}

def gender_parity_index(df: pd.DataFrame, score_col: str, gender_col: str, girl_val, boy_val) -> Dict:
    """UNESCO GPI = Girls mean / Boys mean."""
    girls = clean_data(df[df[gender_col] == girl_val][score_col])
    boys = clean_data(df[df[gender_col] == boy_val][score_col])
    
    girls_mean = girls.mean() if len(girls) > 0 else 0
    boys_mean = boys.mean() if len(boys) > 0 else 0
    gpi = girls_mean / boys_mean if boys_mean > 0 else None
    
    status = "N/A" if gpi is None else "Parity" if GPI_PARITY_LOW <= gpi <= GPI_PARITY_HIGH else "Boys+" if gpi < GPI_PARITY_LOW else "Girls+"
    return {"gpi": round(gpi, 3) if gpi else None, "status": status}

def percent_meeting_benchmark(df: pd.DataFrame, col: str, benchmark: float) -> Dict:
    """% meeting benchmark + Learning Poverty."""
    data = clean_data(df[col])
    n = len(data)
    if n == 0:
        return {"pct_meeting": None, "learning_poverty": None, "n": 0}
    
    n_meeting = int((data >= benchmark).sum())
    pct = round(n_meeting / n * 100, 1)
    return {"pct_meeting": pct, "learning_poverty": round(100 - pct, 1), "n": n}

def floor_ceiling_effects(df: pd.DataFrame, col: str) -> Dict:
    data = clean_data(df[col])
    n = len(data)
    if n == 0:
        return {"floor_pct": None, "ceiling_pct": None}
    return {"floor_pct": round((data == 0).sum() / n * 100, 1),
            "ceiling_pct": round((data == data.max()).sum() / n * 100, 1)}

def cronbach_alpha_sem(df: pd.DataFrame, cols: List[str]) -> Dict:
    """Cronbach alpha + SEM (ddof=0 for census)."""
    data = df[cols].replace(MISSING_VALUES, np.nan).dropna()
    if data.shape[1] < 2 or data.shape[0] < 3:
        return {"alpha": None, "sem": None, "level": "N/A"}
    
    item_vars = data.var(axis=0, ddof=0)
    total_scores = data.sum(axis=1)
    total_var = total_scores.var(ddof=0)
    
    if total_var == 0:
        return {"alpha": None, "sem": None, "level": "N/A"}
    
    n_items = data.shape[1]
    alpha = (n_items / (n_items - 1)) * (1 - item_vars.sum() / total_var)
    sigma = total_scores.std(ddof=0)
    sem = sigma * np.sqrt(1 - alpha) if alpha < 1 else 0
    
    level = next((label for thresh, label in ALPHA_THRESHOLDS if alpha >= thresh), "Poor")
    return {"alpha": round(alpha, 3), "sem": round(sem, 2), "level": level, "n_items": n_items}

# ==============================================================================
# ANALYSIS RUNNER - CENSUS ADAPTED
# ==============================================================================

class CensusAnalysisRunner:
    def __init__(self, df: pd.DataFrame, language: str = "en"):
        self.df = df
        self.lang = language
        self.egra_cols = [c for c in egra_columns if c in df.columns]
        self.egma_cols = [c for c in egma_columns if c in df.columns]
        self.all_cols = self.egra_cols + self.egma_cols
        self.school_col = self._find_col(['school', 'school_name', 'ecole'])
        self.gender_col = self._find_col(['stgender', 'gender', 'sexe'])
        self.lang_col = self._find_col(['language_teaching', 'language', 'lang'])
    
    def _find_col(self, candidates: List[str]) -> Optional[str]:
        return next((c for c in candidates if c in self.df.columns), None)
    
    def run_statistical(self) -> AnalysisResult:
        results = []
        for col in self.all_cols:
            data = clean_data(self.df[col])
            if len(data) > 0:
                fc = floor_ceiling_effects(self.df, col)
                results.append({"Variable": col, "N": len(data), "Mean": round(data.mean(), 2),
                               "Std": round(data.std(ddof=0), 2), "Floor%": fc["floor_pct"], "Ceiling%": fc["ceiling_pct"]})
        return AnalysisResult(id="statistical", title=t(self.lang, "analysis_1"), table=pd.DataFrame(results),
                             stats={"n_students": len(self.df)}, interpretation=f"Census: N={len(self.df)}, ddof=0 for std.")
    
    def run_zero_scores(self) -> AnalysisResult:
        results, critical = [], 0
        for col in self.all_cols:
            data = clean_data(self.df[col])
            if len(data) > 0:
                pct = round((data == 0).sum() / len(data) * 100, 1)
                level = "[CRIT] Critical" if pct >= 30 else "[WARN] Warning" if pct >= 20 else "[NOTE] Concern" if pct >= 10 else "[OK] OK"
                if pct >= 30: critical += 1
                results.append({"Variable": col, "Zero%": pct, "Level": level})
        table = pd.DataFrame(results).sort_values("Zero%", ascending=False) if results else pd.DataFrame()
        return AnalysisResult(id="zero_scores", title=t(self.lang, "analysis_2"), table=table,
                             stats={"critical": critical}, interpretation=f"{critical} critical (>30%).")
    
    def run_correlation(self) -> AnalysisResult:
        if len(self.all_cols) < 2:
            return AnalysisResult(id="correlation", title=t(self.lang, "analysis_3"))
        corr = self.df[self.all_cols].replace(MISSING_VALUES, np.nan).corr()
        pairs = []
        for i, c1 in enumerate(corr.columns):
            for j, c2 in enumerate(corr.columns):
                if i < j:
                    r = corr.loc[c1, c2]
                    if not pd.isna(r):
                        mag = "Large" if abs(r) >= 0.5 else "Medium" if abs(r) >= 0.3 else "Small"
                        pairs.append({"Var1": c1, "Var2": c2, "r": round(r, 3), "Magnitude": mag})
        pairs_df = pd.DataFrame(pairs).sort_values("r", ascending=False, key=abs)
        return AnalysisResult(id="correlation", title=t(self.lang, "analysis_3"), table=pairs_df.head(20),
                             stats={"strong": len([p for p in pairs if abs(p["r"]) >= 0.5])},
                             interpretation="Census: r = population correlation.")
    
    def run_reliability(self) -> AnalysisResult:
        results = []
        for name, cols in [("EGRA", self.egra_cols), ("EGMA", self.egma_cols)]:
            if len(cols) >= 2:
                res = cronbach_alpha_sem(self.df, cols)
                if res["alpha"]: results.append({"Assessment": name, "Alpha": res["alpha"], "SEM": res["sem"], "Level": res["level"]})
        return AnalysisResult(id="reliability", title=t(self.lang, "analysis_4"), table=pd.DataFrame(results) if results else None,
                             interpretation="Census: α and SEM with ddof=0.")
    
    def run_school(self) -> AnalysisResult:
        if not self.school_col:
            return AnalysisResult(id="school", title=t(self.lang, "analysis_5"), stats={"error": "No school column"})
        eta_results = []
        for col in self.all_cols:
            res = eta_squared(self.df, col, self.school_col)
            if res["eta2"] is not None:
                eta_results.append({"Variable": col, "Eta²": res["eta2"], "Magnitude": res["magnitude"]})
        table = pd.DataFrame(eta_results).sort_values("Eta²", ascending=False) if eta_results else pd.DataFrame()
        n_schools = self.df[self.school_col].nunique()
        return AnalysisResult(id="school", title=t(self.lang, "analysis_5"), table=table,
                             stats={"n_schools": n_schools}, interpretation=f"Census: Eta² = variance by school. {n_schools} schools.")
    
    def run_gender(self) -> AnalysisResult:
        if not self.gender_col:
            return AnalysisResult(id="gender", title=t(self.lang, "analysis_6"), stats={"error": "No gender column"})
        vals = self.df[self.gender_col].dropna().unique()
        boy_val = next((v for v in vals if str(v).lower() in ['1', 'boy', 'm', 'male', 'garçon']), vals[0] if len(vals) >= 1 else None)
        girl_val = next((v for v in vals if str(v).lower() in ['0', 'girl', 'f', 'female', 'fille']), vals[1] if len(vals) >= 2 else None)
        if boy_val is None or girl_val is None:
            return AnalysisResult(id="gender", title=t(self.lang, "analysis_6"), stats={"error": "Cannot identify genders"})
        
        results = []
        for col in self.all_cols:
            d_res = cohens_d(self.df[self.df[self.gender_col] == boy_val][col], self.df[self.df[self.gender_col] == girl_val][col])
            gpi_res = gender_parity_index(self.df, col, self.gender_col, girl_val, boy_val)
            if d_res["d"] is not None:
                results.append({"Variable": col, "Boys": d_res["mean1"], "Girls": d_res["mean2"],
                               "Cohen's d": d_res["d"], "Magnitude": d_res["magnitude"], "GPI": gpi_res["gpi"], "Parity": gpi_res["status"]})
        large_gaps = len([r for r in results if abs(r.get("Cohen's d", 0) or 0) >= 0.5])
        return AnalysisResult(id="gender", title=t(self.lang, "analysis_6"), table=pd.DataFrame(results),
                             stats={"large_gaps": large_gaps}, interpretation=f"Census: {large_gaps} large gaps (|d|≥0.5). GPI parity: 0.97-1.03.")
    
    def run_international(self) -> AnalysisResult:
        results, total_lp = [], []
        for col in self.all_cols:
            if col in BENCHMARKS:
                res = percent_meeting_benchmark(self.df, col, BENCHMARKS[col])
                if res["pct_meeting"] is not None:
                    results.append({"Variable": col, "Benchmark": BENCHMARKS[col], "% Meeting": res["pct_meeting"],
                                   "Learning Poverty": res["learning_poverty"]})
                    total_lp.append(res["learning_poverty"])
        table = pd.DataFrame(results).sort_values("% Meeting") if results else pd.DataFrame()
        avg_lp = round(np.mean(total_lp), 1) if total_lp else None
        return AnalysisResult(id="international", title=t(self.lang, "analysis_7"), table=table,
                             stats={"avg_learning_poverty": avg_lp}, interpretation=f"Census: Avg Learning Poverty = {avg_lp}%.")
    
    def run_language(self) -> AnalysisResult:
        if not self.lang_col:
            return AnalysisResult(id="language", title=t(self.lang, "analysis_8"), stats={"error": "No language column"})
        vals = self.df[self.lang_col].dropna().unique()
        if len(vals) < 2:
            return AnalysisResult(id="language", title=t(self.lang, "analysis_8"), stats={"error": "Need 2+ languages"})
        lang1, lang2 = vals[0], vals[1]
        results = []
        for col in self.all_cols:
            d_res = cohens_d(self.df[self.df[self.lang_col] == lang1][col], self.df[self.df[self.lang_col] == lang2][col])
            if d_res["d"] is not None:
                results.append({"Variable": col, str(lang1): d_res["mean1"], str(lang2): d_res["mean2"],
                               "Cohen's d": d_res["d"], "Magnitude": d_res["magnitude"]})
        large_gaps = len([r for r in results if abs(r.get("Cohen's d", 0) or 0) >= 0.5])
        return AnalysisResult(id="language", title=t(self.lang, "analysis_8"), table=pd.DataFrame(results),
                             stats={"large_gaps": large_gaps, "lang1": str(lang1), "lang2": str(lang2)},
                             interpretation=f"Census: {large_gaps} large language gaps (|d|≥0.5).")

# ==============================================================================
# AI SUMMARY
# ==============================================================================

def generate_ai_summary(report_data: ReportData) -> str:
    if not CORE_AI_AVAILABLE:
        return _fallback_summary(report_data)
    try:
        ai_service = get_cross_ai_service(report_data.language)
        if not ai_service.is_available:
            return _fallback_summary(report_data)
        context = f"Census analysis: {report_data.kpis.get('n_students', 'N/A')} students.\n"
        for analysis in report_data.analyses.values():
            context += f"- {analysis.title}: {analysis.interpretation}\n"
        prompt = f"Generate executive summary for EGRA/EGMA census report. Focus on effect sizes, not p-values.\n{context}"
        response = ai_service.generate(prompt)
        return response.content if response.success else _fallback_summary(report_data)
    except Exception as e:
        logger.error(f"AI error: {e}")
        return _fallback_summary(report_data)

def _fallback_summary(report_data: ReportData) -> str:
    lines = [f"**Population**: {report_data.kpis.get('n_students', 'N/A')} students", "**Data**: Census (complete population)", ""]
    for analysis in report_data.analyses.values():
        lines.append(f"- {analysis.title}: {analysis.interpretation}")
    return "\n".join(lines)

# ==============================================================================
# EXPORT
# ==============================================================================

def export_to_word(report_data: ReportData) -> bytes:
    doc = Document()
    doc.add_heading(report_data.title, 0).alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph(f"Generated: {report_data.generated_at.strftime('%Y-%m-%d %H:%M')} | Data: CENSUS")
    doc.add_heading("Overview", 1)
    doc.add_paragraph(f"Students: {report_data.kpis.get('n_students', 'N/A')} | Schools: {report_data.kpis.get('n_schools', 'N/A')}")
    if report_data.ai_summary:
        doc.add_heading("Executive Summary", 1)
        doc.add_paragraph(report_data.ai_summary[:3000])
    for analysis in report_data.analyses.values():
        doc.add_heading(analysis.title, 1)
        doc.add_paragraph(analysis.interpretation)
        if analysis.table is not None and not analysis.table.empty:
            tbl = doc.add_table(rows=min(len(analysis.table) + 1, 11), cols=len(analysis.table.columns))
            tbl.style = 'Table Grid'
            for i, col in enumerate(analysis.table.columns):
                tbl.rows[0].cells[i].text = str(col)
            for i, (_, row) in enumerate(analysis.table.head(10).iterrows()):
                for j, val in enumerate(row):
                    tbl.rows[i + 1].cells[j].text = str(val) if pd.notna(val) else ""
    doc.add_heading("References", 1)
    for ref in ["Cohen (1988) - Effect sizes", "RTI International (2016) - EGRA/EGMA", "UNESCO (2019) - GPI", "World Bank (2019) - Learning Poverty"]:
        doc.add_paragraph(f"• {ref}")
    if CREDITS_AVAILABLE:
        add_credits_to_word_report(doc, language=report_data.language)
    buf = BytesIO()
    doc.save(buf)
    buf.seek(0)
    result = buf.getvalue()
    # D3: Free memory after heavy document processing
    del doc
    gc.collect()
    return result

def export_to_excel(report_data: ReportData) -> bytes:
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine='openpyxl') as writer:
        pd.DataFrame({"Metric": ["Students", "Schools", "Generated"], "Value": [report_data.kpis.get("n_students"), report_data.kpis.get("n_schools"), report_data.generated_at.strftime('%Y-%m-%d')]}).to_excel(writer, sheet_name="Summary", index=False)
        for analysis in report_data.analyses.values():
            if analysis.table is not None and not analysis.table.empty:
                analysis.table.to_excel(writer, sheet_name=analysis.id[:31], index=False)
    buf.seek(0)
    result = buf.getvalue()
    # D3: Free memory after heavy spreadsheet processing
    gc.collect()
    return result

# ==============================================================================
# MAIN UI
# ==============================================================================

def show_master_report(df: pd.DataFrame, language: str = "en"):
    st.header(t(language, "title"))
    st.info(t(language, "census_note"))
    
    if st.session_state.get('master_report_complete'):
        _show_results(language)
        return
    
    st.markdown("---")
    st.subheader(t(language, "select_analyses"))
    col1, col2 = st.columns(2)
    with col1:
        a1 = st.checkbox(t(language, "analysis_1"), True, key="c1")
        a2 = st.checkbox(t(language, "analysis_2"), True, key="c2")
        a3 = st.checkbox(t(language, "analysis_3"), True, key="c3")
        a4 = st.checkbox(t(language, "analysis_4"), True, key="c4")
    with col2:
        a5 = st.checkbox(t(language, "analysis_5"), True, key="c5")
        a6 = st.checkbox(t(language, "analysis_6"), True, key="c6")
        a7 = st.checkbox(t(language, "analysis_7"), True, key="c7")
        a8 = st.checkbox(t(language, "analysis_8"), True, key="c8")
    selected = [a1, a2, a3, a4, a5, a6, a7, a8]
    
    st.markdown("---")
    col1, col2 = st.columns(2)
    with col1:
        include_ai = st.checkbox(t(language, "include_ai"), True)
    with col2:
        export_format = st.radio("", ["both", "word", "excel"], format_func=lambda x: t(language, f"format_{x}"), horizontal=True, label_visibility="collapsed")
    
    st.markdown("---")
    if st.button(t(language, "generate_btn"), type="primary", use_container_width=True):
        if not any(selected):
            st.error("Select at least one analysis")
            return
        _generate_report(df, language, selected, include_ai, export_format)

def _generate_report(df, language, selected, include_ai, export_format):
    progress = st.progress(0, text=t(language, "generating"))
    runner = CensusAnalysisRunner(df, language)
    methods = [runner.run_statistical, runner.run_zero_scores, runner.run_correlation, runner.run_reliability,
               runner.run_school, runner.run_gender, runner.run_international, runner.run_language]
    ids = ["statistical", "zero_scores", "correlation", "reliability", "school", "gender", "international", "language"]
    analyses = {}
    total = sum(selected) + 2
    for i, (sel, aid, method) in enumerate(zip(selected, ids, methods)):
        if sel:
            progress.progress(i / total)
            analyses[aid] = method()
    
    report_data = ReportData(title="EGRA/EGMA Census Report", generated_at=datetime.now(),
                            kpis={"n_students": len(df), "n_schools": runner.df[runner.school_col].nunique() if runner.school_col else "N/A"},
                            analyses=analyses, language=language)
    if include_ai:
        progress.progress((total - 2) / total, text="AI Summary...")
        report_data.ai_summary = generate_ai_summary(report_data)
    
    progress.progress((total - 1) / total, text="Exporting...")
    if export_format in ["word", "both"]:
        st.session_state['master_word'] = export_to_word(report_data)
    if export_format in ["excel", "both"]:
        st.session_state['master_excel'] = export_to_excel(report_data)
    st.session_state['master_report_data'] = report_data
    st.session_state['master_report_complete'] = True
    st.session_state['master_export_format'] = export_format
    progress.progress(1.0, text=t(language, "success"))

def _show_results(language):
    report_data = st.session_state.get('master_report_data')
    export_format = st.session_state.get('master_export_format', 'both')
    st.success(t(language, "success"))
    col1, col2, col3 = st.columns(3)
    col1.metric(t(language, "students"), report_data.kpis.get("n_students", "N/A"))
    col2.metric(t(language, "schools"), report_data.kpis.get("n_schools", "N/A"))
    col3.metric("Analyses", len(report_data.analyses))
    
    st.markdown("---")
    col1, col2 = st.columns(2)
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    with col1:
        if export_format in ["word", "both"] and 'master_word' in st.session_state:
            st.download_button(t(language, "download_word"), st.session_state['master_word'], f"Census_Report_{ts}.docx",
                              "application/vnd.openxmlformats-officedocument.wordprocessingml.document", use_container_width=True)
    with col2:
        if export_format in ["excel", "both"] and 'master_excel' in st.session_state:
            st.download_button(t(language, "download_excel"), st.session_state['master_excel'], f"Census_Report_{ts}.xlsx",
                              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", use_container_width=True)
    
    st.markdown("---")
    with st.expander(t(language, "preview"), expanded=True):
        if report_data.ai_summary:
            st.markdown("### Executive Summary")
            st.markdown(report_data.ai_summary[:2000])
        for analysis in report_data.analyses.values():
            with st.expander(analysis.title):
                st.info(analysis.interpretation)
                if analysis.table is not None and not analysis.table.empty:
                    st.dataframe(analysis.table.head(15), use_container_width=True)
    
    st.markdown("---")
    if st.button(t(language, "new_report"), use_container_width=True):
        for key in ['master_report_data', 'master_report_complete', 'master_word', 'master_excel', 'master_export_format']:
            st.session_state.pop(key, None)

show_synthesis_report = show_master_report
