# Report Intent Detection Fix

## Issue
Users were seeing "No SQL data available for report" error when asking questions like:
```
"Total Annual Recharge by District in Maharashtra (2023)"
```

The system was incorrectly routing these to the Report agent instead of the SQL agent.

## Root Cause
The intent detection was classifying data-specific queries as "report" intent when they should be "sql" intent. The workflow requires:
1. **First**: Query data with SQL agent → stores results
2. **Then**: Generate report from stored data

## Solution Implemented

### 1. Updated Gemini Intent Detection (`orchestrator/router.py`)
Added explicit rules in the prompt:
```python
IMPORTANT RULES:
1. If input mentions specific data (districts, states, years, recharge, etc.), 
   classify as 'sql' even if it mentions 'report'
2. Only classify as 'report' for pure report requests without data context 
   (e.g., 'generate report', 'create pdf')
3. If user asks for data AND wants a report, classify as 'sql' first
```

Added example:
```
Input: 'Total Annual Recharge by District in Maharashtra (2023)'
Output: {"intent": "sql", "parameters": {"question": "..."}}
```

### 2. Enhanced Fallback Regex (`orchestrator/router.py`)
Updated fallback intent detection to prioritize data keywords:
```python
has_data_keywords = bool(re.search(r'\b(show|get|find|list|total|count|...|by|in)\b'))
has_report_keywords = bool(re.search(r'\b(report|pdf|generate)\b'))

# Data keywords take precedence
if has_data_keywords:
    return {'intent': 'sql', 'parameters': {'question': message}}
```

### 3. Improved Error Message (`agents/report_agent.py`)
Made the error message more helpful:
```
❌ No Data Available for Report

To generate a report, please follow these steps:
1. First, ask a question about your data
2. Review the results and chart
3. Then request: "Generate report" or "Create PDF"

💡 Tip: You can also pin the chart to your dashboard!
```

## Correct Workflow

### ✅ Proper Usage:
```
User: "Show me total annual recharge by district in Maharashtra"
Bot: [Displays data table and chart] + Pin option

User: "Generate report"
Bot: [Creates PDF from stored data]
```

### ❌ Previous Issue:
```
User: "Total Annual Recharge by District in Maharashtra (2023)"
Bot: ❌ No data available for report (WRONG - routed to report agent)
```

### ✅ Now Fixed:
```
User: "Total Annual Recharge by District in Maharashtra (2023)"
Bot: [Queries database, shows results and chart] ✓
```

## Intent Classification Examples

| User Input | Intent | Reason |
|------------|--------|--------|
| "Show districts by recharge" | `sql` | Data query |
| "Total recharge in Maharashtra 2023" | `sql` | Specific data request |
| "Get groundwater data" | `sql` | Data retrieval |
| "Generate report" | `report` | Pure report request |
| "Create PDF" | `report` | Export previous results |
| "Export to PDF" | `report` | Export command |
| "Draft email to manager" | `email` | Email generation |

## Testing
Test the fix with these inputs:

1. ✅ **Should route to SQL:**
   - "Total Annual Recharge by District in Maharashtra (2023)"
   - "Show me extraction data for Punjab"
   - "List all districts with high recharge"

2. ✅ **Should route to Report:**
   - "Generate report"
   - "Create PDF"
   - "Export to PDF"
   - "Download report"

## Files Modified
1. `orchestrator/router.py` - Enhanced intent detection
2. `agents/report_agent.py` - Improved error messaging

## Benefits
- ✅ Users can directly ask data questions without confusion
- ✅ Clear workflow guidance when reports are requested prematurely
- ✅ Better intent classification with both Gemini and regex fallback
- ✅ Helpful error messages guide users to correct workflow
