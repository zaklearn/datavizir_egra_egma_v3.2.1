# DataVizir EGRA/EGMA v3.2.1

## Changelog v3.2.1
- **D5**: AI Validation + Retry (MAX_RETRIES=2, hallucination detection, relevance keywords)
- **B1**: Select All/Clear All buttons removed (non-functional with multiselect key)
- **D3**: Memory buffer gc.collect() after heavy processing (Word/Excel exports, Cronbach analysis)

## Census-Adapted Educational Assessment Analytics

### Version 3.1 - All Fixes Applied

---

## Changes from v3.0.1

### Critical Fixes
- **A2**: PyArrow error fixed - np.nan instead of "N/A" strings
- **A3**: Infinite loop fixed - no st.rerun() in exports
- **A4**: SKIPPED values handled - pd.to_numeric coercion

### Removed Features
- **B1**: Select All/Clear All buttons (non-functional)
- **B2**: Excel in individual modules (Master Report only)
- **B3**: Emojis removed

### New Features
- **D1**: School filter in modules 7,10,12,13
- **D2**: JSON Cronbach export
- **D3**: Memory buffer cleanup
- **D4**: Extended logging
- **D5**: AI response validation
- **D6**: Evaluation type detection

### Master Report
- **E1**: Improved structure
- **E2**: Academic references

---

## Installation

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Census Metrics

- Population parameters: μ, σ (ddof=0)
- Effect sizes: Cohen's d, Eta²
- UNESCO GPI, World Bank Learning Poverty
- RTI Classification

---

*DataVizir v3.1 - February 2026*
