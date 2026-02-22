# ==================================================
# core/cross_ai_service.py - Unified Cross-AI Service
# Centralized AI interpretation for all analyses
# ==================================================

import streamlit as st
from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass
from enum import Enum
import json

# Import AI Config
try:
    from ai_config import get_ai_config_manager, AIProvider
    AI_AVAILABLE = True
except ImportError:
    AI_AVAILABLE = False
    AIProvider = None

import logging
logger = logging.getLogger(__name__)

# ==================== D5: AI VALIDATION CONFIG ====================

MAX_RETRIES = 2
TIMEOUT_SECONDS = 30
MIN_RESPONSE_LENGTH = 50
MAX_RESPONSE_LENGTH = 5000

# Keywords that indicate relevant EGRA/EGMA content
RELEVANCE_KEYWORDS = [
    'egra', 'egma', 'student', 'score', 'school', 'reading', 'math',
    'élève', 'école', 'lecture', 'mathématique', 'performance',
    'طالب', 'مدرسة', 'قراءة', 'رياضيات'
]

# Phrases indicating AI hallucination or refusal
HALLUCINATION_PHRASES = [
    'as an ai', 'i cannot', 'i am unable', 'i do not have access',
    'en tant qu\'ia', 'je ne peux pas', 'je n\'ai pas accès',
    'كذكاء اصطناعي', 'لا أستطيع'
]


def validate_ai_response(response: str, context: str = "") -> Tuple[bool, str]:
    """
    Validates that AI response is appropriate for EGRA/EGMA analysis.
    
    Args:
        response: The AI-generated text
        context: Original prompt context for relevance check
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not response or not response.strip():
        return False, "empty_response"
    
    response_lower = response.lower()
    
    # Check length constraints
    if len(response) < MIN_RESPONSE_LENGTH:
        return False, f"too_short ({len(response)} < {MIN_RESPONSE_LENGTH})"
    
    if len(response) > MAX_RESPONSE_LENGTH:
        logger.warning(f"Response exceeds max length: {len(response)} > {MAX_RESPONSE_LENGTH}")
        # Don't reject, just warn - truncation handled elsewhere
    
    # Check for hallucination/refusal phrases
    for phrase in HALLUCINATION_PHRASES:
        if phrase in response_lower:
            return False, f"hallucination_detected: '{phrase}'"
    
    # Check topic relevance
    has_relevant_content = any(kw in response_lower for kw in RELEVANCE_KEYWORDS)
    if not has_relevant_content:
        return False, "off_topic (no EGRA/EGMA keywords)"
    
    return True, "OK"


# ==================== PROMPT TEMPLATES ====================

class PromptTemplate(Enum):
    """Templates de prompts par type d'analyse"""
    STATISTICAL = "statistical"
    ZERO_SCORES = "zero_scores"
    CORRELATION = "correlation"
    RELIABILITY = "reliability"
    SCHOOL_COMPARISON = "school_comparison"
    GENDER_EFFECT = "gender_effect"
    INTERNATIONAL = "international"
    LANGUAGE_EFFECT = "language_effect"
    SYNTHESIS = "synthesis"


