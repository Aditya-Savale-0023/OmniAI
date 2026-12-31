"""
SQL Service — Wraps Vanna.ai with proper lifecycle management.
Generates SQL from natural language, executes queries, and produces chart configs.
"""

import os
import json
import time
import logging
from datetime import datetime
from typing import Optional

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio

from config import settings
from core.llm import gemini_model

logger = logging.getLogger(__name__)

# --- Vanna Singleton ---
_vanna_instance = None
_vanna_initialized = False


def _get_vanna():
    """Get or create the Vanna instance (lazy singleton)."""
    global _vanna_instance
    if _vanna_instance is None:
        from vanna.vannadb import VannaDB_VectorStore
        from vanna.google import GoogleGeminiChat

        class OmniVanna(VannaDB_VectorStore, GoogleGeminiChat):
            def __init__(self, config=None):
                VannaDB_VectorStore.__init__(
                    self,
                    vanna_model=settings.VANNA_MODEL,
                    vanna_api_key=settings.VANNA_API_KEY,
                    config=config,
                )
                GoogleGeminiChat.__init__(
                    self,
                    config={
                        "api_key": settings.GEMINI_API_KEY,
                        "model_name": settings.GEMINI_MODEL,
                    },
                )

        _vanna_instance = OmniVanna()
        logger.info("Vanna instance created")
    return _vanna_instance


def initialize_vanna():
    """Initialize Vanna: connect to DB and train. Call once at startup."""
    global _vanna_initialized
    if _vanna_initialized:
        return

    vn = _get_vanna()
    db_type = settings.DB_TYPE.lower()

    # Connect to the configured database
    if db_type == "mssql":
        vn.connect_to_mssql(
            odbc_conn_str=settings.mssql_odbc_conn_str,
        )
        logger.info(f"Connected to MSSQL: {settings.MSSQL_SERVER}/{settings.MSSQL_DBNAME}")
        schema_query = (
            f"SELECT * FROM INFORMATION_SCHEMA.COLUMNS "
            f"WHERE TABLE_CATALOG = '{settings.MSSQL_DBNAME}'"
        )
    else:
        vn.connect_to_mysql(
            host=settings.MYSQL_HOST,
            dbname=settings.MYSQL_DBNAME,
            user=settings.MYSQL_USER,
            password=settings.MYSQL_PASSWORD,
            port=settings.MYSQL_PORT,
        )
        logger.info(f"Connected to MySQL: {settings.MYSQL_DBNAME}")
        schema_query = (
            f"SELECT * FROM INFORMATION_SCHEMA.COLUMNS "
            f"WHERE TABLE_SCHEMA = '{settings.MYSQL_DBNAME}'"
        )

    _vanna_initialized = True
    logger.info("Vanna initialized (using pre-trained model, skipping training)")


def _train_compound_examples(vn):
    """Train Vanna with examples of compound/UNION queries for MSSQL."""
    db_type = settings.DB_TYPE.lower()
    if db_type != "mssql":
        return

    examples = [
        {
            "question": "Who are the top 5 and bottom 5 salespersons by sales?",
            "sql": """SELECT * FROM (
    SELECT TOP 5 sp.Name AS SalesPersonName, SUM(so.TotalSOAmount) AS TotalSales, 'Top 5' AS Category
    FROM SalesOrder so JOIN SalesPerson sp ON so.SalesPersonId = sp.Id
    GROUP BY sp.Name ORDER BY TotalSales DESC
) top5
UNION ALL
SELECT * FROM (
    SELECT TOP 5 sp.Name AS SalesPersonName, SUM(so.TotalSOAmount) AS TotalSales, 'Bottom 5' AS Category
    FROM SalesOrder so JOIN SalesPerson sp ON so.SalesPersonId = sp.Id
    GROUP BY sp.Name ORDER BY TotalSales ASC
) bottom5""",
        },
    ]

    try:
        for ex in examples:
            vn.train(question=ex["question"], sql=ex["sql"])
        logger.info(f"Trained Vanna with {len(examples)} compound query examples")
    except Exception as e:
        logger.warning(f"Compound training issue: {e}")


async def _split_compound_question(question: str) -> list[str]:
    """
    Use Gemini to detect if a question contains multiple sub-questions
    and split them out. Returns a list of 1+ sub-questions.
    """
    try:
        prompt = (
            "You analyze user questions about data/databases.\n"
            "If the question asks for MULTIPLE SEPARATE queries (e.g. 'top 5 AND bottom 5', "
            "'sales by region AND by product'), split it into individual sub-questions.\n"
            "If it's a single question, return it as-is.\n\n"
            "Rules:\n"
            "- Only split if truly separate queries are needed\n"
            "- Do NOT split 'top 5 products by sales' (single query)\n"
            "- DO split 'top 5 AND bottom 5 products by sales' (two queries)\n"
            "- DO split 'total sales by region and average order value by month' (two queries)\n"
            "- Return ONLY the sub-questions, one per line, nothing else\n\n"
            f"Question: {question}\n\n"
            "Sub-questions:"
        )
        response = gemini_model.generate_content(prompt)
        lines = [l.strip().lstrip("0123456789.-) ") for l in response.text.strip().split("\n") if l.strip()]
        # Filter out empty lines and numbering artifacts
        lines = [l for l in lines if len(l) > 5]
        if len(lines) <= 1:
            return [question]  # Not compound
        logger.info(f"Compound question split into {len(lines)} sub-questions: {lines}")
        return lines
    except Exception as e:
        logger.warning(f"Compound split failed: {e}")
        return [question]


