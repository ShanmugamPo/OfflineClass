# PRP: Tharunam

> Implementation blueprint for parallel agent execution

---

## METADATA

| Field | Value |
|-------|-------|
| **Product** | Tharunam |
| **Type** | SaaS |
| **Version** | 1.0 |
| **Created** | 2026-08-29 |
| **Complexity** | High (async video/AI pipeline, not a simple CRUD app) |

---

## PRODUCT OVERVIEW

**Description:** Tharunam takes a long-form YouTube video (e.g. a 2-hour podcast or vlog), transcribes it end-to-end, identifies the most engaging moments, and automatically cuts it into multiple short-form vertical clips (Shorts/Reels) — complete with captions, B-roll, and reframing — ready to post.

**Value Proposition:** Content creators and YouTube influencers spend hours manually repurposing long-form content into shorts. Tharunam automates the entire pipeline (transcribe → find highlights → cut → caption → B-roll → export), turning a multi-hour editing job into a few clicks.

**MVP Scope:**
- [ ] User registration/login (email/password)
- [ ] Submit a YouTube URL and download/validate it
- [ ] Full transcription with timestamps
- [ ] Automatic highlight detection producing multiple candidate clips
- [ ] Auto-cut clips reframed to 9:16 with burned-in captions and basic B-roll
- [ ] Download finished shorts
- [ ] Simple credit-pack payments via Dodo Payments (no full subscription tiers yet)

**Post-MVP:** Admin panel, analytics dashboard, direct social auto-posting, custom caption/music/B-roll style picker, multi-language transcription, speaker diarization.

---

## TECH STACK

| Layer | Technology | Skill Reference |
|-------|------------|-----------------|
| Backend | FastAPI + Python 3.11+ | skills/BACKEND.md |
| Frontend | React + TypeScript + Vite | skills/FRONTEND.md |
| Database | PostgreSQL + SQLAlchemy | skills/DATABASE.md |
| Auth | JWT + bcrypt (email/password) | skills/BACKEND.md |
| UI | Chakra UI | skills/FRONTEND.md |
| Async jobs | Celery + Redis | skills/BACKEND.md, skills/DEPLOYMENT.md |
| Storage | S3-compatible object storage | skills/DEPLOYMENT.md |
| Media pipeline | ffmpeg (cut/reframe/caption burn-in), Whisper (STT), LLM (highlight scoring) | skills/BACKEND.md |
| Payments | Dodo Payments | skills/BACKEND.md |
| Testing | pytest + RTL | skills/TESTING.md |
| Deployment | Docker + GitHub Actions | skills/DEPLOYMENT.md |

---

## DATABASE MODELS

### User
- id, email, hashed_password, full_name, is_active, is_verified, created_at

### RefreshToken
- id, user_id (FK), token, expires_at, revoked

### VideoJob
- id, user_id (FK), youtube_url, title, duration_seconds, status (queued/downloading/downloaded/failed), source_file_path, created_at, updated_at

### Transcript
- id, video_job_id (FK, 1:1), language, segments (JSON: start/end/text), full_text, created_at

### Clip
- id, video_job_id (FK), start_time, end_time, title, score, status (pending/rendering/ready/failed), rendered_file_path, created_at, updated_at

### RenderJob
- id, clip_id (FK), style_preset, status (queued/rendering/done/failed), output_file_path, created_at, updated_at

### Subscription
- id, user_id (FK), plan, status (active/canceled/past_due), credits_remaining, renews_at

---

## MODULES

### Module 1: Authentication
**Agents:** DATABASE-AGENT + BACKEND-AGENT + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/v1/auth/register | Create account |
| POST | /api/v1/auth/login | Get tokens |
| POST | /api/v1/auth/refresh | Refresh token |
| POST | /api/v1/auth/logout | Revoke refresh token |
| GET | /api/v1/auth/me | Current user |
| PUT | /api/v1/auth/me | Update profile |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /login | LoginPage | LoginForm |
| /register | RegisterPage | RegisterForm |
| /forgot-password | ForgotPasswordPage | ForgotPasswordForm |
| /profile | ProfilePage | ProfileForm |