# Prompts système par langue
SYSTEM_PROMPTS = {
    "en": """You are a senior education assessment expert specializing in EGRA/EGMA data analysis. 
Your role is to provide professional, actionable insights based on statistical results.

Guidelines:
- Be concise but comprehensive
- Focus on educational implications
- Suggest specific interventions when relevant
- Use professional language suitable for education ministry reports
- Avoid AI-typical phrases like "It's important to note" or "In conclusion"
- Write in a confident, factual tone
- Structure your analysis with clear sections when needed""",

    "fr": """Vous êtes un expert senior en évaluation éducative spécialisé dans l'analyse de données EGRA/EGMA.
Votre rôle est de fournir des insights professionnels et actionnables basés sur les résultats statistiques.

Directives:
- Soyez concis mais complet
- Concentrez-vous sur les implications éducatives
- Suggérez des interventions spécifiques quand c'est pertinent
- Utilisez un langage professionnel adapté aux rapports ministériels
- Évitez les phrases typiques de l'IA comme "Il est important de noter" ou "En conclusion"
- Écrivez sur un ton confiant et factuel
- Structurez votre analyse avec des sections claires si nécessaire""",

    "ar": """أنت خبير أول في تقييم التعليم متخصص في تحليل بيانات EGRA/EGMA.
دورك هو تقديم رؤى مهنية وقابلة للتنفيذ بناءً على النتائج الإحصائية.

الإرشادات:
- كن موجزاً لكن شاملاً
- ركز على الآثار التعليمية
- اقترح تدخلات محددة عند الحاجة
- استخدم لغة مهنية مناسبة لتقارير وزارة التعليم
- تجنب العبارات النمطية للذكاء الاصطناعي
- اكتب بنبرة واثقة وواقعية
- نظم تحليلك بأقسام واضحة عند الحاجة"""
}


