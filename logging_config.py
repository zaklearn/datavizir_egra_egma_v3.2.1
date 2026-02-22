# ==================================================
# logging_config.py - Extended Logging for DataVizir v3.2.1
# FIX D4: Comprehensive logging with file and console handlers
# ==================================================

import logging
import os
from datetime import datetime
from typing import Optional


def setup_logging(log_level: str = "DEBUG") -> str:
    """
    Configure extended logging.
    Returns the log file path.
    """
    log_dir = "logs"
    os.makedirs(log_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = f"{log_dir}/datavizir_{timestamp}.log"
    
    # Format detaille
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
    )
    
    # File handler - DEBUG level (tout capturer)
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    
    # Console handler - INFO level
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    
    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    
    # Remove existing handlers
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)
    
    # Module-specific loggers
    for module in ['analyse1', 'analyse2', 'analyse5', 'analyse6', 'analyse7',
                   'analyse10', 'analyse12', 'analyse13', 'cronbach_items',
                   'master_report_main', 'export_manager', 'cross_ai_service',
                   'data_manager', 'ui_kit', 'app']:
        logger = logging.getLogger(module)
        logger.setLevel(logging.DEBUG)
    
    # Log startup
    root_logger.info(f"DataVizir v3.2.1 logging initialized: {log_file}")
    
    return log_file


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance for a module."""
    return logging.getLogger(name)


class LogContext:
    """Context manager for operation logging."""
    
    def __init__(self, logger: logging.Logger, operation: str):
        self.logger = logger
        self.operation = operation
        self.start_time = None
    
    def __enter__(self):
        self.start_time = datetime.now()
        self.logger.info(f"Starting: {self.operation}")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        duration = (datetime.now() - self.start_time).total_seconds()
        if exc_type:
            self.logger.error(f"Failed: {self.operation} ({duration:.2f}s) - {exc_type.__name__}: {exc_val}")
        else:
            self.logger.info(f"Completed: {self.operation} ({duration:.2f}s)")
        return False


def log_dataframe_info(logger: logging.Logger, df, name: str = "DataFrame"):
    """Log DataFrame summary information."""
    logger.debug(f"{name}: shape={df.shape}, columns={list(df.columns)[:10]}...")
    logger.debug(f"{name} dtypes: {dict(df.dtypes)}")
    logger.debug(f"{name} memory: {df.memory_usage(deep=True).sum() / 1024:.1f} KB")


def log_analysis_start(logger: logging.Logger, analysis_name: str, n_rows: int, n_vars: int):
    """Log analysis start with context."""
    logger.info(f"Analysis [{analysis_name}] started: {n_rows} rows, {n_vars} variables")


def log_analysis_end(logger: logging.Logger, analysis_name: str, success: bool = True, error: Optional[str] = None):
    """Log analysis completion."""
    if success:
        logger.info(f"Analysis [{analysis_name}] completed successfully")
    else:
        logger.error(f"Analysis [{analysis_name}] failed: {error}")


def log_export(logger: logging.Logger, export_type: str, filename: str, size_bytes: int):
    """Log export operation."""
    logger.info(f"Export [{export_type}]: {filename} ({size_bytes / 1024:.1f} KB)")
