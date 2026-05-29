from fastapi import FastAPI, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime, timezone
from typing import Optional
from job_models import engine, Job, generate_job_id
from anthropic import Anthropic
from dotenv import load_dotenv
import httpx
import os

load_dotenv()

app = FastAPI(title="Document Processing Pipeline")
client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))


# --- Pydantic schemas ---

class SummariseRequest(BaseModel):
    text: str
    focus: Optional[str] = None
    webhook_url: Optional[str] = None


class ExtractRequest(BaseModel):
    text: str
    fields: list[str]
    webhook_url: Optional[str] = None


class EvaluateRequest(BaseModel):
    document: str
    criteria: list[str]
    webhook_url: Optional[str] = None


# --- Background task processors ---

async def send_webhook(webhook_url: str, job_id: str, status: str, result: dict):
    """Send result to webhook URL when job completes."""
    try:
        async with httpx.AsyncClient() as http:
            await http.post(webhook_url, json={
                "job_id": job_id,
                "status": status,
                "result": result
            }, timeout=10)
    except Exception as e:
        print(f"Webhook delivery failed for {job_id}: {e}")


def process_summarise(job_id: str, text: str, focus: Optional[str], webhook_url: Optional[str]):
    """Background task: summarise a document using Claude."""
    with Session(engine) as session:
        job = session.get(Job, job_id)
        job.status = "running"
        session.commit()

    try:
        focus_instruction = f"Focus particularly on: {focus}." if focus else ""

        response = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=1000,
            messages=[{
                "role": "user",
                "content": f"""Summarise the following document clearly and concisely.
{focus_instruction}

Document:
{text}

Provide:
1. A 2-3 sentence executive summary
2. Key points (bullet points)
3. Any action items or deadlines mentioned"""
            }]
        )

        result = {
            "summary": response.content[0].text,
            "input_length": len(text),
            "model": "claude-opus-4-5"
        }

        with Session(engine) as session:
            job = session.get(Job, job_id)
            job.status = "completed"
            job.result = result
            job.completed_at = datetime.now(timezone.utc)
            session.commit()

        if webhook_url:
            import asyncio
            asyncio.run(send_webhook(webhook_url, job_id, "completed", result))

    except Exception as e:
        with Session(engine) as session:
            job = session.get(Job, job_id)
            job.status = "failed"
            job.error = str(e)
            job.completed_at = datetime.now(timezone.utc)
            session.commit()


def process_extract(job_id: str, text: str, fields: list[str], webhook_url: Optional[str]):
    """Background task: extract specific fields from a document."""
    with Session(engine) as session:
        job = session.get(Job, job_id)
        job.status = "running"
        session.commit()

    try:
        fields_list = "\n".join([f"- {f}" for f in fields])

        response = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=1000,
            messages=[{
                "role": "user",
                "content": f"""Extract the following fields from the document below.
Return ONLY a JSON object with the field names as keys.
If a field is not found, use null as the value.

Fields to extract:
{fields_list}

Document:
{text}

Return only valid JSON, no explanation."""
            }]
        )

        import json
        raw = response.content[0].text.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        extracted = json.loads(raw)

        result = {
            "extracted_fields": extracted,
            "fields_requested": fields,
            "model": "claude-opus-4-5"
        }

        with Session(engine) as session:
            job = session.get(Job, job_id)
            job.status = "completed"
            job.result = result
            job.completed_at = datetime.now(timezone.utc)
            session.commit()

        if webhook_url:
            import asyncio
            asyncio.run(send_webhook(webhook_url, job_id, "completed", result))

    except Exception as e:
        with Session(engine) as session:
            job = session.get(Job, job_id)
            job.status = "failed"
            job.error = str(e)
            job.completed_at = datetime.now(timezone.utc)
            session.commit()


