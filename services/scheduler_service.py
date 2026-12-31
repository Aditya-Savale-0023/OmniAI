"""
Scheduler Service — APScheduler-based recurring report generation and email delivery.
Supports both pre-written SQL and natural language queries (txt2sql via Vanna at runtime).
"""

import logging
from datetime import datetime
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from config import settings
from core.llm import gemini_model
from core.exceptions import NotFoundError
from models.schedule import ScheduledReport

logger = logging.getLogger(__name__)

# APScheduler instance
_scheduler = None


def get_scheduler():
    """Get or create the APScheduler instance."""
    global _scheduler
    if _scheduler is None:
        from apscheduler.schedulers.asyncio import AsyncIOScheduler
        _scheduler = AsyncIOScheduler()
        logger.info("APScheduler created")
    return _scheduler


def start_scheduler():
    """Start the scheduler (call at app startup)."""
    scheduler = get_scheduler()
    if not scheduler.running:
        scheduler.start()
        logger.info("APScheduler started")


def stop_scheduler():
    """Stop the scheduler (call at app shutdown)."""
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        logger.info("APScheduler stopped")


# ---- Cron → next_run_at computation ----

def _compute_next_run(cron_expression: str) -> Optional[datetime]:
    """Compute the next fire time from a cron expression."""
    try:
        from croniter import croniter
        cron = croniter(cron_expression, datetime.now())
        return cron.get_next(datetime)
    except ImportError:
        # Fallback: use APScheduler's trigger to compute
        try:
            from apscheduler.triggers.cron import CronTrigger
            parts = cron_expression.split()
            if len(parts) != 5:
                return None
            minute, hour, day, month, day_of_week = parts
            trigger = CronTrigger(
                minute=minute, hour=hour, day=day,
                month=month, day_of_week=day_of_week,
            )
            return trigger.get_next_fire_time(None, datetime.now())
        except Exception:
            return None
    except Exception:
        return None


# ---- NLP Parsing ----

async def parse_natural_schedule(description: str) -> dict:
    """Use Gemini to convert natural language to schedule config with SQL, cron, email, etc."""
    prompt = (
        "Extract scheduling details from this request. Return a JSON object with these fields:\n"
        "- cron_expression: standard cron (minute hour day_of_month month day_of_week)\n"
        "- query_text: the data question in plain English (what the user wants to know)\n"
        "- sql_query: if possible, the SQL query to run (otherwise empty string)\n"
        "- recipient_email: email to send results to (empty string if not mentioned)\n"
        "- report_title: a short report title\n"
        "- name: a short name for this schedule\n\n"
        "Examples:\n"
        '- "Email daily sales report to bob@co.com at 9am"\n'
        '  → {"cron_expression": "0 9 * * *", "query_text": "total sales summary", "sql_query": "", '
        '"recipient_email": "bob@co.com", "report_title": "Daily Sales Report", "name": "Daily Sales Report"}\n'
        '- "All districts and their recharge for Maharashtra 2023 daily at 13:06 to satchal@gmail.com"\n'
        '  → {"cron_expression": "6 13 * * *", "query_text": "all districts and their total annual recharge for Maharashtra 2023", '
        '"sql_query": "", "recipient_email": "satchal@gmail.com", "report_title": "Maharashtra 2023 District Recharge Report", '
        '"name": "Maharashtra Recharge Daily"}\n\n'
        f"Request: {description}\n\n"
        "Return ONLY valid JSON:"
    )

    try:
        import json
        response = gemini_model.generate_content(prompt)
        text = response.text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        return json.loads(text.strip())
    except Exception as e:
        logger.error(f"Schedule parsing failed: {e}")
        return {}


# ---- CRUD ----

async def create_schedule(
    name: str,
    cron_expression: str,
    recipient_email: str,
    report_title: str,
    db: AsyncSession,
    query_text: str = "",
    sql_query: str = "",
) -> dict:
    """Create a new scheduled report job."""
    next_run = _compute_next_run(cron_expression)

    schedule = ScheduledReport(
        name=name,
        query_text=query_text or None,
        sql_query=sql_query or None,
        cron_expression=cron_expression,
        recipient_email=recipient_email,
        report_title=report_title,
        is_active=True,
        next_run_at=next_run,
    )
    db.add(schedule)
    await db.flush()

    # Register with APScheduler
    _register_job(schedule)

    logger.info(f"Schedule created: {schedule.id} — {name} ({cron_expression}), next run: {next_run}")
    return _schedule_to_dict(schedule)