# Templates de prompts par analyse
ANALYSIS_PROMPTS = {
    PromptTemplate.STATISTICAL: {
        "en": """Analyze these descriptive statistics for EGRA/EGMA assessment:

Data Summary:
{data_summary}

Key Statistics:
{statistics}

Provide:
1. Overview of performance levels
2. Notable patterns in the distributions
3. Comparison between EGRA and EGMA performance
4. Key areas requiring attention
5. Recommended next steps for deeper analysis""",

        "fr": """Analysez ces statistiques descriptives pour l'évaluation EGRA/EGMA:

Résumé des données:
{data_summary}

Statistiques clés:
{statistics}

Fournissez:
1. Aperçu des niveaux de performance
2. Tendances notables dans les distributions
3. Comparaison entre les performances EGRA et EGMA
4. Domaines clés nécessitant une attention
5. Prochaines étapes recommandées pour une analyse approfondie""",

        "ar": """حلل هذه الإحصائيات الوصفية لتقييم EGRA/EGMA:

ملخص البيانات:
{data_summary}

الإحصائيات الرئيسية:
{statistics}

قدم:
1. نظرة عامة على مستويات الأداء
2. الأنماط الملحوظة في التوزيعات
3. المقارنة بين أداء EGRA و EGMA
4. المجالات الرئيسية التي تتطلب اهتماماً
5. الخطوات التالية الموصى بها للتحليل المتعمق"""
    },
    
    PromptTemplate.ZERO_SCORES: {
        "en": """Analyze these zero scores findings from EGRA/EGMA assessment:

Zero Scores by Task:
{zero_scores_data}

Sample Size: {n_students} students

Provide:
1. Critical assessment of zero score rates
2. Which tasks show the most concerning patterns
3. Possible causes for high zero scores
4. Targeted intervention recommendations
5. Priority areas for immediate action""",

        "fr": """Analysez ces résultats de scores zéro de l'évaluation EGRA/EGMA:

Scores zéro par tâche:
{zero_scores_data}

Taille de l'échantillon: {n_students} élèves

Fournissez:
1. Évaluation critique des taux de score zéro
2. Quelles tâches montrent les tendances les plus préoccupantes
3. Causes possibles des scores zéro élevés
4. Recommandations d'intervention ciblées
5. Domaines prioritaires pour une action immédiate""",

        "ar": """حلل نتائج الدرجات الصفرية هذه من تقييم EGRA/EGMA:

الدرجات الصفرية حسب المهمة:
{zero_scores_data}

حجم العينة: {n_students} طالب

قدم:
1. تقييم نقدي لمعدلات الدرجات الصفرية
2. المهام التي تظهر أنماطاً أكثر إثارة للقلق
3. الأسباب المحتملة لارتفاع الدرجات الصفرية
4. توصيات التدخل المستهدف
5. المجالات ذات الأولوية للعمل الفوري"""
    },
    
    PromptTemplate.CORRELATION: {
        "en": """Analyze these correlation findings from EGRA/EGMA assessment:

Correlation Matrix Summary:
{correlation_data}

Significant Correlations (p < 0.05):
{significant_correlations}

Provide:
1. Key relationships between variables
2. Strongest predictors of reading/math performance
3. Unexpected or weak correlations that warrant attention
4. Implications for curriculum design
5. Recommendations for integrated instruction""",

        "fr": """Analysez ces résultats de corrélation de l'évaluation EGRA/EGMA:

Résumé de la matrice de corrélation:
{correlation_data}

Corrélations significatives (p < 0.05):
{significant_correlations}

Fournissez:
1. Relations clés entre les variables
2. Prédicteurs les plus forts de la performance en lecture/mathématiques
3. Corrélations inattendues ou faibles nécessitant attention
4. Implications pour la conception des programmes
5. Recommandations pour un enseignement intégré""",

        "ar": """حلل نتائج الارتباط هذه من تقييم EGRA/EGMA:

ملخص مصفوفة الارتباط:
{correlation_data}

الارتباطات المهمة (p < 0.05):
{significant_correlations}

قدم:
1. العلاقات الرئيسية بين المتغيرات
2. أقوى المتنبئين بأداء القراءة/الرياضيات
3. الارتباطات غير المتوقعة أو الضعيفة التي تستدعي الاهتمام
4. الآثار على تصميم المناهج
5. توصيات للتعليم المتكامل"""
    },
    
    PromptTemplate.RELIABILITY: {
        "en": """Analyze these test reliability findings (Cronbach's Alpha):

Reliability Results:
{reliability_data}

Interpretation Scale:
- ≥0.9: Excellent
- 0.8-0.9: Good
- 0.7-0.8: Acceptable
- 0.6-0.7: Questionable
- <0.6: Poor

Provide:
1. Overall assessment quality evaluation
2. Which subtests show strong/weak reliability
3. Implications for score interpretation
4. Recommendations for test improvement
5. Guidance for using these results in decision-making""",

        "fr": """Analysez ces résultats de fiabilité des tests (Alpha de Cronbach):

Résultats de fiabilité:
{reliability_data}

Échelle d'interprétation:
- ≥0.9: Excellent
- 0.8-0.9: Bon
- 0.7-0.8: Acceptable
- 0.6-0.7: Discutable
- <0.6: Faible

Fournissez:
1. Évaluation globale de la qualité du test
2. Quels sous-tests montrent une fiabilité forte/faible
3. Implications pour l'interprétation des scores
4. Recommandations pour améliorer le test
5. Conseils pour utiliser ces résultats dans la prise de décision""",

        "ar": """حلل نتائج موثوقية الاختبار هذه (ألفا كرونباخ):

نتائج الموثوقية:
{reliability_data}

مقياس التفسير:
- ≥0.9: ممتاز
- 0.8-0.9: جيد
- 0.7-0.8: مقبول
- 0.6-0.7: مشكوك فيه
- <0.6: ضعيف

قدم:
1. تقييم جودة التقييم الشامل
2. الاختبارات الفرعية التي تظهر موثوقية قوية/ضعيفة
3. الآثار على تفسير الدرجات
4. توصيات لتحسين الاختبار
5. إرشادات لاستخدام هذه النتائج في اتخاذ القرارات"""
    },
    
    PromptTemplate.SCHOOL_COMPARISON: {
        "en": """Analyze these school performance comparison results:

Performance by School:
{school_data}

Statistical Tests (Kruskal-Wallis):
{statistical_tests}

Best/Worst Performing Schools:
{highlights}

Provide:
1. Overview of performance variation between schools
2. Schools requiring immediate support
3. High-performing schools as potential models
4. Possible factors explaining differences
5. Recommendations for resource allocation""",

        "fr": """Analysez ces résultats de comparaison des performances scolaires:

Performance par école:
{school_data}

Tests statistiques (Kruskal-Wallis):
{statistical_tests}

Écoles les plus/moins performantes:
{highlights}

Fournissez:
1. Aperçu de la variation des performances entre écoles
2. Écoles nécessitant un soutien immédiat
3. Écoles performantes comme modèles potentiels
4. Facteurs possibles expliquant les différences
5. Recommandations pour l'allocation des ressources""",

        "ar": """حلل نتائج مقارنة أداء المدارس هذه:

الأداء حسب المدرسة:
{school_data}

الاختبارات الإحصائية (كروسكال-واليس):
{statistical_tests}

المدارس الأفضل/الأسوأ أداءً:
{highlights}

قدم:
1. نظرة عامة على تباين الأداء بين المدارس
2. المدارس التي تحتاج دعماً فورياً
3. المدارس عالية الأداء كنماذج محتملة
4. العوامل المحتملة التي تفسر الفروقات
5. توصيات لتخصيص الموارد"""
    },
    
    PromptTemplate.GENDER_EFFECT: {
        "en": """Analyze these gender gap findings from EGRA/EGMA assessment:

Performance by Gender:
{gender_data}

Statistical Tests (Mann-Whitney U):
{statistical_tests}

Effect Sizes:
{effect_sizes}

Provide:
1. Summary of gender differences across tasks
2. Areas where gaps are most significant
3. Possible explanations for observed patterns
4. Gender-responsive intervention strategies
5. Monitoring recommendations""",

        "fr": """Analysez ces résultats d'écart de genre de l'évaluation EGRA/EGMA:

Performance par genre:
{gender_data}

Tests statistiques (Mann-Whitney U):
{statistical_tests}

Tailles d'effet:
{effect_sizes}

Fournissez:
1. Résumé des différences de genre entre les tâches
2. Domaines où les écarts sont les plus significatifs
3. Explications possibles des tendances observées
4. Stratégies d'intervention sensibles au genre
5. Recommandations de suivi""",

        "ar": """حلل نتائج الفجوة بين الجنسين هذه من تقييم EGRA/EGMA:

الأداء حسب الجنس:
{gender_data}

الاختبارات الإحصائية (مان-ويتني U):
{statistical_tests}

أحجام التأثير:
{effect_sizes}

قدم:
1. ملخص الفروقات بين الجنسين عبر المهام
2. المجالات التي تكون فيها الفجوات أكثر أهمية
3. التفسيرات المحتملة للأنماط الملاحظة
4. استراتيجيات التدخل المراعية للنوع الاجتماعي
5. توصيات المتابعة"""
    },
    
    PromptTemplate.INTERNATIONAL: {
        "en": """Analyze these international benchmark comparison results:

Performance vs Benchmarks:
{benchmark_data}

Students Meeting Benchmarks:
{benchmark_achievement}

Provide:
1. Overall positioning against international standards
2. Areas of strength and weakness
3. Gap analysis and priority targets
4. Realistic improvement timelines
5. Policy recommendations""",

        "fr": """Analysez ces résultats de comparaison aux benchmarks internationaux:

Performance vs Benchmarks:
{benchmark_data}

Élèves atteignant les benchmarks:
{benchmark_achievement}

Fournissez:
1. Positionnement global par rapport aux standards internationaux
2. Domaines de force et de faiblesse
3. Analyse des écarts et objectifs prioritaires
4. Calendriers d'amélioration réalistes
5. Recommandations politiques""",

        "ar": """حلل نتائج مقارنة المعايير الدولية هذه:

الأداء مقابل المعايير:
{benchmark_data}

الطلاب الذين يحققون المعايير:
{benchmark_achievement}

قدم:
1. الوضع العام مقارنة بالمعايير الدولية
2. مجالات القوة والضعف
3. تحليل الفجوات والأهداف ذات الأولوية
4. جداول زمنية واقعية للتحسين
5. توصيات السياسات"""
    },
    
    PromptTemplate.LANGUAGE_EFFECT: {
        "en": """Analyze these language of instruction effect findings:

Performance by Language Group:
{language_data}

Statistical Comparisons:
{statistical_tests}

Home Language vs Instruction Language:
{language_mismatch}

Provide:
1. Impact of language on learning outcomes
2. Groups most affected by language barriers
3. Specific skills where language matters most
4. Bilingual/multilingual education recommendations
5. Teacher training implications""",

        "fr": """Analysez ces résultats d'effet de la langue d'instruction:

Performance par groupe linguistique:
{language_data}

Comparaisons statistiques:
{statistical_tests}

Langue maternelle vs Langue d'instruction:
{language_mismatch}

Fournissez:
1. Impact de la langue sur les résultats d'apprentissage
2. Groupes les plus affectés par les barrières linguistiques
3. Compétences spécifiques où la langue compte le plus
4. Recommandations pour l'éducation bilingue/multilingue
5. Implications pour la formation des enseignants""",

        "ar": """حلل نتائج تأثير لغة التدريس هذه:

الأداء حسب المجموعة اللغوية:
{language_data}

المقارنات الإحصائية:
{statistical_tests}

اللغة المنزلية مقابل لغة التدريس:
{language_mismatch}

قدم:
1. تأثير اللغة على نتائج التعلم
2. المجموعات الأكثر تأثراً بالحواجز اللغوية
3. المهارات المحددة حيث تهم اللغة أكثر
4. توصيات للتعليم ثنائي/متعدد اللغات
5. الآثار على تدريب المعلمين"""
    },
    
    PromptTemplate.SYNTHESIS: {
        "en": """Create an executive synthesis of this EGRA/EGMA assessment:

Key Findings from All Analyses:
{all_findings}

Provide:
1. Executive Summary (2-3 paragraphs)
2. Critical Findings (bullet points)
3. Priority Recommendations (numbered)
4. Next Steps and Timeline
5. Resource Requirements""",

        "fr": """Créez une synthèse exécutive de cette évaluation EGRA/EGMA:

Résultats clés de toutes les analyses:
{all_findings}

Fournissez:
1. Résumé exécutif (2-3 paragraphes)
2. Résultats critiques (points clés)
3. Recommandations prioritaires (numérotées)
4. Prochaines étapes et calendrier
5. Besoins en ressources""",

        "ar": """قم بإنشاء ملخص تنفيذي لتقييم EGRA/EGMA هذا:

النتائج الرئيسية من جميع التحليلات:
{all_findings}

قدم:
1. الملخص التنفيذي (2-3 فقرات)
2. النتائج الحرجة (نقاط)
3. التوصيات ذات الأولوية (مرقمة)
4. الخطوات التالية والجدول الزمني
5. متطلبات الموارد"""
    }
}


