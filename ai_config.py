# ==================================================
# ai_config.py - ADDON 1: AI Configuration Manager
# Gestion centralisée Gemini / Claude / OpenAI
# Persistance .env + Fallback automatique
# ==================================================

import os
import streamlit as st
from pathlib import Path
from typing import Optional, Dict, List, Tuple
from dataclasses import dataclass
from enum import Enum

# Imports conditionnels des SDKs AI
try:
    import google.generativeai as genai
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False
    genai = None

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False
    anthropic = None

try:
    import openai
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    openai = None


class AIProvider(Enum):
    """Enumération des providers AI supportés"""
    GEMINI = "gemini"
    CLAUDE = "claude"
    OPENAI = "openai"


@dataclass
class ProviderStatus:
    """Status d'un provider AI"""
    name: str
    sdk_installed: bool
    api_key_set: bool
    connection_valid: bool
    error_message: Optional[str] = None
    
    @property
    def is_ready(self) -> bool:
        return self.sdk_installed and self.api_key_set and self.connection_valid
    
    @property
    def status_icon(self) -> str:
        if self.is_ready:
            return "[OK]"
        elif self.api_key_set:
            return "[NOTE]"
        return "[CRIT]"


class AIConfigManager:
    """
    Gestionnaire centralisé des configurations AI.
    Gère la persistance, validation et fallback entre providers.
    """
    
    ENV_FILE = Path(".env")
    
    # Mapping des clés d'environnement
    ENV_KEYS = {
        AIProvider.GEMINI: "GEMINI_API_KEY",
        AIProvider.CLAUDE: "ANTHROPIC_API_KEY",
        AIProvider.OPENAI: "OPENAI_API_KEY"
    }
    
    # Modèles par défaut
    DEFAULT_MODELS = {
        AIProvider.GEMINI: "gemini-2.5-pro",
        AIProvider.CLAUDE: "claude-sonnet-4-20250514",
        AIProvider.OPENAI: "gpt-4.1-nano"
    }
    
    # Ordre de priorité pour fallback
    PRIORITY_ORDER = [AIProvider.GEMINI, AIProvider.CLAUDE, AIProvider.OPENAI]
    
    def __init__(self):
        self._api_keys: Dict[AIProvider, str] = {}
        self._status_cache: Dict[AIProvider, ProviderStatus] = {}
        self._clients: Dict[AIProvider, any] = {}
        self._load_from_env()
    
    # ==================== PERSISTENCE ====================
    
    def _load_from_env(self) -> None:
        """Charge les clés depuis .env et variables d'environnement"""
        # Charger depuis fichier .env
        if self.ENV_FILE.exists():
            self._parse_env_file()
        
        # Override avec variables système si présentes
        for provider, env_key in self.ENV_KEYS.items():
            sys_key = os.getenv(env_key)
            if sys_key:
                self._api_keys[provider] = sys_key
    
    def _parse_env_file(self) -> None:
        """Parse le fichier .env"""
        try:
            with open(self.ENV_FILE, 'r') as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith('#'):
                        continue
                    if '=' in line:
                        key, value = line.split('=', 1)
                        key = key.strip()
                        value = value.strip().strip('"').strip("'")
                        
                        # Mapper vers le provider correspondant
                        for provider, env_key in self.ENV_KEYS.items():
                            if key == env_key and value:
                                self._api_keys[provider] = value
        except Exception as e:
            st.warning(f"Erreur lecture .env: {e}")
    
    def save_api_key(self, provider: AIProvider, api_key: str) -> bool:
        """Sauvegarde une clé API dans .env"""
        if not api_key or not api_key.strip():
            return False
        
        api_key = api_key.strip()
        self._api_keys[provider] = api_key
        
        # Invalider le cache de status
        if provider in self._status_cache:
            del self._status_cache[provider]
        if provider in self._clients:
            del self._clients[provider]
        
        return self._write_env_file()
    
    def _write_env_file(self) -> bool:
        """Écrit toutes les clés dans .env"""
        try:
            lines = [
                "# DataVizir AI Configuration",
                "# Auto-generated - Do not edit manually",
                ""
            ]
            
            for provider, env_key in self.ENV_KEYS.items():
                if provider in self._api_keys:
                    lines.append(f'{env_key}="{self._api_keys[provider]}"')
            
            with open(self.ENV_FILE, 'w') as f:
                f.write('\n'.join(lines) + '\n')
            
            return True
        except Exception as e:
            st.error(f"Erreur sauvegarde .env: {e}")
            return False
    
    def delete_api_key(self, provider: AIProvider) -> bool:
        """Supprime une clé API"""
        if provider in self._api_keys:
            del self._api_keys[provider]
        if provider in self._status_cache:
            del self._status_cache[provider]
        if provider in self._clients:
            del self._clients[provider]
        return self._write_env_file()
    
    # ==================== VALIDATION ====================
    
    def get_api_key(self, provider: AIProvider) -> Optional[str]:
        """Récupère une clé API"""
        return self._api_keys.get(provider)
    
    def test_connection(self, provider: AIProvider) -> ProviderStatus:
        """Teste la connexion à un provider"""
        
        # Check SDK installed
        sdk_installed = {
            AIProvider.GEMINI: GENAI_AVAILABLE,
            AIProvider.CLAUDE: ANTHROPIC_AVAILABLE,
            AIProvider.OPENAI: OPENAI_AVAILABLE
        }.get(provider, False)
        
        if not sdk_installed:
            return ProviderStatus(
                name=provider.value,
                sdk_installed=False,
                api_key_set=False,
                connection_valid=False,
                error_message="SDK non installé"
            )
        
        # Check API key
        api_key = self._api_keys.get(provider)
        if not api_key:
            return ProviderStatus(
                name=provider.value,
                sdk_installed=True,
                api_key_set=False,
                connection_valid=False,
                error_message="Clé API non configurée"
            )
        
        # Test connection
        try:
            if provider == AIProvider.GEMINI:
                genai.configure(api_key=api_key)
                model = genai.GenerativeModel(self.DEFAULT_MODELS[provider])
                # Test minimal
                response = model.generate_content("test", 
                    generation_config={"max_output_tokens": 5})
                
            elif provider == AIProvider.CLAUDE:
                client = anthropic.Anthropic(api_key=api_key)
                response = client.messages.create(
                    model=self.DEFAULT_MODELS[provider],
                    max_tokens=5,
                    messages=[{"role": "user", "content": "test"}]
                )
                
            elif provider == AIProvider.OPENAI:
                client = openai.OpenAI(api_key=api_key)
                response = client.chat.completions.create(
                    model=self.DEFAULT_MODELS[provider],
                    messages=[{"role": "user", "content": "test"}],
                    max_tokens=5
                )
            
            return ProviderStatus(
                name=provider.value,
                sdk_installed=True,
                api_key_set=True,
                connection_valid=True
            )
            
        except Exception as e:
            error_msg = str(e)
            # Simplifier les messages d'erreur courants
            if "invalid" in error_msg.lower() or "unauthorized" in error_msg.lower():
                error_msg = "Clé API invalide"
            elif "quota" in error_msg.lower() or "rate" in error_msg.lower():
                error_msg = "Quota dépassé"
            
            return ProviderStatus(
                name=provider.value,
                sdk_installed=True,
                api_key_set=True,
                connection_valid=False,
                error_message=error_msg[:100]
            )
    
    def get_status(self, provider: AIProvider, use_cache: bool = True) -> ProviderStatus:
        """Récupère le status d'un provider (avec cache optionnel)"""
        if use_cache and provider in self._status_cache:
            return self._status_cache[provider]
        
        status = self.test_connection(provider)
        self._status_cache[provider] = status
        return status
    
    def get_all_status(self, use_cache: bool = True) -> Dict[AIProvider, ProviderStatus]:
        """Récupère le status de tous les providers"""
        return {p: self.get_status(p, use_cache) for p in AIProvider}
    
    # ==================== CLIENTS ====================
    
    def get_client(self, provider: AIProvider):
        """Récupère un client initialisé pour un provider"""
        if provider in self._clients:
            return self._clients[provider]
        
        api_key = self._api_keys.get(provider)
        if not api_key:
            return None
        
        try:
            if provider == AIProvider.GEMINI:
                genai.configure(api_key=api_key)
                self._clients[provider] = genai.GenerativeModel(self.DEFAULT_MODELS[provider])
                
            elif provider == AIProvider.CLAUDE:
                self._clients[provider] = anthropic.Anthropic(api_key=api_key)
                
            elif provider == AIProvider.OPENAI:
                self._clients[provider] = openai.OpenAI(api_key=api_key)
            
            return self._clients[provider]
        except Exception:
            return None
    
    # ==================== FALLBACK LOGIC ====================
    
    def get_available_providers(self) -> List[AIProvider]:
        """Retourne la liste des providers disponibles (dans l'ordre de priorité)"""
        available = []
        for provider in self.PRIORITY_ORDER:
            status = self.get_status(provider)
            if status.is_ready:
                available.append(provider)
        return available
    
    def get_primary_provider(self) -> Optional[AIProvider]:
        """Retourne le premier provider disponible"""
        available = self.get_available_providers()
        return available[0] if available else None
    
    def get_cross_synthesis_providers(self) -> List[AIProvider]:
        """
        Retourne les providers pour cross-synthesis.
        - 3 providers: Gemini → Claude → OpenAI
        - 2 providers: First → Second
        - 1 provider: Single
        - 0 provider: Empty list
        """
        return self.get_available_providers()
    
    # ==================== GENERATION ====================
    
    def generate(self, provider: AIProvider, prompt: str, 
                 max_tokens: int = 2000, temperature: float = 0.7) -> Optional[str]:
        """Génère du contenu avec un provider spécifique"""
        client = self.get_client(provider)
        if not client:
            return None
        
        try:
            if provider == AIProvider.GEMINI:
                response = client.generate_content(
                    prompt,
                    generation_config={
                        "max_output_tokens": max_tokens,
                        "temperature": temperature
                    }
                )
                # Fix robuste: plusieurs méthodes d'accès
                try:
                    # Méthode 1: Accès direct si disponible
                    if hasattr(response, 'text') and response.text:
                        return response.text
                except Exception:
                    pass
                
                try:
                    # Méthode 2: Via candidates
                    if response.candidates:
                        for candidate in response.candidates:
                            if hasattr(candidate, 'content') and candidate.content:
                                if hasattr(candidate.content, 'parts') and candidate.content.parts:
                                    for part in candidate.content.parts:
                                        if hasattr(part, 'text') and part.text:
                                            return part.text
                except Exception:
                    pass
                
                try:
                    # Méthode 3: Via result
                    if hasattr(response, 'result'):
                        return str(response.result)
                except Exception:
                    pass
                
                return None
                
            elif provider == AIProvider.CLAUDE:
                response = client.messages.create(
                    model=self.DEFAULT_MODELS[provider],
                    max_tokens=max_tokens,
                    messages=[{"role": "user", "content": prompt}]
                )
                return response.content[0].text
                
            elif provider == AIProvider.OPENAI:
                response = client.chat.completions.create(
                    model=self.DEFAULT_MODELS[provider],
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=max_tokens,
                    temperature=temperature
                )
                return response.choices[0].message.content
                
        except Exception as e:
            st.warning(f"Erreur {provider.value}: {str(e)[:100]}")
            return None
    
    def generate_with_fallback(self, prompt: str, 
                               max_tokens: int = 2000, 
                               temperature: float = 0.7) -> Tuple[Optional[str], Optional[AIProvider]]:
        """Génère avec fallback automatique"""
        for provider in self.get_available_providers():
            result = self.generate(provider, prompt, max_tokens, temperature)
            if result:
                return result, provider
        return None, None