async def list_schedules(db: AsyncSession) -> list[dict]:
    """List all scheduled reports."""
    stmt = select(ScheduledReport).order_by(ScheduledReport.created_at.desc())
    result = await db.execute(stmt)
    schedules = result.scalars().all()

    # Refresh next_run_at for active schedules
    output = []
    for s in schedules:
        if s.is_active:
            computed = _compute_next_run(s.cron_expression)
            if computed and computed != s.next_run_at:
                s.next_run_at = computed
        output.append(_schedule_to_dict(s))

    return output


async def get_schedule(schedule_id: str, db: AsyncSession) -> dict:
    """Get a specific schedule."""
    schedule = await db.get(ScheduledReport, schedule_id)
    if not schedule:
        raise NotFoundError("Schedule")
    return _schedule_to_dict(schedule)


async def update_schedule(schedule_id: str, updates: dict, db: AsyncSession) -> dict:
    """Update a schedule."""
    schedule = await db.get(ScheduledReport, schedule_id)
    if not schedule:
        raise NotFoundError("Schedule")

    for field in ("name", "query_text", "sql_query", "cron_expression", "recipient_email", "report_title", "is_active"):
        if field in updates and updates[field] is not None:
            setattr(schedule, field, updates[field])

    # Recompute next_run_at
    if "cron_expression" in updates:
        schedule.next_run_at = _compute_next_run(schedule.cron_expression)

    # Re-register job
    _unregister_job(schedule.id)
    if schedule.is_active:
        _register_job(schedule)

    return _schedule_to_dict(schedule)


async def delete_schedule(schedule_id: str, db: AsyncSession) -> bool:
    """Delete a schedule."""
    schedule = await db.get(ScheduledReport, schedule_id)
    if not schedule:
        return False
    _unregister_job(schedule.id)
    await db.delete(schedule)
    return True


async def toggle_schedule(schedule_id: str, db: AsyncSession) -> dict:
    """Toggle schedule active/inactive."""
    schedule = await db.get(ScheduledReport, schedule_id)
    if not schedule:
        raise NotFoundError("Schedule")

    schedule.is_active = not schedule.is_active

    _unregister_job(schedule.id)
    if schedule.is_active:
        schedule.next_run_at = _compute_next_run(schedule.cron_expression)
        _register_job(schedule)
    else:
        schedule.next_run_at = None

    return _schedule_to_dict(schedule)


# ---- APScheduler job registration ----

def _register_job(schedule: ScheduledReport):
    """Register a cron job with APScheduler."""
    try:
        scheduler = get_scheduler()
        parts = schedule.cron_expression.split()
        if len(parts) != 5:
            logger.error(f"Invalid cron: {schedule.cron_expression}")
            return

        minute, hour, day, month, day_of_week = parts

        scheduler.add_job(
            _execute_scheduled_report,
            "cron",
            id=f"schedule_{schedule.id}",
            minute=minute,
            hour=hour,
            day=day,
            month=month,
            day_of_week=day_of_week,
            args=[schedule.id, schedule.query_text or "", schedule.sql_query or "",
                  schedule.recipient_email, schedule.report_title],
            replace_existing=True,
        )
        logger.info(f"Job registered: schedule_{schedule.id}")
    except Exception as e:
        logger.error(f"Failed to register job: {e}")


def _unregister_job(schedule_id: str):
    """Remove a job from APScheduler."""
    try:
        scheduler = get_scheduler()
        job_id = f"schedule_{schedule_id}"
        if scheduler.get_job(job_id):
            scheduler.remove_job(job_id)
    except Exception:
        pass


# ---- Job execution ----