# ==================== CROSS AI SERVICE ====================

@dataclass
class AIResponse:
    """Structure de réponse AI"""
    content: str
    provider: str
    success: bool
    error: Optional[str] = None
    tokens_used: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "provider": self.provider,
            "success": self.success,
            "error": self.error
        }


class CrossAIService:
    """
    Service centralisé pour toutes les interprétations AI.
    Gère le fallback entre providers et le formatage des prompts.
    """
    
    def __init__(self, language: str = "en"):
        self.language = language
        self.ai_manager = get_ai_config_manager() if AI_AVAILABLE else None
        self._cache: Dict[str, AIResponse] = {}
    
    @property
    def is_available(self) -> bool:
        """Vérifie si au moins un provider AI est disponible"""
        if not self.ai_manager:
            return False
        return len(self.ai_manager.get_available_providers()) > 0
    
    def get_available_providers(self) -> List[str]:
        """Liste des providers disponibles"""
        if not self.ai_manager:
            return []
        return [p.value for p in self.ai_manager.get_available_providers()]
    
    def _build_prompt(self, 
                      template: PromptTemplate, 
                      data: Dict[str, Any]) -> str:
        """Construit le prompt complet à partir du template et des données"""
        # Récupérer le template pour la langue
        template_dict = ANALYSIS_PROMPTS.get(template, {})
        prompt_template = template_dict.get(self.language, template_dict.get("en", ""))
        
        # Substituer les variables
        try:
            prompt = prompt_template.format(**data)
        except KeyError as e:
            # Si une clé manque, utiliser une valeur par défaut
            prompt = prompt_template
            for key in data:
                prompt = prompt.replace(f"{{{key}}}", str(data.get(key, "N/A")))
        
        return prompt
    
    def _get_system_prompt(self) -> str:
        """Retourne le prompt système pour la langue"""
        return SYSTEM_PROMPTS.get(self.language, SYSTEM_PROMPTS["en"])
    
    def generate(self,
                 template: PromptTemplate,
                 data: Dict[str, Any],
                 max_tokens: int = 2000,
                 use_cache: bool = True) -> AIResponse:
        """
        Génère une interprétation AI avec validation et retry.
        
        Args:
            template: Type d'analyse
            data: Données à analyser
            max_tokens: Limite de tokens
            use_cache: Utiliser le cache
            
        Returns:
            AIResponse avec le contenu généré
        """
        if not self.is_available:
            return AIResponse(
                content="",
                provider="none",
                success=False,
                error="No AI provider available"
            )
        
        # Construire le prompt
        user_prompt = self._build_prompt(template, data)
        system_prompt = self._get_system_prompt()
        full_prompt = f"{system_prompt}\n\n{user_prompt}"
        
        # Check cache
        cache_key = f"{template.value}_{hash(str(data))}"
        if use_cache and cache_key in self._cache:
            return self._cache[cache_key]
        
        # D5: Generate with validation and retry
        last_error = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                # Générer avec fallback
                result, provider = self.ai_manager.generate_with_fallback(
                    full_prompt,
                    max_tokens=max_tokens,
                    temperature=0.7
                )
                
                if not result:
                    last_error = "All providers failed to generate response"
                    logger.warning(f"AI generation attempt {attempt + 1}/{MAX_RETRIES + 1} failed: no result")
                    continue
                
                # D5: Validate response
                is_valid, validation_msg = validate_ai_response(result, full_prompt)
                
                if is_valid:
                    response = AIResponse(
                        content=result,
                        provider=provider.value if provider else "unknown",
                        success=True
                    )
                    # Cache valid response
                    self._cache[cache_key] = response
                    logger.info(f"AI generation successful on attempt {attempt + 1}")
                    return response
                else:
                    last_error = f"Validation failed: {validation_msg}"
                    logger.warning(f"AI response invalid (attempt {attempt + 1}/{MAX_RETRIES + 1}): {validation_msg}")
                    
            except Exception as e:
                last_error = str(e)
                logger.error(f"AI call failed (attempt {attempt + 1}/{MAX_RETRIES + 1}): {e}")
        
        # All retries exhausted
        logger.error(f"AI generation failed after {MAX_RETRIES + 1} attempts: {last_error}")
        return AIResponse(
            content="",
            provider="none",
            success=False,
            error=f"Max retries exceeded: {last_error}"
        )
    
    def generate_statistical(self, 
                            data_summary: str, 
                            statistics: str) -> AIResponse:
        """Génère une interprétation des statistiques descriptives"""
        return self.generate(
            PromptTemplate.STATISTICAL,
            {"data_summary": data_summary, "statistics": statistics}
        )
    
    def generate_zero_scores(self,
                            zero_scores_data: str,
                            n_students: int) -> AIResponse:
        """Génère une interprétation des scores zéro"""
        return self.generate(
            PromptTemplate.ZERO_SCORES,
            {"zero_scores_data": zero_scores_data, "n_students": n_students}
        )
    
    def generate_correlation(self,
                            correlation_data: str,
                            significant_correlations: str) -> AIResponse:
        """Génère une interprétation des corrélations"""
        return self.generate(
            PromptTemplate.CORRELATION,
            {"correlation_data": correlation_data, 
             "significant_correlations": significant_correlations}
        )
    
    def generate_reliability(self, reliability_data: str) -> AIResponse:
        """Génère une interprétation de la fiabilité"""
        return self.generate(
            PromptTemplate.RELIABILITY,
            {"reliability_data": reliability_data}
        )
    
    def generate_school_comparison(self,
                                   school_data: str,
                                   statistical_tests: str,
                                   highlights: str) -> AIResponse:
        """Génère une interprétation de la comparaison inter-écoles"""
        return self.generate(
            PromptTemplate.SCHOOL_COMPARISON,
            {"school_data": school_data,
             "statistical_tests": statistical_tests,
             "highlights": highlights}
        )
    
    def generate_gender_effect(self,
                              gender_data: str,
                              statistical_tests: str,
                              effect_sizes: str) -> AIResponse:
        """Génère une interprétation de l'effet genre"""
        return self.generate(
            PromptTemplate.GENDER_EFFECT,
            {"gender_data": gender_data,
             "statistical_tests": statistical_tests,
             "effect_sizes": effect_sizes}
        )
    
    def generate_international(self,
                              benchmark_data: str,
                              benchmark_achievement: str) -> AIResponse:
        """Génère une interprétation des benchmarks internationaux"""
        return self.generate(
            PromptTemplate.INTERNATIONAL,
            {"benchmark_data": benchmark_data,
             "benchmark_achievement": benchmark_achievement}
        )
    
    def generate_language_effect(self,
                                language_data: str,
                                statistical_tests: str,
                                language_mismatch: str) -> AIResponse:
        """Génère une interprétation de l'effet langue"""
        return self.generate(
            PromptTemplate.LANGUAGE_EFFECT,
            {"language_data": language_data,
             "statistical_tests": statistical_tests,
             "language_mismatch": language_mismatch}
        )
    
    def generate_synthesis(self, all_findings: str) -> AIResponse:
        """Génère une synthèse exécutive"""
        return self.generate(
            PromptTemplate.SYNTHESIS,
            {"all_findings": all_findings},
            max_tokens=3000
        )
    
    def clear_cache(self):
        """Vide le cache"""
        self._cache.clear()


