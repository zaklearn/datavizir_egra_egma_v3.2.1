# ==================================================
# core/export_manager.py - Unified Export Manager
# Centralized Word/Excel/PDF export for all analyses
# ==================================================

import streamlit as st
import pandas as pd
import gc
from io import BytesIO
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import tempfile
import os

# Document libraries
from docx import Document
from docx.shared import Inches, Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
import plotly.graph_objects as go

# Config
from config.base import load_translations

# Credits
try:
    from credits import add_credits_to_word_report
    CREDITS_AVAILABLE = True
except ImportError:
    CREDITS_AVAILABLE = False


# ==================== DATA STRUCTURES ====================

@dataclass
class ExportSection:
    """Section d'un rapport export"""
    title: str
    content_type: str  # "text", "table", "chart", "metrics"
    data: Any
    level: int = 2  # Niveau de heading (1, 2, 3)
    
@dataclass
class ExportContent:
    """Contenu complet pour export"""
    title: str
    subtitle: Optional[str] = None
    sections: List[ExportSection] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    interpretation: Optional[str] = None
    language: str = "en"


# ==================== WORD EXPORT ====================

class WordExporter:
    """Générateur de rapports Word standardisé"""
    
    def __init__(self, language: str = "en"):
        self.language = language
        self.t = load_translations(language)
        self.doc = Document()
        self._setup_styles()
    
    def _setup_styles(self):
        """Configure les styles du document"""
        # Style par défaut
        style = self.doc.styles['Normal']
        style.font.name = 'Calibri'
        style.font.size = Pt(11)
    
    def add_title(self, text: str, level: int = 1):
        """Ajoute un titre"""
        heading = self.doc.add_heading(text, level=level)
        if level == 1:
            heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    def add_paragraph(self, text: str, bold: bool = False, italic: bool = False):
        """Ajoute un paragraphe"""
        para = self.doc.add_paragraph()
        run = para.add_run(text)
        run.bold = bold
        run.italic = italic
    
    def add_table(self, df: pd.DataFrame, title: Optional[str] = None):
        """Ajoute un tableau depuis un DataFrame"""
        if title:
            self.doc.add_heading(title, level=3)
        
        # Créer le tableau
        table = self.doc.add_table(
            rows=len(df) + 1,
            cols=len(df.columns) + (1 if df.index.name or True else 0)
        )
        table.style = 'Table Grid'
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        
        # En-têtes
        header_cells = table.rows[0].cells
        header_cells[0].text = df.index.name or ""
        for j, col in enumerate(df.columns):
            col_name = self.t.get("columns_of_interest", {}).get(col, col)
            header_cells[j + 1].text = str(col_name)
        
        # Données
        for i, (idx, row) in enumerate(df.iterrows()):
            row_cells = table.rows[i + 1].cells
            row_cells[0].text = str(idx)
            for j, val in enumerate(row):
                if isinstance(val, float):
                    row_cells[j + 1].text = f"{val:.2f}"
                else:
                    row_cells[j + 1].text = str(val)
        
        self.doc.add_paragraph()  # Espacement
    
    def add_chart(self, fig: go.Figure, title: Optional[str] = None, width: float = 6):
        """Ajoute un graphique Plotly"""
        if title:
            self.doc.add_heading(title, level=3)
        
        # Sauvegarder en image temporaire
        with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
            fig.write_image(tmp.name, width=1000, height=600)
            self.doc.add_picture(tmp.name, width=Inches(width))
            os.unlink(tmp.name)
        
        self.doc.add_paragraph()
    
    def add_metrics(self, metrics: Dict[str, Any], title: Optional[str] = None):
        """Ajoute des métriques clés"""
        if title:
            self.doc.add_heading(title, level=3)
        
        # Format en tableau 2 colonnes
        table = self.doc.add_table(rows=len(metrics), cols=2)
        table.style = 'Table Grid'
        
        for i, (key, value) in enumerate(metrics.items()):
            row = table.rows[i].cells
            row[0].text = key.replace("_", " ").title()
            if isinstance(value, float):
                row[1].text = f"{value:.2f}"
            else:
                row[1].text = str(value)
        
        self.doc.add_paragraph()
    
    def add_interpretation(self, text: str, title: Optional[str] = None):
        """Ajoute une section d'interprétation"""
        if title:
            self.doc.add_heading(title, level=2)
        
        # Découper en paragraphes
        for para in text.split('\n\n'):
            if para.strip():
                self.doc.add_paragraph(para.strip())
    
    def add_section_break(self):
        """Ajoute un saut de section"""
        self.doc.add_page_break()
    
    def add_credits(self):
        """Ajoute les crédits"""
        if CREDITS_AVAILABLE:
            add_credits_to_word_report(self.doc, language=self.language)
    
    def build(self, content: ExportContent) -> bytes:
        """
        Construit le document Word complet.
        
        Args:
            content: ExportContent avec toutes les sections
            
        Returns:
            bytes du document Word
        """
        # Titre principal
        self.add_title(content.title, level=1)
        
        if content.subtitle:
            self.add_paragraph(content.subtitle, italic=True)
        
        # Métadonnées
        if content.metadata:
            meta_text = " | ".join([f"{k}: {v}" for k, v in content.metadata.items()])
            self.add_paragraph(meta_text, italic=True)
        
        self.doc.add_paragraph()
        
        # Sections
        for section in content.sections:
            self.add_title(section.title, level=section.level)
            
            if section.content_type == "text":
                self.add_paragraph(section.data)
            elif section.content_type == "table":
                self.add_table(section.data)
            elif section.content_type == "chart":
                self.add_chart(section.data)
            elif section.content_type == "metrics":
                self.add_metrics(section.data)
        
        # Interprétation
        if content.interpretation:
            self.add_title(self.t.get("interpretation", "Interpretation"), level=2)
            self.add_interpretation(content.interpretation)
        
        # Crédits
        self.add_credits()
        
        # Exporter
        buffer = BytesIO()
        self.doc.save(buffer)
        buffer.seek(0)
        result = buffer.getvalue()
        # D3: Free memory after heavy document processing
        gc.collect()
        return result