# ==================== UI COMPONENTS ====================

def render_ai_config_sidebar(config_manager: AIConfigManager, language: str = "en"):
    """Affiche le panneau de configuration AI dans la sidebar"""
    
    labels = {
        "en": {
            "title": "[AI] AI Configuration",
            "status": "Status",
            "configure": "Configure API Keys",
            "test": "Test Connection",
            "save": "Save",
            "delete": "Delete",
            "key_placeholder": "Enter API key...",
            "saved": "[OK] Saved",
            "deleted": "[DEL] Deleted",
            "testing": "Testing...",
            "no_ai": "No AI provider configured"
        },
        "fr": {
            "title": "[AI] Configuration IA",
            "status": "Statut",
            "configure": "Configurer les clés API",
            "test": "Tester connexion",
            "save": "Sauvegarder",
            "delete": "Supprimer",
            "key_placeholder": "Entrer la clé API...",
            "saved": "[OK] Sauvegardé",
            "deleted": "[DEL] Supprimé",
            "testing": "Test en cours...",
            "no_ai": "Aucun provider IA configuré"
        },
        "ar": {
            "title": "[AI] تكوين الذكاء الاصطناعي",
            "status": "الحالة",
            "configure": "تكوين مفاتيح API",
            "test": "اختبار الاتصال",
            "save": "حفظ",
            "delete": "حذف",
            "key_placeholder": "أدخل مفتاح API...",
            "saved": "[OK] تم الحفظ",
            "deleted": "[DEL] تم الحذف",
            "testing": "جاري الاختبار...",
            "no_ai": "لم يتم تكوين أي مزود IA"
        }
    }
    
    t = labels.get(language, labels["en"])
    
    with st.sidebar.expander(t["title"], expanded=False):
        
        # Status overview
        st.markdown(f"**{t['status']}**")
        
        provider_names = {
            AIProvider.GEMINI: "Gemini",
            AIProvider.CLAUDE: "Claude",
            AIProvider.OPENAI: "OpenAI"
        }
        
        cols = st.columns(3)
        for i, provider in enumerate(AIProvider):
            status = config_manager.get_status(provider)
            with cols[i]:
                st.markdown(f"{status.status_icon} {provider_names[provider]}")
        
        st.divider()
        
        # Configuration inputs
        st.markdown(f"**{t['configure']}**")
        
        for provider in AIProvider:
            current_key = config_manager.get_api_key(provider)
            masked_key = f"...{current_key[-8:]}" if current_key and len(current_key) > 8 else ""
            
            col1, col2 = st.columns([3, 1])
            
            with col1:
                new_key = st.text_input(
                    provider_names[provider],
                    value="",
                    placeholder=masked_key or t["key_placeholder"],
                    type="password",
                    key=f"ai_key_{provider.value}"
                )
            
            with col2:
                st.markdown("<br>", unsafe_allow_html=True)
                if new_key:
                    if st.button("[SAVE]", key=f"save_{provider.value}", help=t["save"]):
                        if config_manager.save_api_key(provider, new_key):
                            st.success(t["saved"])
                elif current_key:
                    if st.button("[DEL]", key=f"del_{provider.value}", help=t["delete"]):
                        if config_manager.delete_api_key(provider):
                            st.info(t["deleted"])
        
        # Test button
        st.divider()
        if st.button(f"[REFRESH] {t['test']}", use_container_width=True):
            with st.spinner(t["testing"]):
                # Clear cache and retest
                config_manager._status_cache.clear()
                for provider in AIProvider:
                    status = config_manager.get_status(provider, use_cache=False)
                    icon = status.status_icon
                    msg = "OK" if status.is_ready else (status.error_message or "Non configuré")
                    st.write(f"{icon} **{provider_names[provider]}**: {msg}")
        
        # Available providers info
        available = config_manager.get_available_providers()
        if available:
            providers_str = " → ".join([provider_names[p] for p in available])
            st.info(f"[LINK] {providers_str}")
        else:
            st.warning(t["no_ai"])


# ==================== SINGLETON ====================

@st.cache_resource
def get_ai_config_manager() -> AIConfigManager:
    """Retourne une instance singleton du AIConfigManager"""
    return AIConfigManager()
