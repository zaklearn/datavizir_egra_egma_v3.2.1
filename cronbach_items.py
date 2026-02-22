# ==================================================
# cronbach_items.py - Cronbach Alpha (Census Adapted)
# DataVizir v3.2.1 - FIXES: A2, A4, D2, D6
# ==================================================

import pandas as pd
import numpy as np
import re
import gc
import logging
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


# ============================================================
# CONFIGURATION DES TÂCHES
# ============================================================

TASK_ITEM_PATTERNS = {
    # EGRA
    "phoneme": {
        "pattern": r"^Phoneme\d+$",
        "display_name": "Phoneme Awareness",
        "category": "EGRA"
    },
    "reading_letters": {
        "pattern": r"^reading_letters_\d+$",
        "display_name": "Letter Reading",
        "category": "EGRA"
    },
    "sound_word": {
        "pattern": r"^sound_word\d+$",
        "display_name": "Sound Word",
        "category": "EGRA"
    },
    "word_identification": {
        "pattern": r"^word_identification_\d+$",
        "display_name": "Word Identification",
        "category": "EGRA"
    },
    "listening": {
        "pattern": r"^listening\d+$",
        "display_name": "Listening Comprehension",
        "category": "EGRA"
    },
    "orf": {
        "pattern": r"^orf_\d+$",
        "display_name": "Oral Reading Fluency",
        "category": "EGRA"
    },
    "comprehension": {
        "pattern": r"^reading_comprehension_?\d+$",
        "display_name": "Reading Comprehension",
        "category": "EGRA"
    },
    # EGMA
    "number_id": {
        "pattern": r"^nbrs_identification_\d+$",
        "display_name": "Number Identification",
        "category": "EGMA"
    },
    "discrimin": {
        "pattern": r"^discrimin\d+$",
        "display_name": "Number Discrimination",
        "category": "EGMA"
    },
    "missing_number": {
        "pattern": r"^missing_number_\d+$",
        "display_name": "Missing Number",
        "category": "EGMA"
    },
    "addition": {
        "pattern": r"^addition_operations_l1_\d+$",
        "display_name": "Addition",
        "category": "EGMA"
    },
    "subtraction": {
        "pattern": r"^substration_operations_\d+$",
        "display_name": "Subtraction",
        "category": "EGMA"
    },
    "problems": {
        "pattern": r"^probl\d+_task$",
        "display_name": "Word Problems",
        "category": "EGMA"
    }
}

MISSING_VALUE = -1


# ============================================================
# DATA CLASSES
# ============================================================

@dataclass
class ItemAnalysis:
    """Analyse d'un item individuel"""
    item_name: str
    item_total_corr: float
    alpha_if_deleted: Optional[float]
    flag: str  # '' or '⚠️'


@dataclass
class CronbachResult:
    """Résultat Cronbach pour une tâche"""
    task_id: str
    task_name: str
    category: str
    n_items: int
    n_valid: int
    alpha: Optional[float]
    sem: Optional[float]  # NEW: Standard Error of Measurement
    interpretation: str
    color: str
    items: List[str]
    item_analysis: List[ItemAnalysis] = field(default_factory=list)  # NEW


# ============================================================
# CORE FUNCTIONS - CENSUS ADAPTED (ddof=0)
# ============================================================

def cronbach_alpha_census(data: pd.DataFrame) -> Optional[float]:
    """
    Calcule Alpha de Cronbach pour données CENSUS.
    Utilise variance POPULATION (ddof=0).
    
    Formula: α = (k/(k-1)) * (1 - Σσᵢ²/σ²ᴛ)
    """
    try:
        items = data.dropna(axis=0)
        
        if items.shape[1] < 2 or items.shape[0] < 3:
            return None
        
        # Population variance (ddof=0) for census
        item_vars = items.var(axis=0, ddof=0)
        total_var = items.sum(axis=1).var(ddof=0)
        
        if total_var == 0:
            return None
        
        k = items.shape[1]
        alpha = (k / (k - 1)) * (1 - item_vars.sum() / total_var)
        
        return round(alpha, 3)
        
    except Exception as e:
        logger.error(f"Cronbach calculation error: {e}")
        return None


def calculate_sem(data: pd.DataFrame, alpha: float) -> Optional[float]:
    """
    Calculate Standard Error of Measurement.
    SEM = σ × √(1 - α)
    
    For CENSUS: This is the TRUE measurement error of the instrument.
    Lower SEM = more precise individual scores.
    """
    if alpha is None or alpha <= 0:
        return None
    
    try:
        items = data.dropna(axis=0)
        total_scores = items.sum(axis=1)
        sigma = total_scores.std(ddof=0)  # Population std
        sem = sigma * np.sqrt(1 - alpha)
        return round(sem, 3)
    except Exception:
        return None


