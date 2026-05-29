# Phase 3 Project 3: Background Task Pipeline

A document processing pipeline built with FastAPI and PostgreSQL that handles long-running AI tasks asynchronously. Clients submit documents and receive a job ID immediately; processing happens in the background using Claude. Results are stored in PostgreSQL and retrieved by polling.

---

## The Problem It Solves

Processing large documents through an AI model takes 30-60 seconds. A synchronous API would make the client wait the entire time; browsers timeout, users think it crashed, the experience feels broken.

This pipeline fixes that:
- Client submits a document and gets a job ID in milliseconds
- Claude processes the document in the background
- Client polls for the result when ready
- Everything is logged to PostgreSQL with full audit trail

Real use cases: contract review for law firms, loan application screening for SACCOs, insurance claims processing, report summarisation for enterprises.

---

## Features

- **Three task types:**  summarise, extract specific fields, evaluate against criteria
- **Immediate response:**  job ID returned in milliseconds regardless of processing time
- **Background processing:**  Claude runs in the background without blocking the API
- **Polling endpoint:**  clients check job status at their own pace
- **Webhook support:**  optionally receive a callback when the job completes
- **Full audit trail:**  every job stored in PostgreSQL with status, result, timestamps
- **Error handling:**  failed jobs record the error message for debugging

---

## Tech Stack

- **FastAPI:**  web framework with BackgroundTasks
- **PostgreSQL:** job storage and audit trail
- **SQLAlchemy:**  ORM for database interaction
- **Claude (claude-opus-4-5):**  AI processing engine
- **httpx:**  async HTTP client for webhook delivery
- **python-dotenv:**  environment variable management

---

## Database Model

**Job**
| Column | Type | Description |
|--------|------|-------------|
| id | String | Unique job ID e.g. job_abc123 |
| status | String | pending, running, completed, failed |
| task | String | summarise, extract, evaluate |
| input | JSONB | Input data as JSON |
| result | JSONB | Output data when completed |
| error | Text | Error message if failed |
| webhook_url | String | Optional callback URL |
| created_at | DateTime | When job was submitted |
| completed_at | DateTime | When job finished |

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Public health check |
| POST | `/jobs/summarise` | Submit a document summarisation job |
| POST | `/jobs/extract` | Submit a field extraction job |
| POST | `/jobs/evaluate` | Submit a document evaluation job |
| GET | `/jobs/{job_id}` | Poll for job status and results |
| GET | `/jobs` | List all jobs and their statuses |
| DELETE | `/jobs/{job_id}` | Delete a job record |

---

## How It Works

### Submitting a Job
```json
POST /jobs/summarise
{
  "text": "Your document text here...",
  "focus": "financial performance",
  "webhook_url": "https://your-server.com/callback"
}
```

### Immediate Response
```json
{
  "job_id": "job_b1536bd0",
  "status": "pending",
  "message": "Job submitted. Poll GET /jobs/{job_id} for results."
}
```

### Polling for Result
```json
GET /jobs/job_b1536bd0

{
  "job_id": "job_b1536bd0",
  "status": "completed",
  "task": "summarise",
  "result": {
    "summary": "## Executive Summary...",
    "input_length": 725,
    "model": "claude-opus-4-5"
  },
  "created_at": "2026-05-29T11:56:45",
  "completed_at": "2026-05-29T11:56:52"
}
```

### Field Extraction Example
```json
POST /jobs/extract
{
  "text": "Your document...",
  "fields": ["company_name", "net_profit", "revenue", "key_risks"]
}
```

### Document Evaluation Example
```json
POST /jobs/evaluate
{
  "document": "Your document...",
  "criteria": [
    "Financial performance is clearly stated",
    "Risk factors are identified",
    "Future investment plans are mentioned"
  ]
}
```

---

## Screenshots

### API Documentation
![API Docs](https://imgur.com/D2rR07g)

### Summarise Result
![Summarise](https://imgur.com/VvKCFCc)

### Extract Result
![Extract](https://imgur.com/SFt5iFF)

### Evaluate Result
![Evaluate](https://imgur.com/RS7bg2P)

### Jobs List
![Jobs List](https://imgur.com/f9iZvIN)

---

## Environment Variables

Add these to your `.env` file:
DATABASE_URL=postgresql://user:password@localhost:5432/automation_lab
ANTHROPIC_API_KEY=your_anthropic_api_key

## How to Run

```bash
python pipeline_api.py
```

Then open `http://localhost:8007/docs` to test all endpoints interactively.