# ==================== UI COMPONENT ====================

def render_ai_interpretation_section(
    ai_service: CrossAIService,
    template: PromptTemplate,
    data: Dict[str, Any],
    language: str = "en"
) -> Optional[str]:
    """
    Affiche la section d'interprétation AI dans l'UI.
    
    Returns:
        Le texte d'interprétation généré, ou None
    """
    labels = {
        "en": {
            "title": "[AI] AI Interpretation",
            "generate": "Generate AI Analysis",
            "generating": "Generating analysis...",
            "provider": "Provider",
            "no_ai": "No AI provider configured",
            "error": "Error generating interpretation"
        },
        "fr": {
            "title": "[AI] Interprétation IA",
            "generate": "Générer l'analyse IA",
            "generating": "Génération de l'analyse...",
            "provider": "Fournisseur",
            "no_ai": "Aucun fournisseur IA configuré",
            "error": "Erreur lors de la génération"
        },
        "ar": {
            "title": "[AI] تفسير الذكاء الاصطناعي",
            "generate": "إنشاء تحليل AI",
            "generating": "جاري إنشاء التحليل...",
            "provider": "المزود",
            "no_ai": "لم يتم تكوين مزود AI",
            "error": "خطأ في إنشاء التفسير"
        }
    }
    
    t = labels.get(language, labels["en"])
    
    st.markdown(f"### {t['title']}")
    
    if not ai_service.is_available:
        st.warning(t["no_ai"])
        return None
    
    # Session state key
    state_key = f"ai_interpretation_{template.value}"
    
    # Check if already generated
    if state_key in st.session_state:
        st.markdown(st.session_state[state_key])
        return st.session_state[state_key]
    
    # Generate button
    if st.button(f"[GO] {t['generate']}", key=f"btn_{state_key}"):
        with st.spinner(t["generating"]):
            response = ai_service.generate(template, data)
            
            if response.success:
                st.session_state[state_key] = response.content
                st.markdown(response.content)
                st.caption(f"{t['provider']}: {response.provider}")
                return response.content
            else:
                st.error(f"{t['error']}: {response.error}")
                return None
    
    return None


# ==================== SINGLETON ====================

@st.cache_resource
def get_cross_ai_service(language: str = "en") -> CrossAIService:
    """Retourne une instance singleton du CrossAIService"""
    return CrossAIService(language)