async def execute_query(question: str, visualize: bool = True) -> dict:
    """
    Convert natural language to SQL, execute, and optionally generate charts.
    Handles compound questions by splitting and running multiple queries.

    Returns:
        dict with: sql, data, text, chart_config, charts, summary, show_table, pin_option
    """
    # Check for compound questions
    sub_questions = await _split_compound_question(question)

    if len(sub_questions) > 1:
        return await _execute_compound_query(sub_questions, visualize)

    return await _execute_single_query(question, visualize)


async def _execute_compound_query(sub_questions: list[str], visualize: bool) -> dict:
    """Execute multiple sub-queries and merge their results."""
    all_data = []
    all_charts = []
    all_sqls = []
    all_summaries = []
    primary_chart = None

    for sq in sub_questions:
        result = await _execute_single_query(sq, visualize)
        if result.get("status") == "success":
            all_data.extend(result.get("data", []))
            all_sqls.append(result.get("sql", ""))
            if result.get("summary"):
                all_summaries.append(result["summary"])
            if result.get("charts"):
                all_charts.extend(result["charts"])
            if not primary_chart and result.get("chart_config"):
                primary_chart = result["chart_config"]

    combined_sql = ";\n\n".join(all_sqls)
    combined_summary = " | ".join(all_summaries) if all_summaries else None

    text = "✅ Compound query executed successfully!\n\n"
    if combined_summary:
        text += f"📝 **Summary:** {combined_summary}\n\n"
    for i, sq in enumerate(sub_questions):
        text += f"📊 **Query {i+1}:** {sq}\n**SQL:** {all_sqls[i] if i < len(all_sqls) else 'N/A'}\n\n"
    text += f"Found {len(all_data)} total result(s) across {len(sub_questions)} queries."

    return {
        "status": "success",
        "text": text,
        "sql": combined_sql,
        "data": all_data,
        "chart_config": primary_chart,
        "charts": all_charts if all_charts else None,
        "summary": combined_summary,
        "show_table": len(all_data) > 0,
        "pin_option": primary_chart is not None,
    }


async def _execute_single_query(question: str, visualize: bool = True) -> dict:
    """
    Convert natural language to SQL, execute, and optionally generate charts.

    Returns:
        dict with: sql, data, text, chart_config, charts, summary, show_table, pin_option
    """
    vn = _get_vanna()

    if not _vanna_initialized:
        try:
            initialize_vanna()
        except Exception as e:
            logger.warning(f"Vanna init fallback: {e}")

    # Generate SQL
    try:
        sql = vn.generate_sql(question=question, allow_llm_to_see_data=True)
    except Exception as e:
        return {"status": "error", "error": f"Failed to generate SQL: {e}", "text": f"❌ Failed to generate SQL: {e}"}

    if not sql:
        return {"status": "error", "error": "Failed to generate SQL", "text": "❌ Could not generate a SQL query for that question."}

    # Clean up: strip markdown fences Vanna sometimes wraps around SQL
    cleaned = sql.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned.lower().startswith("sql"):
            cleaned = cleaned[3:].strip()
        sql = cleaned

    # Validate that Vanna returned actual SQL, not a prose explanation.
    # Real SQL starts with a keyword; if it doesn't, Vanna failed to generate.
    _sql_keywords = ("select", "with", "insert", "update", "delete", "exec", "execute",
                     "create", "alter", "drop", "merge", "set", "declare", "begin", "(")
    if not sql.strip().lower().startswith(_sql_keywords):
        logger.warning(f"Vanna returned non-SQL response: {sql[:200]}")
        return {
            "status": "error",
            "error": "Could not generate a valid SQL query for that question.",
            "text": (
                "❌ I couldn't translate that question into SQL. "
                "This usually means the required tables or columns aren't in the trained schema.\n\n"
                f"🤖 **Vanna's note:** {sql}"
            ),
        }

    logger.info(f"Generated SQL: {sql}")

    # Execute SQL
    try:
        result_df = vn.run_sql(sql)
    except Exception as e:
        return {"status": "error", "error": f"SQL execution failed: {e}", "text": f"❌ SQL execution error: {e}", "sql": sql}

    if result_df is None or result_df.empty:
        return {
            "status": "success",
            "sql": sql,
            "data": [],
            "text": f"✅ Query executed successfully!\n\n📊 **SQL:** {sql}\n\nNo results found.",
            "show_table": False,
        }

    data = result_df.to_dict(orient="records")

    # Generate chart(s)
    chart_config = None
    charts = []

    if visualize and len(result_df) > 0:
        chart_config, charts = _generate_charts(vn, question, sql, result_df)

    # Generate AI summary
    summary = await _generate_summary(question, sql, data)

    # Build response text
    text = "✅ Query executed successfully!\n\n"
    if summary:
        text += f"📝 **Summary:** {summary}\n\n"
    text += f"📊 **SQL:** {sql}\n\nFound {len(data)} result(s)."

    return {
        "status": "success",
        "text": text,
        "sql": sql,
        "data": data,
        "chart_config": chart_config,
        "charts": charts if charts else None,
        "summary": summary,
        "show_table": len(data) > 0,
        "pin_option": chart_config is not None,
    }


