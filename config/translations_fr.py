# ==================================================
# config/translations_fr.py - French translations
# ==================================================

translations = {
    # App
    "app_title": "Analyse des Évaluations Éducatives",
    "nav_title": "Navigation",
    "select_analysis": "Sélectionner le type d'analyse",
    "language_selector": "Choisir la langue",
    
    # Upload
    "upload_file": "Charger un fichier de données",
    "upload_help": "Formats supportés: CSV, Excel, JSON, Stata DTA",
    "upload_info": "Veuillez charger un fichier pour commencer l'analyse",
    "upload_success": "Fichier chargé avec succès:",
    "loading_data": "Chargement des données...",
    "select_sheet": "Sélectionner la feuille",
    "select_encoding": "Encodage",
    "select_separator": "Séparateur",
    "rows_count": "Nombre de lignes",
    "columns_count": "Nombre de colonnes",
    "show_preview": "Afficher un aperçu",
    "show_dtypes": "Types de colonnes",
    "loaded_data_section": "Données chargées",
    
    # Analysis titles
    "analysis1_title": "Vue d'ensemble statistique",
    "analysis2_title": "Analyse des scores zéro",
    "analysis5_title": "Analyse des corrélations",
    "analysis6_title": "Fiabilité des tests (Alpha de Cronbach)",
    "analysis7_title": "Analyse de la performance scolaire",
    "analysis10_title": "Analyse de l'effet du genre",
    "analysis12_title": "Comparaison aux standards internationaux",
    "analysis13_title": "Comparaison par langue d'enseignement",
    "synthesis_title": "Rapport de Synthèse Global",
    
    # Variables
    "select_variables": "Sélectionner les variables",
    "egra_variables": "Variables EGRA:",
    "egma_variables": "Variables EGMA:",
    "columns_of_interest": {
        "clpm": "Lettres correctes par minute",
        "phoneme": "Conscience phonémique",
        "sound_word": "Mots correctement lus",
        "cwpm": "Mots corrects par minute",
        "listening": "Compréhension orale",
        "orf": "Fluidité de lecture orale",
        "comprehension": "Compréhension de lecture",
        "number_id": "Identification des nombres",
        "discrimin": "Discrimination des nombres",
        "missing_number": "Nombre manquant",
        "addition": "Addition",
        "subtraction": "Soustraction",
        "problems": "Problèmes"
    },
    
    # Statistics
    "table_statistics": "Statistiques descriptives",
    "mean_score": "Score moyen",
    "median_score": "Score médian",
    "std_dev": "Écart-type",
    "mean_scores_chart": "Scores moyens par variable",
    
    # Zero scores
    "zero_scores_chart_title": "Pourcentage d'élèves avec score zéro par tâche",
    "acceptable_threshold": "Acceptable",
    "concerning_threshold": "Préoccupant",
    "critical_threshold": "Critique",
    
    # Correlation
    "correlation_matrix": "Matrice de corrélation",
    
    # School
    "school_comparison_chart": "Comparaison des performances scolaires",
    
    # Gender
    "gender_gap_chart": "Écart de genre par variable",
    
    # International
    "international_chart": "Performance vs Benchmarks internationaux",
    
    # Language
    "language_comparison_chart": "Performance par langue d'enseignement",
    
    # Synthesis
    "synthesis_info": "Ce module consolide toutes les analyses dans un rapport complet avec insights IA.",
    "include_ai_synthesis": "Inclure la synthèse IA croisée",
    "export_format": "Format d'export",
    "generate_synthesis": "Générer la synthèse",
    "key_metrics": "Métriques clés",
    "download_reports": "Télécharger les rapports",
    "synthesis_complete": "Rapport de synthèse généré avec succès!",
    "no_ai_configured": "Aucun provider IA configuré. Le rapport sera généré sans synthèse IA.",
    
    # Export
    "export_csv": "Télécharger CSV",
    "export_excel": "Télécharger Excel",
    "export_word": "Exporter en Word",
    "download_word": "Télécharger le rapport Word",
    
    # Errors
    "no_assessment_columns": "Aucune colonne d'évaluation trouvée dans les données.",
    "warning_select_variable": "Veuillez sélectionner au moins une variable à analyser.",
    
    # AI
    "generate_interpretation": "Générer l'interprétation IA",
    "generating_interpretation": "Génération de l'interprétation...",
    
    # Report
    "report_title": "Rapport d'analyse",
    "executive_summary": "Résumé exécutif",
    "key_findings": "Résultats clés",
    "recommendations": "Recommandations",
}
