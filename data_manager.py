# ==================================================
# data_manager.py - ADDON 3: Data Persistence Layer
# JSON storage, cache offload, confidentiality controls
# ==================================================

import os
import json
import uuid
import hashlib
import streamlit as st
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict
import shutil

# Config
from config import translations


# ==================== CONFIGURATION ====================

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

# Fichier d'index des sessions
INDEX_FILE = DATA_DIR / "sessions_index.json"

# Durée d'expiration par défaut (heures)
DEFAULT_EXPIRY_HOURS = 24


# ==================== DATA STRUCTURES ====================

@dataclass
class SessionMetadata:
    """Métadonnées d'une session sauvegardée"""
    session_id: str
    created_at: str
    updated_at: str
    filename: str
    rows_count: int
    columns_count: int
    file_hash: str
    expiry_hours: int = DEFAULT_EXPIRY_HOURS
    description: str = ""
    
    def is_expired(self) -> bool:
        """Vérifie si la session a expiré"""
        updated = datetime.fromisoformat(self.updated_at)
        expiry = updated + timedelta(hours=self.expiry_hours)
        return datetime.now() > expiry
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> "SessionMetadata":
        return cls(**data)


# ==================== DATA MANAGER ====================

class DataManager:
    """
    Gestionnaire de persistance des données.
    - Sauvegarde/chargement JSON
    - Gestion du cache session_state
    - Contrôles de confidentialité
    """
    
    def __init__(self):
        self.data_dir = DATA_DIR
        self.index_file = INDEX_FILE
        self._ensure_data_dir()
        self._load_index()
    
    def _ensure_data_dir(self):
        """Crée le répertoire data si nécessaire"""
        self.data_dir.mkdir(exist_ok=True)
        
        # Créer .gitignore pour exclure les données
        gitignore = self.data_dir / ".gitignore"
        if not gitignore.exists():
            gitignore.write_text("# Exclude all data files\n*.json\n!sessions_index.json\n")
    
    def _load_index(self):
        """Charge l'index des sessions"""
        if self.index_file.exists():
            try:
                with open(self.index_file, 'r') as f:
                    data = json.load(f)
                    self._sessions = {
                        k: SessionMetadata.from_dict(v) 
                        for k, v in data.items()
                    }
            except Exception:
                self._sessions = {}
        else:
            self._sessions = {}
    
    def _save_index(self):
        """Sauvegarde l'index des sessions"""
        data = {k: v.to_dict() for k, v in self._sessions.items()}
        with open(self.index_file, 'w') as f:
            json.dump(data, f, indent=2)
    
    def _compute_hash(self, df: pd.DataFrame) -> str:
        """Calcule un hash du DataFrame pour détection de changements"""
        return hashlib.md5(
            pd.util.hash_pandas_object(df).values.tobytes()
        ).hexdigest()[:12]
    
    def _generate_session_id(self) -> str:
        """Génère un ID de session unique"""
        return f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    
    # ==================== SAVE/LOAD ====================
    
    def save_session(self, df: pd.DataFrame, 
                     description: str = "",
                     expiry_hours: int = DEFAULT_EXPIRY_HOURS,
                     session_id: Optional[str] = None) -> str:
        """
        Sauvegarde un DataFrame en JSON.
        Retourne le session_id.
        """
        if session_id is None:
            session_id = self._generate_session_id()
        
        filename = f"{session_id}.json"
        filepath = self.data_dir / filename
        
        # Convertir DataFrame en JSON
        data = {
            "data": df.to_dict(orient="records"),
            "columns": list(df.columns),
            "dtypes": {k: str(v) for k, v in df.dtypes.items()}
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, default=str)
        
        # Mettre à jour les métadonnées
        now = datetime.now().isoformat()
        metadata = SessionMetadata(
            session_id=session_id,
            created_at=self._sessions.get(session_id, SessionMetadata(
                session_id="", created_at=now, updated_at="", 
                filename="", rows_count=0, columns_count=0, file_hash=""
            )).created_at or now,
            updated_at=now,
            filename=filename,
            rows_count=len(df),
            columns_count=len(df.columns),
            file_hash=self._compute_hash(df),
            expiry_hours=expiry_hours,
            description=description
        )
        
        self._sessions[session_id] = metadata
        self._save_index()
        
        return session_id
    
    def load_session(self, session_id: str) -> Optional[pd.DataFrame]:
        """Charge un DataFrame depuis JSON"""
        if session_id not in self._sessions:
            return None
        
        metadata = self._sessions[session_id]
        filepath = self.data_dir / metadata.filename
        
        if not filepath.exists():
            # Fichier manquant, nettoyer l'index
            del self._sessions[session_id]
            self._save_index()
            return None
        
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            df = pd.DataFrame(data["data"])
            
            # Restaurer les types
            for col, dtype in data.get("dtypes", {}).items():
                if col in df.columns:
                    try:
                        if "int" in dtype:
                            df[col] = pd.to_numeric(df[col], errors='coerce')
                        elif "float" in dtype:
                            df[col] = pd.to_numeric(df[col], errors='coerce')
                    except Exception:
                        pass
            
            # Mettre à jour updated_at
            metadata.updated_at = datetime.now().isoformat()
            self._save_index()
            
            return df
            
        except Exception as e:
            st.error(f"Error loading session: {e}")
            return None
    
    # ==================== SESSION MANAGEMENT ====================
    
    def list_sessions(self, include_expired: bool = False) -> List[SessionMetadata]:
        """Liste les sessions disponibles"""
        sessions = list(self._sessions.values())
        
        if not include_expired:
            sessions = [s for s in sessions if not s.is_expired()]
        
        # Trier par date de mise à jour (plus récent en premier)
        sessions.sort(key=lambda s: s.updated_at, reverse=True)
        
        return sessions
    
    def get_session_metadata(self, session_id: str) -> Optional[SessionMetadata]:
        """Récupère les métadonnées d'une session"""
        return self._sessions.get(session_id)
    
    def delete_session(self, session_id: str) -> bool:
        """Supprime une session spécifique"""
        if session_id not in self._sessions:
            return False
        
        metadata = self._sessions[session_id]
        filepath = self.data_dir / metadata.filename
        
        # Supprimer le fichier
        if filepath.exists():
            filepath.unlink()
        
        # Supprimer de l'index
        del self._sessions[session_id]
        self._save_index()
        
        return True
    
    def delete_all_sessions(self) -> int:
        """Supprime toutes les sessions. Retourne le nombre supprimé."""
        count = 0
        for session_id in list(self._sessions.keys()):
            if self.delete_session(session_id):
                count += 1
        return count
    
    def cleanup_expired(self) -> int:
        """Supprime les sessions expirées. Retourne le nombre supprimé."""
        count = 0
        for session_id, metadata in list(self._sessions.items()):
            if metadata.is_expired():
                if self.delete_session(session_id):
                    count += 1
        return count
    
    # ==================== CACHE MANAGEMENT ====================
    
    def save_to_cache(self, key: str, value: Any):
        """Sauvegarde une valeur dans session_state"""
        st.session_state[key] = value
    
    def load_from_cache(self, key: str, default: Any = None) -> Any:
        """Charge une valeur depuis session_state"""
        return st.session_state.get(key, default)
    
    def clear_cache(self, keys: Optional[List[str]] = None):
        """
        Vide le cache session_state.
        Si keys est None, vide tout sauf les clés système.
        """
        system_keys = {'language', 'ai_config'}
        
        if keys is None:
            keys_to_delete = [k for k in st.session_state.keys() if k not in system_keys]
        else:
            keys_to_delete = keys
        
        for key in keys_to_delete:
            if key in st.session_state:
                del st.session_state[key]
    
    def offload_to_json(self, df: pd.DataFrame, cache_key: str = "current_data") -> str:
        """
        Décharge un DataFrame du cache vers JSON.
        Garde uniquement une référence en session_state.
        """
        session_id = self.save_session(df)
        
        # Remplacer le DataFrame par une référence
        st.session_state[cache_key] = {"type": "reference", "session_id": session_id}
        
        return session_id
    
    def load_from_reference(self, cache_key: str = "current_data") -> Optional[pd.DataFrame]:
        """
        Charge un DataFrame depuis une référence JSON.
        """
        ref = st.session_state.get(cache_key)
        
        if ref is None:
            return None
        
        if isinstance(ref, pd.DataFrame):
            return ref
        
        if isinstance(ref, dict) and ref.get("type") == "reference":
            return self.load_session(ref["session_id"])
        
        return None
    
    # ==================== STORAGE INFO ====================
    
    def get_storage_info(self) -> Dict[str, Any]:
        """Retourne les informations de stockage"""
        total_size = 0
        file_count = 0
        
        for f in self.data_dir.glob("*.json"):
            if f.name != "sessions_index.json":
                total_size += f.stat().st_size
                file_count += 1
        
        return {
            "total_sessions": len(self._sessions),
            "active_sessions": len([s for s in self._sessions.values() if not s.is_expired()]),
            "expired_sessions": len([s for s in self._sessions.values() if s.is_expired()]),
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "file_count": file_count
        }