---

### Module 2: Video Ingestion
**Agents:** BACKEND-AGENT (+ Celery worker) + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/v1/videos | Submit YouTube URL, create VideoJob, enqueue download task |
| GET | /api/v1/videos | List user's video jobs |
| GET | /api/v1/videos/{id} | Job status/detail |
| DELETE | /api/v1/videos/{id} | Cancel/delete job |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /videos | VideoListPage | VideoJobTable, StatusBadge |
| /videos/new | NewVideoPage | YouTubeUrlForm |
| /videos/{id} | VideoDetailPage | JobStatusPanel, TranscriptTab, ClipsTab |

**Business rules:** cap source length by plan tier; reject private/unavailable/age-restricted URLs.

---

### Module 3: Transcription
**Agents:** BACKEND-AGENT (+ Celery worker)

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/v1/videos/{id}/transcript | Full transcript |
| GET | /api/v1/videos/{id}/transcript/srt | Download as .srt |

**Frontend:** Transcript viewer tab inside VideoDetailPage (searchable, timestamped).

---

### Module 4: Clip Generation / AI Shorts
**Agents:** BACKEND-AGENT (+ Celery worker) + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/v1/videos/{id}/clips/generate | Trigger highlight detection + clip creation |
| GET | /api/v1/videos/{id}/clips | List generated clips |
| GET | /api/v1/clips/{id} | Clip detail |
| PUT | /api/v1/clips/{id} | Adjust start/end, regenerate |
| DELETE | /api/v1/clips/{id} | Discard clip |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /videos/{id}/clips | ClipsGridPage | ClipCard, ScoreBadge, TrimControls |
| /clips/{id} | ClipDetailPage | ClipEditor, PreviewPlayer |

---

### Module 5: B-roll & Auto-Editing
**Agents:** BACKEND-AGENT (+ Celery worker) + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/v1/clips/{id}/render | Render final short (captions/B-roll/music) |
| GET | /api/v1/renders/{id} | Render status |
| GET | /api/v1/renders/{id}/download | Download finished video |

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /clips/{id}/render | RenderStylePage | StylePicker, RenderProgress, PreviewPlayer |

---

### Module 6: Dashboard
**Agents:** FRONTEND-AGENT

**Frontend Pages:**
| Route | Page | Components |
|-------|------|------------|
| /dashboard | DashboardPage | RecentJobsList, UsageSummary |
| /settings | SettingsPage | AccountSettings, PlanSettings |

---

### Module 7: Admin Panel (Post-MVP)
**Agents:** BACKEND-AGENT + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/v1/admin/users | List all users |
| PUT | /api/v1/admin/users/{id} | Update user status/plan |
| GET | /api/v1/admin/jobs | List all processing jobs |
| GET | /api/v1/admin/stats | Platform usage stats |

**Frontend Pages:** /admin, /admin/users, /admin/jobs (protected, admin-only)

---

### Module 8: Analytics Dashboard (Post-MVP)
**Agents:** BACKEND-AGENT + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/v1/analytics/usage | Credits/minutes used over time |
| GET | /api/v1/analytics/history | Past jobs and clip outputs |

**Frontend Pages:** /analytics

---

### Module 9: Notifications
**Agents:** BACKEND-AGENT (+ Celery worker)

Transactional emails: job complete/failed, clips ready, render complete, welcome, password reset.

---

### Module 10: Cloud Storage & Export
**Agents:** BACKEND-AGENT + DEVOPS-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/v1/clips/{id}/download-url | Signed URL to download rendered clip |

---

### Module 11: Payments (Dodo Payments)
**Agents:** BACKEND-AGENT + FRONTEND-AGENT

**Backend Endpoints:**
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/v1/billing/checkout | Start Dodo Payments checkout session |
| POST | /api/v1/billing/webhook | Handle Dodo Payments webhook events |
| GET | /api/v1/billing/subscription | Current plan/usage |