def calculate_item_total_correlation(data: pd.DataFrame) -> List[Dict]:
    """
    Corrected item-total correlation.
    Correlation of each item with total EXCLUDING that item.
    
    Items with r < 0.3 are flagged as weak contributors.
    """
    results = []
    items = data.dropna(axis=0)
    item_names = items.columns.tolist()
    
    for item in item_names:
        try:
            other_items = [i for i in item_names if i != item]
            if not other_items:
                continue
            
            total_without = items[other_items].sum(axis=1)
            corr = items[item].corr(total_without)
            
            results.append({
                'item': item,
                'r_item_total': round(corr, 3) if pd.notna(corr) else None,
                'flag': '⚠️' if corr and corr < 0.3 else ''
            })
        except Exception:
            continue
    
    return results


def calculate_alpha_if_deleted(data: pd.DataFrame, current_alpha: float) -> List[Dict]:
    """
    Calculate alpha if each item is deleted.
    Identifies items that REDUCE reliability.
    
    If alpha_if_deleted > current_alpha: item may be problematic.
    """
    results = []
    items = data.dropna(axis=0)
    item_names = items.columns.tolist()
    
    if len(item_names) < 3:
        return results
    
    for item in item_names:
        try:
            remaining = [i for i in item_names if i != item]
            if len(remaining) < 2:
                continue
            
            new_alpha = cronbach_alpha_census(items[remaining])
            
            if new_alpha is not None and current_alpha is not None:
                change = round(new_alpha - current_alpha, 3)
                recommendation = '🗑️' if change > 0.02 else ''
            else:
                change = None
                recommendation = ''
            
            results.append({
                'item': item,
                'alpha_if_deleted': new_alpha,
                'change': change,
                'recommendation': recommendation
            })
        except Exception:
            continue
    
    return results


def interpret_alpha(alpha: Optional[float]) -> Tuple[str, str]:
    """
    Interpret alpha value (George & Mallery, 2003).
    Returns (interpretation, color).
    """
    if alpha is None:
        return ("Insufficient data", "#CCCCCC")
    elif alpha >= 0.9:
        return ("Excellent", "#1E8449")
    elif alpha >= 0.8:
        return ("Good", "#58D68D")
    elif alpha >= 0.7:
        return ("Acceptable", "#F4D03F")
    elif alpha >= 0.6:
        return ("Questionable", "#F39C12")
    elif alpha >= 0.5:
        return ("Poor", "#E74C3C")
    else:
        return ("Unacceptable", "#922B21")


def find_task_items(df: pd.DataFrame, pattern: str) -> List[str]:
    """Find item columns matching pattern."""
    try:
        regex = re.compile(pattern, re.IGNORECASE)
        return sorted([c for c in df.columns if regex.match(c)])
    except Exception as e:
        logger.error(f"Pattern matching error: {e}")
        return []


def detect_available_tasks(df: pd.DataFrame) -> Dict[str, List[str]]:
    """Detect all tasks with available items."""
    available = {}
    for task_id, config in TASK_ITEM_PATTERNS.items():
        items = find_task_items(df, config["pattern"])
        if len(items) >= 2:
            available[task_id] = items
    return available


# ============================================================
# MAIN CALCULATION
# ============================================================

def calculate_cronbach_by_task(df_raw: pd.DataFrame, 
                                include_item_analysis: bool = True) -> List[CronbachResult]:
    """
    Calculate Cronbach Alpha per task on items.
    Census-adapted with SEM and item analysis.
    
    Args:
        df_raw: DataFrame with individual item columns
        include_item_analysis: Include item-total and alpha-if-deleted
        
    Returns:
        List of CronbachResult per task
    """
    results = []
    
    if df_raw is None or df_raw.empty:
        logger.warning("Empty dataframe for Cronbach calculation")
        return results
    
    for task_id, config in TASK_ITEM_PATTERNS.items():
        try:
            items = find_task_items(df_raw, config["pattern"])
            
            if len(items) < 2:
                continue
            
            # Prepare data - FIX A4: Force numeric conversion
            df_items = df_raw[items].copy()
            # Convert ALL values to numeric, coerce errors (SKIPPED, etc.) to NaN
            df_items = df_items.apply(pd.to_numeric, errors='coerce')
            df_items = df_items.replace(MISSING_VALUE, np.nan)
            
            # Calculate alpha (census)
            alpha = cronbach_alpha_census(df_items)
            interpretation, color = interpret_alpha(alpha)
            
            # Calculate SEM
            sem = calculate_sem(df_items, alpha) if alpha else None
            
            # Valid cases
            n_valid = int(df_items.dropna().shape[0])
            
            # Item analysis (optional)
            item_analysis_list = []
            if include_item_analysis and alpha is not None:
                item_total = calculate_item_total_correlation(df_items)
                alpha_deleted = calculate_alpha_if_deleted(df_items, alpha)
                
                # Merge into ItemAnalysis objects
                for it in item_total:
                    ad = next((x for x in alpha_deleted if x['item'] == it['item']), {})
                    item_analysis_list.append(ItemAnalysis(
                        item_name=it['item'],
                        item_total_corr=it['r_item_total'],
                        alpha_if_deleted=ad.get('alpha_if_deleted'),
                        flag=it['flag'] or ad.get('recommendation', '')
                    ))
            
            results.append(CronbachResult(
                task_id=task_id,
                task_name=config["display_name"],
                category=config["category"],
                n_items=len(items),
                n_valid=n_valid,
                alpha=alpha,
                sem=sem,
                interpretation=interpretation,
                color=color,
                items=items,
                item_analysis=item_analysis_list
            ))
            
        except Exception as e:
            logger.error(f"Error processing task {task_id}: {e}")
            continue
    
    results.sort(key=lambda x: (x.category, x.task_name))
    # D3: Free memory after heavy item-level analysis
    gc.collect()
    return results