# ==================== STREAMLIT UI ====================

def render_data_manager_sidebar(data_manager: DataManager, language: str = "en"):
    """Affiche le panneau de gestion des données dans la sidebar"""
    
    labels = {
        "en": {
            "title": "[SAVE] Data Management",
            "current_session": "Current Session",
            "save": "Save Session",
            "load": "Load Session",
            "delete_cache": "Clear Cache",
            "delete_json": "Delete All Data",
            "saved_sessions": "Saved Sessions",
            "no_sessions": "No saved sessions",
            "confirm_delete_all": "[!] Delete ALL saved data?",
            "confirm_clear_cache": "Clear session cache?",
            "storage_info": "Storage Info",
            "expired": "expired",
            "rows": "rows",
            "load_btn": "Load",
            "delete_btn": "[DEL]",
            "description_placeholder": "Session description (optional)",
            "expiry_hours": "Expiry (hours)",
            "save_success": "[OK] Session saved",
            "load_success": "[OK] Session loaded",
            "delete_success": "[DEL] Deleted",
            "cache_cleared": "[OK] Cache cleared",
            "cleanup_done": "[OK] Cleanup done"
        },
        "fr": {
            "title": "[SAVE] Gestion des Données",
            "current_session": "Session Actuelle",
            "save": "Sauvegarder",
            "load": "Charger",
            "delete_cache": "Vider le Cache",
            "delete_json": "Supprimer Toutes les Données",
            "saved_sessions": "Sessions Sauvegardées",
            "no_sessions": "Aucune session sauvegardée",
            "confirm_delete_all": "[!] Supprimer TOUTES les données?",
            "confirm_clear_cache": "Vider le cache de session?",
            "storage_info": "Info Stockage",
            "expired": "expirée",
            "rows": "lignes",
            "load_btn": "Charger",
            "delete_btn": "[DEL]",
            "description_placeholder": "Description (optionnel)",
            "expiry_hours": "Expiration (heures)",
            "save_success": "[OK] Session sauvegardée",
            "load_success": "[OK] Session chargée",
            "delete_success": "[DEL] Supprimé",
            "cache_cleared": "[OK] Cache vidé",
            "cleanup_done": "[OK] Nettoyage effectué"
        },
        "ar": {
            "title": "[SAVE] إدارة البيانات",
            "current_session": "الجلسة الحالية",
            "save": "حفظ",
            "load": "تحميل",
            "delete_cache": "مسح الذاكرة المؤقتة",
            "delete_json": "حذف جميع البيانات",
            "saved_sessions": "الجلسات المحفوظة",
            "no_sessions": "لا توجد جلسات محفوظة",
            "confirm_delete_all": "[!] حذف جميع البيانات؟",
            "confirm_clear_cache": "مسح ذاكرة الجلسة؟",
            "storage_info": "معلومات التخزين",
            "expired": "منتهية",
            "rows": "صفوف",
            "load_btn": "تحميل",
            "delete_btn": "[DEL]",
            "description_placeholder": "الوصف (اختياري)",
            "expiry_hours": "انتهاء الصلاحية (ساعات)",
            "save_success": "[OK] تم الحفظ",
            "load_success": "[OK] تم التحميل",
            "delete_success": "[DEL] تم الحذف",
            "cache_cleared": "[OK] تم مسح الذاكرة",
            "cleanup_done": "[OK] تم التنظيف"
        }
    }
    
    t = labels.get(language, labels["en"])
    
    with st.sidebar.expander(t["title"], expanded=False):
        
        # ===== SAVE SECTION =====
        st.markdown(f"**{t['save']}**")
        
        # Check if data is loaded
        current_df = st.session_state.get("current_data")
        has_data = current_df is not None and isinstance(current_df, pd.DataFrame)
        
        if has_data:
            description = st.text_input(
                "Description",
                placeholder=t["description_placeholder"],
                key="save_description"
            )
            
            expiry = st.number_input(
                t["expiry_hours"],
                min_value=1,
                max_value=720,
                value=24,
                key="save_expiry"
            )
            
            if st.button(f"[SAVE] {t['save']}", key="btn_save", use_container_width=True):
                session_id = data_manager.save_session(
                    current_df,
                    description=description,
                    expiry_hours=expiry
                )
                st.success(f"{t['save_success']}: {session_id[:20]}...")
        else:
            st.caption("No data loaded to save")
        
        st.divider()
        
        # ===== LOAD SECTION =====
        st.markdown(f"**{t['saved_sessions']}**")
        
        sessions = data_manager.list_sessions(include_expired=True)
        
        if not sessions:
            st.caption(t["no_sessions"])
        else:
            for session in sessions[:5]:  # Limiter à 5 sessions affichées
                is_expired = session.is_expired()
                
                col1, col2, col3 = st.columns([3, 1, 1])
                
                with col1:
                    label = session.description or session.session_id[:15]
                    if is_expired:
                        st.caption(f"~~{label}~~ ({t['expired']})")
                    else:
                        st.caption(f"{label} ({session.rows_count} {t['rows']})")
                
                with col2:
                    if not is_expired:
                        if st.button("📂", key=f"load_{session.session_id}", help=t["load_btn"]):
                            df = data_manager.load_session(session.session_id)
                            if df is not None:
                                st.session_state["current_data"] = df
                                st.success(t["load_success"])
                
                with col3:
                    if st.button("[DEL]", key=f"del_{session.session_id}", help=t["delete_btn"]):
                        data_manager.delete_session(session.session_id)
        
        st.divider()
        
        # ===== CLEANUP SECTION =====
        st.markdown(f"**[CLEAN] Cleanup**")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button(f"[CLEAN] {t['delete_cache']}", key="btn_clear_cache", use_container_width=True):
                data_manager.clear_cache()
                st.success(t["cache_cleared"])
        
        with col2:
            if st.button(f"[!] {t['delete_json']}", key="btn_delete_all", use_container_width=True):
                st.session_state["confirm_delete_all"] = True
        
        # Confirmation dialog
        if st.session_state.get("confirm_delete_all"):
            st.warning(t["confirm_delete_all"])
            col1, col2 = st.columns(2)
            with col1:
                if st.button("[OK] Confirm", key="confirm_yes"):
                    count = data_manager.delete_all_sessions()
                    data_manager.clear_cache()
                    st.session_state["confirm_delete_all"] = False
                    st.success(f"{t['delete_success']} ({count} sessions)")
            with col2:
                if st.button("[X] Cancel", key="confirm_no"):
                    st.session_state["confirm_delete_all"] = False
        
        # Auto-cleanup expired
        expired_count = len([s for s in sessions if s.is_expired()])
        if expired_count > 0:
            if st.button(f"[CLEAN] Cleanup {expired_count} expired", key="btn_cleanup_expired"):
                data_manager.cleanup_expired()
                st.success(t["cleanup_done"])
        
        st.divider()
        
        # ===== STORAGE INFO =====
        st.markdown(f"**{t['storage_info']}**")
        info = data_manager.get_storage_info()
        
        st.caption(f"Sessions: {info['active_sessions']} active / {info['expired_sessions']} expired")
        st.caption(f"Size: {info['total_size_mb']} MB")