def _generate_charts(vn, question: str, sql: str, df: pd.DataFrame) -> tuple:
    """Generate Plotly chart config(s) from query results."""
    primary_config = None
    all_charts = []

    try:
        # Try Vanna's built-in chart generation
        plotly_code = vn.generate_plotly_code(
            question=question,
            sql=sql,
            df_metadata=f"Running df.dtypes gives:\n{df.dtypes}",
        )
        fig = vn.get_plotly_figure(plotly_code=plotly_code, df=df, dark_mode=True)

        if fig is None:
            fig = _create_fallback_chart(df, question)

        if fig:
            fig.update_layout(
                height=450,
                autosize=True,
                margin=dict(l=60, r=40, t=80, b=60),
                paper_bgcolor="#1e293b",
                plot_bgcolor="#0f172a",
                font=dict(color="#e2e8f0"),
            )
            primary_config = json.loads(fig.to_json())
            all_charts.append({"title": question[:80], "config": primary_config})

    except Exception as e:
        logger.warning(f"Vanna chart generation failed: {e}")
        fig = _create_fallback_chart(df, question)
        if fig:
            fig.update_layout(
                height=450,
                autosize=True,
                paper_bgcolor="#1e293b",
                plot_bgcolor="#0f172a",
                font=dict(color="#e2e8f0"),
            )
            primary_config = json.loads(fig.to_json())
            all_charts.append({"title": question[:80], "config": primary_config})

    return primary_config, all_charts


def _create_fallback_chart(df: pd.DataFrame, question: str) -> Optional[go.Figure]:
    """Create a Plotly chart when Vanna fails, based on data structure."""
    if len(df.columns) > 10 or len(df) < 1:
        return None

    numeric_cols = df.select_dtypes(include=["number"]).columns.tolist()
    text_cols = df.select_dtypes(include=["object", "string"]).columns.tolist()

    colors = ["#6366f1", "#8b5cf6", "#a78bfa", "#c4b5fd", "#818cf8", "#4f46e5"]

    if len(text_cols) == 1 and len(numeric_cols) == 1:
        x_col, y_col = text_cols[0], numeric_cols[0]
        df_plot = df.nlargest(20, y_col) if len(df) > 20 else df
        fig = go.Figure(data=[
            go.Bar(x=df_plot[x_col], y=df_plot[y_col], marker=dict(color=colors[0], line=dict(width=0)))
        ])
        fig.update_layout(title=f"{y_col.replace('_', ' ').title()} by {x_col.replace('_', ' ').title()}")
        return fig

    elif len(numeric_cols) >= 2 and len(text_cols) >= 1:
        x_col = text_cols[0]
        df_plot = df.head(15)
        fig = go.Figure()
        for i, col in enumerate(numeric_cols[:4]):
            fig.add_trace(go.Bar(x=df_plot[x_col], y=df_plot[col], name=col.replace("_", " ").title(), marker_color=colors[i % len(colors)]))
        fig.update_layout(barmode="group", title=f"Comparison across {x_col.replace('_', ' ').title()}")
        return fig

    elif len(numeric_cols) == 1:
        y_col = numeric_cols[0]
        fig = go.Figure(data=[go.Bar(y=df.head(20)[y_col], marker=dict(color=colors[0]))])
        fig.update_layout(title=f"{y_col.replace('_', ' ').title()} Distribution")
        return fig

    return None


async def _generate_summary(question: str, sql: str, data: list, max_rows: int = 10) -> Optional[str]:
    """Generate AI summary of query results."""
    if not data:
        return None

    try:
        sample = data[:max_rows]
        data_text = "\n".join(f"{i+1}. {row}" for i, row in enumerate(sample))

        prompt = (
            "You are a data analyst. Provide a concise, insightful 2-3 sentence summary.\n"
            "Focus on key insights, patterns, and specific numbers.\n\n"
            f"Question: {question}\nSQL: {sql}\n"
            f"Results ({len(data)} rows):\n{data_text}\n\n"
            "Summary:"
        )

        response = gemini_model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        logger.error(f"Summary generation failed: {e}")
        return None


# Store last SQL response for report generation
_last_sql_response: dict = {}


def store_last_response(response: dict):
    """Store the latest SQL response for report generation."""
    global _last_sql_response
    _last_sql_response = response


def get_last_response() -> dict:
    """Get the stored SQL response."""
    return _last_sql_response
