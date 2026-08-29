# CLAUDE.md - Tharunam Project Rules

> Project-specific rules for Claude Code. This file is read automatically.

---

## Project Overview

**Project Name:** Tharunam
**Description:** Ingests long-form YouTube videos, transcribes them, and automatically generates multiple short-form clips (Shorts/Reels) with captions and B-roll, for content creators and YouTube influencers.

**Tech Stack:**
- Backend: FastAPI + Python 3.11+
- Frontend: React + TypeScript + Vite
- Database: PostgreSQL + SQLAlchemy
- Auth: JWT (Email/Password)
- UI: Chakra UI
- Payments: Dodo Payments
- Async jobs: Celery + Redis
- Storage: S3-compatible object storage
- Media: ffmpeg (cutting/reframing/captions), Whisper (transcription), LLM (highlight detection)

---

## Project Structure

```
tharunam/
├── backend/
│   ├── app/
│   │   ├── main.py, config.py, database.py
│   │   ├── models/
│   │   │   ├── user.py
│   │   │   ├── video_job.py
│   │   │   ├── transcript.py
│   │   │   ├── clip.py
│   │   │   ├── render_job.py
│   │   │   └── subscription.py
│   │   ├── schemas/
│   │   ├── routers/
│   │   │   ├── auth.py, videos.py, transcripts.py, clips.py, renders.py, billing.py, admin.py, analytics.py
│   │   ├── services/
│   │   │   ├── youtube.py       # download/validate source video
│   │   │   ├── transcription.py # speech-to-text
│   │   │   ├── highlights.py    # LLM-based moment scoring
│   │   │   ├── render.py        # ffmpeg cutting/captions/B-roll
│   │   │   └── billing.py       # Dodo Payments integration
│   │   ├── workers/             # Celery tasks
│   │   └── auth/
│   ├── alembic/
│   └── tests/
├── frontend/
│   └── src/
│       ├── components/, pages/, hooks/, services/, context/, types/
├── skills/
├── agents/
└── .claude/commands/
```

---

## Code Standards

### Python
```python
# Type hints required
def get_video_job(db: Session, job_id: int) -> VideoJob:
    pass

# Async endpoints
@router.get("/videos/{id}")
async def get_video(id: int, db: Session = Depends(get_db)):
    pass

# Long-running work (download, transcription, rendering) MUST be
# dispatched to a Celery task, never run inline in a request handler.
```

### TypeScript
```typescript
// Interfaces required - NO any types
interface VideoJob { id: number; youtubeUrl: string; status: JobStatus; }

const fetchVideoJob = async (id: number): Promise<VideoJob> => { ... };
```

---

## Forbidden

- `print()` → use `logging`
- Plain passwords → use bcrypt
- Hardcoded secrets → use env vars
- `any` type in TypeScript
- `console.log` in production
- Inline styles → use Chakra UI
- Running video download/transcription/rendering synchronously inside an API request handler — always background via Celery
- Storing raw Dodo Payments webhook secrets or API keys anywhere but env vars

---

## Module-Specific Rules

### Video Ingestion
- Every `VideoJob` belongs to exactly one `user_id`.
- Reject YouTube URLs that are private, age-restricted, unavailable, or exceed the user's plan length cap before queuing a job.
- `VideoJob.status` must be one of: `queued`, `downloading`, `downloaded`, `failed`.

### Transcription
- Transcripts are generated only after a `VideoJob` reaches `downloaded`.
- Store segment-level timestamps (not just full text) — clip generation depends on them.

### Clip Generation
- `Clip.status` must be one of: `pending`, `rendering`, `ready`, `failed`.
- Clip start/end times must fall within the source video's duration.

### B-roll & Auto-Editing
- `RenderJob.status` must be one of: `queued`, `rendering`, `done`, `failed`.
- Final rendered output must be 9:16 aspect ratio with burned-in captions.

### Billing
- Credits are deducted based on source video duration, not clip count.
- All billing state changes happen via the Dodo Payments webhook handler, never inferred client-side.

---

## API Conventions

- All endpoints prefixed with `/api/v1/`
- Use plural nouns for resources: `/videos`, `/clips`, `/renders`
- Return appropriate HTTP status codes:
  - 200: Success
  - 201: Created
  - 400: Bad Request
  - 401: Unauthorized
  - 404: Not Found
  - 409: Conflict

---

## Authentication

### JWT Configuration
- Access token expires: 30 minutes
- Refresh token expires: 7 days
- Algorithm: HS256

---

## Environment Variables

```env
# Database
DATABASE_URL=postgresql://user:password@localhost:5432/tharunam

# Auth
SECRET_KEY=your-secret-key-change-in-production
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Celery / Redis
REDIS_URL=redis://localhost:6379/0

# Object storage
S3_ENDPOINT_URL=
S3_ACCESS_KEY_ID=
S3_SECRET_ACCESS_KEY=
S3_BUCKET_NAME=tharunam-media

# Transcription / LLM
WHISPER_API_KEY=
LLM_API_KEY=

# Dodo Payments
DODO_API_KEY=
DODO_WEBHOOK_SECRET=

# Email
EMAIL_PROVIDER_API_KEY=

# Frontend
VITE_API_URL=http://localhost:8000
```

---

## Development Commands

```bash
# Backend
cd backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload

# Celery worker
cd backend
celery -A app.workers worker --loglevel=info

# Frontend
cd frontend
npm install
npm run dev

# Docker
docker-compose up -d

# Tests
pytest backend/tests -v
cd frontend && npm test

# Linting
ruff check backend/
cd frontend && npm run lint
```

---

## Commit Message Format

```
feat([module]): add [feature]
fix([module]): fix [bug]
refactor([module]): refactor [component]
test([module]): add tests for [feature]
docs: update [documentation]
```

---

## Skills Reference

| Task | Skill to Read |
|------|---------------|
| Database models | skills/DATABASE.md |
| API + Auth | skills/BACKEND.md |
| React + UI | skills/FRONTEND.md |
| Testing | skills/TESTING.md |
| Deployment | skills/DEPLOYMENT.md |

---

## Agent Coordination

For complex tasks, the ORCHESTRATOR coordinates:
- DATABASE-AGENT → Backend models (User, VideoJob, Transcript, Clip, RenderJob, Subscription)
- BACKEND-AGENT → API development (ingestion, transcription, clip generation, rendering, billing)
- FRONTEND-AGENT → UI components (video submission, clip review/editor, billing)
- TEST-AGENT → Testing
- REVIEW-AGENT → Code review
- DEVOPS-AGENT → Deployment (backend, frontend, Celery workers, Redis, object storage)

Read agent definitions in `/agents/` folder.