# ==================== EXCEL EXPORT ====================

class ExcelExporter:
    """Générateur de rapports Excel standardisé"""
    
    def __init__(self, language: str = "en"):
        self.language = language
        self.t = load_translations(language)
        self.sheets: Dict[str, pd.DataFrame] = {}
    
    def add_sheet(self, name: str, df: pd.DataFrame):
        """Ajoute une feuille"""
        # Nettoyer le nom (max 31 caractères, pas de caractères spéciaux)
        clean_name = name[:31].replace("/", "-").replace("\\", "-")
        self.sheets[clean_name] = df
    
    def add_summary_sheet(self, 
                          title: str,
                          metrics: Dict[str, Any],
                          metadata: Optional[Dict[str, Any]] = None):
        """Ajoute une feuille de résumé"""
        data = []
        
        # Métadonnées
        if metadata:
            data.append(["=== METADATA ===", ""])
            for key, value in metadata.items():
                data.append([key, str(value)])
            data.append(["", ""])
        
        # Métriques
        data.append(["=== KEY METRICS ===", ""])
        for key, value in metrics.items():
            display_key = key.replace("_", " ").title()
            if isinstance(value, float):
                data.append([display_key, f"{value:.2f}"])
            else:
                data.append([display_key, str(value)])
        
        df = pd.DataFrame(data, columns=["Item", "Value"])
        self.add_sheet(title, df)
    
    def build(self, content: Optional[ExportContent] = None) -> bytes:
        """
        Construit le fichier Excel.
        
        Returns:
            bytes du fichier Excel
        """
        buffer = BytesIO()
        
        with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
            for sheet_name, df in self.sheets.items():
                df.to_excel(writer, sheet_name=sheet_name, index=True)
        
        buffer.seek(0)
        result = buffer.getvalue()
        # D3: Free memory after spreadsheet processing
        gc.collect()
        return result


# ==================== UNIFIED EXPORT MANAGER ====================