**Frontend Pages:** /billing (plan selection, usage, invoices)

---

## PHASE EXECUTION PLAN

**Phase 1: Foundation (4 agents in parallel)**
- DATABASE-AGENT: User, RefreshToken, VideoJob, Transcript, Clip, RenderJob, Subscription models + migrations + database.py
- BACKEND-AGENT: main.py, config.py, project structure, Celery app skeleton, Redis connection
- FRONTEND-AGENT: Vite setup, folder structure, Chakra UI theme, base layout/components
- DEVOPS-AGENT: Docker (backend, frontend, Celery worker, Redis, Postgres), CI/CD, env files

**Validation Gate 1:** `alembic upgrade head`, `npm install`, `docker-compose config`

**Phase 2: Core Pipeline Modules (backend + frontend parallel per module)**
- Auth Module: JWT endpoints + Login/Register/Profile pages
- Video Ingestion: submit/list/detail endpoints + Celery download task + Video pages
- Transcription: Celery transcription task (Whisper) + transcript endpoints + viewer tab
- Clip Generation: Celery highlight-detection task (LLM scoring) + clip CRUD endpoints + clips grid/editor UI
- B-roll & Auto-Editing: Celery render task (ffmpeg: cut/reframe/caption/B-roll) + render endpoints + style picker UI
- Payments: Dodo checkout/webhook endpoints + billing page + credit deduction logic tied to VideoJob duration

**Validation Gate 2:** `ruff check backend/`, `npm run type-check`, manual smoke test of full pipeline on a short (~2 min) test video

**Phase 3: Supporting Modules (parallel)**
- Dashboard + Settings pages
- Notifications (email triggers on job lifecycle events)
- Cloud Storage signed-download-URL endpoint
- (Post-MVP, if time allows) Admin Panel, Analytics Dashboard

**Phase 4: Quality (3 agents in parallel)**
- TEST-AGENT: pytest for all endpoints/services + Celery task tests (mocked ffmpeg/Whisper/LLM calls) + RTL tests, 80%+ coverage
- REVIEW-AGENT: Security audit (signed URLs, webhook signature verification, rate limiting on auth, input validation on YouTube URLs), performance review of long-running tasks
- RESEARCH-AGENT: Validate Whisper/LLM/ffmpeg integration choices against current best practices

**Final Validation:** Full test suite, `docker-compose up -d`, `curl localhost:8000/health`, end-to-end pipeline run on a real long-form video

---

## VALIDATION GATES

| Gate | Commands |
|------|----------|
| 1 | `alembic upgrade head`, `npm install`, `docker-compose config` |
| 2 | `ruff check backend/`, `npm run type-check`, manual pipeline smoke test |
| 3 | `pytest --cov --cov-fail-under=80`, `npm test` |
| Final | `docker-compose up -d`, `curl localhost:8000/health`, end-to-end video-to-clip run |

---

## ENVIRONMENT VARIABLES

```env
# Database
DATABASE_URL=postgresql://user:password@localhost:5432/tharunam

# Auth
SECRET_KEY=your-secret-key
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

## KEY RISKS / NOTES FOR AGENTS

- **Never run video download, transcription, or rendering inline in a request handler** — always dispatch via Celery; API endpoints only enqueue tasks and return job IDs.
- **YouTube ToS/copyright**: only process content the user has rights to repurpose; keep source video retention minimal.
- **Dodo webhook is the single source of truth** for credit/subscription state — never trust client-reported payment status.
- **Clip/RenderJob status enums** must be respected exactly as defined in CLAUDE.md — no ad-hoc status strings.
- ffmpeg operations are CPU/IO heavy — size Celery worker concurrency and timeouts accordingly in DEVOPS-AGENT's Docker setup.

---

## NEXT STEP

Execute with parallel agents:
```bash
/execute-prp PRPs/tharunam-prp.md
```