# ==================== SINGLETON ====================

@st.cache_resource
def get_data_manager() -> DataManager:
    """Retourne une instance singleton du DataManager"""
    return DataManager()


# ==================== UTILITY FUNCTIONS ====================

def auto_save_if_needed(df: pd.DataFrame, data_manager: DataManager, 
                        interval_minutes: int = 5) -> bool:
    """
    Auto-save si le dernier save date de plus de X minutes.
    Retourne True si sauvegardé.
    """
    last_save_key = "_last_auto_save"
    last_save = st.session_state.get(last_save_key)
    
    now = datetime.now()
    
    if last_save is None or (now - last_save).total_seconds() > interval_minutes * 60:
        data_manager.save_session(df, description="Auto-save")
        st.session_state[last_save_key] = now
        return True
    
    return False


def get_or_load_data(data_manager: DataManager, cache_key: str = "current_data") -> Optional[pd.DataFrame]:
    """
    Récupère les données depuis le cache ou les charge depuis JSON.
    Gère automatiquement les références.
    """
    data = st.session_state.get(cache_key)
    
    if data is None:
        return None
    
    if isinstance(data, pd.DataFrame):
        return data
    
    if isinstance(data, dict) and data.get("type") == "reference":
        df = data_manager.load_session(data["session_id"])
        if df is not None:
            # Optionnel: remettre en cache pour accès rapide
            st.session_state[cache_key] = df
        return df
    
    return None