def process_evaluate(job_id: str, document: str, criteria: list[str], webhook_url: Optional[str]):
    """Background task: evaluate a document against criteria."""
    with Session(engine) as session:
        job = session.get(Job, job_id)
        job.status = "running"
        session.commit()

    try:
        criteria_list = "\n".join([f"- {c}" for c in criteria])

        response = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=1500,
            messages=[{
                "role": "user",
                "content": f"""Evaluate the following document against each criterion below.
For each criterion, provide:
- score: 1-10
- verdict: pass or fail
- reasoning: one sentence explanation

Return ONLY a JSON object where each key is the criterion name.

Criteria:
{criteria_list}

Document:
{document}

Return only valid JSON, no explanation."""
            }]
        )

        import json
        raw = response.content[0].text.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        evaluation = json.loads(raw)

        scores = [v.get("score", 0)
                  for v in evaluation.values() if isinstance(v, dict)]
        overall_score = round(sum(scores) / len(scores), 1) if scores else 0

        result = {
            "evaluation": evaluation,
            "overall_score": overall_score,
            "criteria_count": len(criteria),
            "model": "claude-opus-4-5"
        }

        with Session(engine) as session:
            job = session.get(Job, job_id)
            job.status = "completed"
            job.result = result
            job.completed_at = datetime.now(timezone.utc)
            session.commit()

        if webhook_url:
            import asyncio
            asyncio.run(send_webhook(webhook_url, job_id, "completed", result))

    except Exception as e:
        with Session(engine) as session:
            job = session.get(Job, job_id)
            job.status = "failed"
            job.error = str(e)
            job.completed_at = datetime.now(timezone.utc)
            session.commit()


# --- API Endpoints ---

@app.post("/jobs/summarise")
def submit_summarise(data: SummariseRequest, background_tasks: BackgroundTasks):
    """Submit a document summarisation job. Returns job ID immediately."""
    job_id = generate_job_id()

    with Session(engine) as session:
        job = Job(
            id=job_id,
            task="summarise",
            input={"text": data.text, "focus": data.focus},
            webhook_url=data.webhook_url
        )
        session.add(job)
        session.commit()

    background_tasks.add_task(
        process_summarise, job_id, data.text, data.focus, data.webhook_url
    )

    return {
        "job_id": job_id,
        "status": "pending",
        "message": "Job submitted. Poll GET /jobs/{job_id} for results."
    }


@app.post("/jobs/extract")
def submit_extract(data: ExtractRequest, background_tasks: BackgroundTasks):
    """Submit a field extraction job. Returns job ID immediately."""
    job_id = generate_job_id()

    with Session(engine) as session:
        job = Job(
            id=job_id,
            task="extract",
            input={"text": data.text, "fields": data.fields},
            webhook_url=data.webhook_url
        )
        session.add(job)
        session.commit()

    background_tasks.add_task(
        process_extract, job_id, data.text, data.fields, data.webhook_url
    )

    return {
        "job_id": job_id,
        "status": "pending",
        "message": "Job submitted. Poll GET /jobs/{job_id} for results."
    }


@app.post("/jobs/evaluate")
def submit_evaluate(data: EvaluateRequest, background_tasks: BackgroundTasks):
    """Submit a document evaluation job. Returns job ID immediately."""
    job_id = generate_job_id()

    with Session(engine) as session:
        job = Job(
            id=job_id,
            task="evaluate",
            input={"document": data.document, "criteria": data.criteria},
            webhook_url=data.webhook_url
        )
        session.add(job)
        session.commit()

    background_tasks.add_task(
        process_evaluate, job_id, data.document, data.criteria, data.webhook_url
    )

    return {
        "job_id": job_id,
        "status": "pending",
        "message": "Job submitted. Poll GET /jobs/{job_id} for results."
    }


@app.get("/jobs/{job_id}")
def get_job_status(job_id: str):
    """Poll this endpoint to check job status and get results."""
    with Session(engine) as session:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        return {
            "job_id": job.id,
            "status": job.status,
            "task": job.task,
            "result": job.result,
            "error": job.error,
            "created_at": job.created_at,
            "completed_at": job.completed_at
        }


@app.get("/jobs")
def list_jobs():
    """List all jobs and their statuses."""
    with Session(engine) as session:
        jobs = session.query(Job).order_by(Job.created_at.desc()).all()
        return [
            {
                "job_id": j.id,
                "status": j.status,
                "task": j.task,
                "created_at": j.created_at,
                "completed_at": j.completed_at
            }
            for j in jobs
        ]


@app.delete("/jobs/{job_id}")
def delete_job(job_id: str):
    """Delete a job record."""
    with Session(engine) as session:
        job = session.get(Job, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        session.delete(job)
        session.commit()
        return {"message": f"Job {job_id} deleted"}


@app.get("/health")
def health():
    """Public health check."""
    return {"status": "ok", "message": "Pipeline API is running"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8007)