class ExportManager:
    """
    Gestionnaire d'export unifié.
    Point d'entrée unique pour tous les exports.
    """
    
    def __init__(self, language: str = "en"):
        self.language = language
        self.t = load_translations(language)
    
    def export_to_word(self, content: ExportContent) -> bytes:
        """Export vers Word"""
        exporter = WordExporter(self.language)
        return exporter.build(content)
    
    def export_to_excel(self, 
                        sheets: Dict[str, pd.DataFrame],
                        summary: Optional[Dict[str, Any]] = None) -> bytes:
        """Export vers Excel"""
        exporter = ExcelExporter(self.language)
        
        # Ajouter résumé si fourni
        if summary:
            exporter.add_summary_sheet("Summary", summary)
        
        # Ajouter toutes les feuilles
        for name, df in sheets.items():
            exporter.add_sheet(name, df)
        
        return exporter.build()
    
    def export_analysis(self,
                        analysis_name: str,
                        title: str,
                        table: Optional[pd.DataFrame] = None,
                        chart: Optional[go.Figure] = None,
                        metrics: Optional[Dict[str, Any]] = None,
                        interpretation: Optional[str] = None,
                        format: str = "both") -> Dict[str, bytes]:
        """
        Export complet d'une analyse.
        
        Args:
            analysis_name: Identifiant de l'analyse
            title: Titre du rapport
            table: Tableau principal
            chart: Graphique
            metrics: Métriques clés
            interpretation: Texte d'interprétation
            format: "word", "excel", ou "both"
            
        Returns:
            Dict avec les fichiers générés {"word": bytes, "excel": bytes}
        """
        result = {}
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        
        # Construire le contenu
        content = ExportContent(
            title=title,
            subtitle=f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            language=self.language,
            interpretation=interpretation,
            metadata={
                "Analysis": analysis_name,
                "Date": datetime.now().strftime("%Y-%m-%d"),
                "Language": self.language
            }
        )
        
        # Ajouter les sections
        if metrics:
            content.sections.append(ExportSection(
                title=self.t.get("key_metrics", "Key Metrics"),
                content_type="metrics",
                data=metrics,
                level=2
            ))
        
        if table is not None:
            content.sections.append(ExportSection(
                title=self.t.get("data_table", "Data Table"),
                content_type="table",
                data=table,
                level=2
            ))
        
        if chart is not None:
            content.sections.append(ExportSection(
                title=self.t.get("visualization", "Visualization"),
                content_type="chart",
                data=chart,
                level=2
            ))
        
        # Générer Word
        if format in ("word", "both"):
            result["word"] = self.export_to_word(content)
        
        # Générer Excel
        if format in ("excel", "both") and table is not None:
            sheets = {analysis_name: table}
            if metrics:
                sheets["Summary"] = pd.DataFrame([metrics])
            result["excel"] = self.export_to_excel(sheets, metrics)
        
        return result


# ==================== CONVENIENCE FUNCTIONS ====================

def quick_word_export(
    title: str,
    df: pd.DataFrame,
    language: str = "en",
    interpretation: Optional[str] = None
) -> bytes:
    """Export rapide vers Word"""
    manager = ExportManager(language)
    return manager.export_analysis(
        analysis_name="export",
        title=title,
        table=df,
        interpretation=interpretation,
        format="word"
    ).get("word", b"")


def quick_excel_export(
    sheets: Dict[str, pd.DataFrame],
    language: str = "en"
) -> bytes:
    """Export rapide vers Excel"""
    manager = ExportManager(language)
    return manager.export_to_excel(sheets)


# ==================== STREAMLIT INTEGRATION ====================

def render_export_section(
    analysis_name: str,
    title: str,
    df: Optional[pd.DataFrame] = None,
    chart: Optional[go.Figure] = None,
    metrics: Optional[Dict[str, Any]] = None,
    interpretation: Optional[str] = None,
    language: str = "en"
):
    """
    Affiche une section d'export complète dans Streamlit.
    Uniformise l'apparence et le comportement des exports.
    """
    from core.ui_kit import ExportBar, ExportConfig
    
    manager = ExportManager(language)
    
    # Préparer les données
    csv_data = df.to_csv(index=True).encode('utf-8-sig') if df is not None else None
    
    # Export bar
    config = ExportConfig(
        enable_excel=df is not None,
        enable_word=True,
        enable_pdf=False,
        enable_csv=df is not None,
        show_ai_option=False
    )
    
    bar = ExportBar(analysis_name, language, config)
    
    # Générer les exports à la demande
    word_data = None
    excel_data = None
    
    # State keys
    word_key = f"export_word_{analysis_name}"
    excel_key = f"export_excel_{analysis_name}"
    
    # Check if already generated
    if word_key in st.session_state:
        word_data = st.session_state[word_key]
    if excel_key in st.session_state:
        excel_data = st.session_state[excel_key]
    
    def generate_word():
        exports = manager.export_analysis(
            analysis_name, title, df, chart, metrics, interpretation, "word"
        )
        st.session_state[word_key] = exports.get("word")
    
    def generate_excel():
        if df is not None:
            exports = manager.export_analysis(
                analysis_name, title, df, None, metrics, None, "excel"
            )
            st.session_state[excel_key] = exports.get("excel")
    
    bar.render(
        on_word=generate_word if not word_data else None,
        on_excel=generate_excel if not excel_data and df is not None else None,
        word_data=word_data,
        excel_data=excel_data,
        csv_data=csv_data
    )