async def _execute_scheduled_report(
    schedule_id: str, query_text: str, sql_query: str,
    recipient_email: str, report_title: str
):
    """
    Execute a scheduled report:
    1. If sql_query exists → run it directly
    2. If only query_text → use Vanna txt2sql to generate SQL first
    3. Generate chart image from data
    4. Build PDF with chart + data table → email
    """
    try:
        logger.info(f"Executing scheduled report: {schedule_id}")

        import os
        import pandas as pd
        import plotly.io as pio
        from services.sql_service import _get_vanna, execute_query, _generate_charts, _create_fallback_chart
        from services.report_service import _build_pdf
        from services.email_service import send_email_direct

        # Get the data — either use stored SQL or generate from NL query via Vanna
        data = None
        actual_sql = sql_query
        result_df = None
        chart_config = None

        if sql_query:
            # Direct SQL execution
            vn = _get_vanna()
            result_df = vn.run_sql(sql_query)
            if result_df is not None and not result_df.empty:
                data = result_df.to_dict(orient="records")
        elif query_text:
            # Use the txt2sql agent (Vanna) to generate & run the query
            logger.info(f"Schedule {schedule_id}: Using txt2sql for '{query_text[:50]}...'")
            result = await execute_query(query_text)
            if result.get("status") == "success":
                data = result.get("data", [])
                actual_sql = result.get("sql", "")
                chart_config = result.get("chart_config")
                # Reconstruct DataFrame for chart generation if needed
                if data:
                    result_df = pd.DataFrame(data)
            else:
                logger.warning(f"Schedule {schedule_id}: txt2sql failed: {result.get('error')}")
                return
        else:
            logger.warning(f"Schedule {schedule_id}: no query_text or sql_query")
            return

        if not data:
            logger.warning(f"Scheduled report {schedule_id}: no data returned")
            return

        # ---- Generate chart image for the PDF ----
        chart_path = None
        try:
            os.makedirs("reports/charts", exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            chart_path_png = f"reports/charts/schedule_{schedule_id}_{timestamp}.png"

            if result_df is not None and not result_df.empty and len(result_df) > 0:
                vn = _get_vanna()
                question_text = query_text or report_title

                # Generate chart using the same logic as the interactive query
                _, charts_list = _generate_charts(vn, question_text, actual_sql, result_df)

                if not charts_list:
                    # Try fallback chart
                    fig = _create_fallback_chart(result_df, question_text)
                    if fig:
                        charts_list = [{"title": question_text[:80], "config": None, "fig": fig}]

                if charts_list:
                    import plotly.graph_objects as go
                    import json

                    # Get the first chart config and rebuild figure
                    chart_entry = charts_list[0]
                    config = chart_entry.get("config")

                    if config:
                        fig = go.Figure(config)
                    elif chart_entry.get("fig"):
                        fig = chart_entry["fig"]
                    else:
                        fig = None

                    if fig:
                        # Light theme for PDF readability
                        fig.update_layout(
                            height=400,
                            width=700,
                            paper_bgcolor="white",
                            plot_bgcolor="#f8fafc",
                            font=dict(color="#1e293b", size=11),
                            title=dict(font=dict(size=14, color="#6366f1")),
                            margin=dict(l=60, r=40, t=60, b=60),
                        )

                        # Try to export as image
                        try:
                            pio.write_image(fig, chart_path_png, format="png", scale=2)
                            chart_path = chart_path_png
                            logger.info(f"Chart image saved: {chart_path}")
                        except Exception as img_err:
                            logger.warning(f"Chart image export failed (kaleido may not be installed): {img_err}")
                            # Fallback: try saving as HTML and converting
                            try:
                                html_path = chart_path_png.replace(".png", ".html")
                                fig.write_html(html_path, include_plotlyjs="cdn")
                                logger.info(f"Chart saved as HTML fallback: {html_path}")
                            except Exception:
                                pass
        except Exception as chart_err:
            logger.warning(f"Chart generation for schedule {schedule_id} failed: {chart_err}")

        # Generate PDF with chart
        pdf_path = _build_pdf(
            title=report_title,
            summary=f"Automated report generated on {datetime.now().strftime('%B %d, %Y')}",
            data=data,
            sql=actual_sql,
            chart_path=chart_path,
        )

        if pdf_path:
            # Send email
            send_email_direct(
                to_email=recipient_email,
                subject=f"📊 {report_title} — {datetime.now().strftime('%B %d, %Y')}",
                body=f"Hi,\n\nPlease find the attached scheduled report: {report_title}.\n\nThis is an automated report from OmniAI.\n\nBest regards,\nOmniAI",
                attachments=[pdf_path],
            )
            logger.info(f"Scheduled report {schedule_id} sent to {recipient_email}")

            # Clean up chart image
            if chart_path and os.path.exists(chart_path):
                try:
                    os.remove(chart_path)
                except Exception:
                    pass

    except Exception as e:
        logger.error(f"Scheduled report execution failed: {e}")


def _schedule_to_dict(s: ScheduledReport) -> dict:
    return {
        "id": s.id,
        "name": s.name,
        "query_text": s.query_text,
        "sql_query": s.sql_query,
        "cron_expression": s.cron_expression,
        "recipient_email": s.recipient_email,
        "report_title": s.report_title,
        "is_active": s.is_active,
        "last_run_at": s.last_run_at,
        "next_run_at": s.next_run_at,
        "created_at": s.created_at,
    }