def get_cronbach_summary(results: List[CronbachResult]) -> Dict:
    """Generate summary statistics."""
    if not results:
        return {
            "n_tasks": 0,
            "mean_alpha": None,
            "min_alpha": None,
            "max_alpha": None,
            "mean_sem": None,
            "excellent_count": 0,
            "acceptable_count": 0,
            "poor_count": 0
        }
    
    alphas = [r.alpha for r in results if r.alpha is not None]
    sems = [r.sem for r in results if r.sem is not None]
    
    return {
        "n_tasks": len(results),
        "mean_alpha": round(np.mean(alphas), 3) if alphas else None,
        "min_alpha": min(alphas) if alphas else None,
        "max_alpha": max(alphas) if alphas else None,
        "mean_sem": round(np.mean(sems), 3) if sems else None,
        "excellent_count": len([a for a in alphas if a >= 0.8]),
        "acceptable_count": len([a for a in alphas if 0.7 <= a < 0.8]),
        "poor_count": len([a for a in alphas if a < 0.7])
    }


def results_to_dataframe(results: List[CronbachResult]) -> pd.DataFrame:
    """Convert results to DataFrame."""
    if not results:
        return pd.DataFrame()
    
    data = []
    for r in results:
        data.append({
            "Task": r.task_name,
            "Category": r.category,
            "N Items": r.n_items,
            "N Valid": r.n_valid,
            # FIX A2: Use np.nan instead of "N/A" to avoid PyArrow errors
            "Alpha": r.alpha if r.alpha is not None else np.nan,
            "SEM": r.sem if r.sem is not None else np.nan,
            "Interpretation": r.interpretation
        })
    
    return pd.DataFrame(data)


def item_analysis_to_dataframe(result: CronbachResult) -> pd.DataFrame:
    """Convert item analysis to DataFrame."""
    if not result.item_analysis:
        return pd.DataFrame()
    
    data = []
    for ia in result.item_analysis:
        data.append({
            "Item": ia.item_name,
            "Item-Total r": ia.item_total_corr,
            "α if Deleted": ia.alpha_if_deleted,
            "Flag": ia.flag
        })
    
    return pd.DataFrame(data)


# ============================================================
# FIX D6: EVALUATION TYPE DETECTION
# ============================================================

def detect_evaluation_type(df):
    """Detecte le type d'evaluation present dans les donnees."""
    import pandas as pd
    
    egra_tasks = []
    egma_tasks = []
    
    for task_id, config in TASK_ITEM_PATTERNS.items():
        items = find_task_items(df, config['pattern'])
        if len(items) >= 2:
            if config['category'] == 'EGRA':
                egra_tasks.append(task_id)
            else:
                egma_tasks.append(task_id)
    
    has_egra = len(egra_tasks) > 0
    has_egma = len(egma_tasks) > 0
    
    if has_egra and has_egma:
        eval_type = 'EGRA_EGMA'
        label_en = 'EGRA/EGMA Combined'
    elif has_egra:
        eval_type = 'EGRA'
        label_en = 'EGRA (Reading)'
    elif has_egma:
        eval_type = 'EGMA'
        label_en = 'EGMA (Mathematics)'
    else:
        eval_type = 'UNKNOWN'
        label_en = 'Unknown Assessment'
    
    return {
        'type': eval_type,
        'label_en': label_en,
        'egra_tasks': egra_tasks,
        'egma_tasks': egma_tasks,
        'has_egra': has_egra,
        'has_egma': has_egma,
        'n_egra_tasks': len(egra_tasks),
        'n_egma_tasks': len(egma_tasks)
    }


# FIX D2: JSON EXPORT
def save_cronbach_json(results, filepath=None):
    """Save Cronbach results to JSON."""
    import json
    data = {'tasks': [], 'summary': get_cronbach_summary(results)}
    for r in results:
        data['tasks'].append({
            'task_id': r.task_id, 'task_name': r.task_name,
            'alpha': r.alpha, 'sem': r.sem
        })
    if filepath:
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
    return data
