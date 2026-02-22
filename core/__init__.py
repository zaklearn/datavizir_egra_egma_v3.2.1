# ==================================================
# core/__init__.py - DataVizir Core Module
# Unified UI, AI, and Export services
# ==================================================

from core.base_analysis import (
    AnalysisOutput,
    BaseAnalysis,
    AnalysisRegistry,
    show_analysis
)

from core.ui_kit import (
    ExportFormat,
    LayoutMode,
    ICONS,
    ExportBar,
    ExportConfig,
    VariableSelector,
    VariableSelectorConfig,
    AnalysisHeader,
    ResultsContainer,
    ProgressIndicator,
    get_ui_label,
    show_success,
    show_warning,
    show_error,
    show_info,
    render_divider,
    quick_export_bar,
    quick_variable_selector,
    inject_custom_css
)

from core.cross_ai_service import (
    PromptTemplate,
    AIResponse,
    CrossAIService,
    get_cross_ai_service,
    render_ai_interpretation_section
)

from core.export_manager import (
    ExportSection,
    ExportContent,
    WordExporter,
    ExcelExporter,
    ExportManager,
    quick_word_export,
    quick_excel_export,
    render_export_section
)

from core.data_service import (
    AssessmentType,
    DataProfile,
    FilteredData,
    DataService,
    get_data_service,
    render_data_profile,
    render_filter_summary,
    EGRA_COLUMNS,
    EGMA_COLUMNS,
    MISSING_VALUES
)

__all__ = [
    "AnalysisOutput", "BaseAnalysis", "AnalysisRegistry", "show_analysis",
    "ExportFormat", "LayoutMode", "ICONS", "ExportBar", "ExportConfig",
    "VariableSelector", "VariableSelectorConfig", "AnalysisHeader",
    "ResultsContainer", "ProgressIndicator", "get_ui_label",
    "show_success", "show_warning", "show_error", "show_info",
    "render_divider", "quick_export_bar", "quick_variable_selector",
    "inject_custom_css", "PromptTemplate", "AIResponse", "CrossAIService",
    "get_cross_ai_service", "render_ai_interpretation_section",
    "ExportSection", "ExportContent", "WordExporter", "ExcelExporter",
    "ExportManager", "quick_word_export", "quick_excel_export",
    "render_export_section",
    "AssessmentType", "DataProfile", "FilteredData", "DataService",
    "get_data_service", "render_data_profile", "render_filter_summary",
    "EGRA_COLUMNS", "EGMA_COLUMNS", "MISSING_VALUES"
]
