# INITIAL.md - Tharunam Product Definition

> Turns long YouTube videos into short-form clips automatically.

---

## PRODUCT

### Name
Tharunam

### Description
Tharunam takes a long-form YouTube video (e.g. a 2-hour podcast or vlog), transcribes it end-to-end, identifies the most engaging moments, and automatically cuts it into multiple short-form vertical clips (Shorts/Reels) — complete with captions, B-roll, and reframing — ready to post.

### Target User
Content creators and YouTube influencers who publish long-form video and want to repurpose it into short-form content without manually editing for hours.

### Type
- [x] SaaS (Software as a Service)

---

## TECH STACK

| Layer | Choice |
|-------|--------|
| Backend | FastAPI + Python |
| Frontend | React + TypeScript + Vite |
| Database | PostgreSQL |
| Auth | JWT (Email/Password) |
| UI | Chakra UI |
| Payments | Dodo Payments |
| Async jobs | Celery + Redis (video processing is long-running and must be backgrounded) |
| Storage | S3-compatible object storage (source videos, transcripts, rendered clips) |
| AI/ML | Whisper (or hosted STT API) for transcription; LLM for highlight/moment scoring; ffmpeg for cutting/reframing/captioning; B-roll sourced from a stock library or AI image/video generation |

---

## MODULES

### Module 1: Authentication (Built-in)

**Models:** User, RefreshToken

**Endpoints:**
- POST /auth/register, /auth/login, /auth/refresh, /auth/logout
- GET /auth/me, PUT /auth/me

**Pages:** /login, /register, /forgot-password, /profile

---

### Module 2: Video Ingestion

**Description:** User submits a YouTube URL. The system validates it, downloads/extracts the video and audio, and queues it for processing.

**Models:**
```
VideoJob:
  - id, user_id (FK)
  - youtube_url: str
  - title: str
  - duration_seconds: int
  - status: enum(queued, downloading, downloaded, failed)
  - source_file_path: str (object storage key)
  - created_at, updated_at
```

**Endpoints:**
```
POST   /api/videos              - Submit a YouTube URL for processing
GET    /api/videos              - List user's video jobs
GET    /api/videos/{id}         - Get job status/detail
DELETE /api/videos/{id}         - Cancel/delete a job
```

**Pages:**
```
/videos            - List of submitted videos + status
/videos/new         - Paste YouTube URL to start a job
/videos/{id}        - Job detail (status, progress, generated clips)
```

**Business rules:**
- Max source video length capped by plan tier (e.g. free tier limited to 30 min, paid tiers up to several hours).
- Reject private/unavailable/age-restricted URLs with a clear error.

---

### Module 3: Transcription

**Description:** Runs speech-to-text on the downloaded audio, producing a full transcript with word/segment-level timestamps, used as input for highlight detection and caption burn-in.

**Models:**
```
Transcript:
  - id, video_job_id (FK)
  - language: str
  - segments: JSON  (list of {start, end, text, speaker?})
  - full_text: text
  - created_at
```

**Endpoints:**
```
GET /api/videos/{id}/transcript      - Get full transcript
GET /api/videos/{id}/transcript/srt  - Download as .srt
```

**Pages:**
```
/videos/{id}  - Transcript viewer tab (searchable, timestamped)
```

---

### Module 4: Clip Generation / AI Shorts

**Description:** Analyzes the transcript to score and select "highlight" segments (hooks, punchlines, key insights), then cuts the source video into multiple candidate short-form clips.

**Models:**
```
Clip:
  - id, video_job_id (FK)
  - start_time, end_time: float
  - title: str (AI-generated hook/title suggestion)
  - score: float (highlight-worthiness score)
  - status: enum(pending, rendering, ready, failed)
  - rendered_file_path: str
  - created_at, updated_at
```

**Endpoints:**
```
POST /api/videos/{id}/clips/generate   - Trigger highlight detection + clip creation
GET  /api/videos/{id}/clips            - List generated clips
GET  /api/clips/{id}                   - Clip detail
PUT  /api/clips/{id}                   - Adjust start/end, regenerate
DELETE /api/clips/{id}                 - Discard a clip
```

**Pages:**
```
/videos/{id}/clips        - Grid of candidate clips with scores, preview, trim controls
/clips/{id}                - Clip editor/detail view
```

---

### Module 5: B-roll & Auto-Editing

**Description:** Takes an approved clip and produces the final rendered short: burns in animated captions, reframes to 9:16, inserts B-roll cutaways during relevant moments, adds background music/transitions.

**Models:**
```
RenderJob:
  - id, clip_id (FK)
  - style_preset: str (caption style, music track, B-roll theme)
  - status: enum(queued, rendering, done, failed)
  - output_file_path: str
  - created_at, updated_at
```

**Endpoints:**
```
POST /api/clips/{id}/render     - Render final short with captions/B-roll/music
GET  /api/renders/{id}          - Render status
GET  /api/renders/{id}/download - Download finished video
```

**Pages:**
```
/clips/{id}/render   - Style picker (captions, music, B-roll theme) + preview + render progress
```

---

### Module 6: Dashboard

**Pages:** /dashboard (recent jobs, credits/usage), /settings (account, plan, API keys if applicable)

---

### Module 7: Admin Panel

**Description:** Internal tooling to monitor users, jobs, and system health.

**Endpoints:**
```
GET /admin/users        - List all users
PUT /admin/users/{id}   - Update user status/plan
GET /admin/jobs         - List all processing jobs (for debugging failures)
GET /admin/stats        - Platform usage stats
```

**Pages:** /admin, /admin/users, /admin/jobs (protected, admin-only)

---

### Module 8: Analytics Dashboard

**Description:** Per-user visibility into processing history, credit/usage consumption, and (where available) clip performance.

**Endpoints:**
```
GET /api/analytics/usage    - Credits/minutes used over time
GET /api/analytics/history  - Past jobs and clip outputs
```

**Pages:** /analytics

---

### Module 9: Notifications

**Description:** Transactional email notifications for job lifecycle events and account actions.

**Triggers:**
- Video processing complete / failed
- Clips ready for review
- Render complete
- Welcome email, password reset

---

### Module 10: Cloud Storage & Export

**Description:** Store source videos, transcripts, and rendered clips in object storage; allow direct download and (stretch) auto-post/export integrations to social platforms.

**Endpoints:**
```
GET /api/clips/{id}/download-url  - Signed URL to download rendered clip
```

---

### Module 11: Payments (Dodo Payments)

**Description:** Credit-based or subscription billing gating video minutes processed / clips generated per month.

**Models:**
```
Subscription:
  - id, user_id (FK)
  - plan: str
  - status: enum(active, canceled, past_due)
  - credits_remaining: int
  - renews_at: datetime
```

**Endpoints:**
```
POST /api/billing/checkout       - Start a Dodo Payments checkout session
POST /api/billing/webhook        - Handle Dodo Payments webhook events
GET  /api/billing/subscription   - Current plan/usage
```

**Pages:** /billing (plan selection, usage, invoices)

---

## MVP SCOPE

### Must Have (v1)
- [x] User registration/login (email/password)
- [ ] Submit a YouTube URL and download/validate it
- [ ] Full transcription with timestamps
- [ ] Automatic highlight detection producing multiple candidate clips
- [ ] Auto-cut clips reframed to 9:16 with burned-in captions and basic B-roll
- [ ] Download finished shorts
- [ ] Simple credit-pack payments via Dodo (no full subscription tiers yet)

### Nice to Have (Post-MVP)
- [ ] Admin panel
- [ ] Analytics dashboard
- [ ] Direct social auto-posting/export integrations
- [ ] Custom caption styles / music library / B-roll theme picker
- [ ] Multi-language transcription/translation
- [ ] Speaker diarization

---

## ACCEPTANCE CRITERIA

### Authentication
- [ ] User can register with email/password
- [ ] User can login with email/password
- [ ] JWT tokens work correctly with refresh
- [ ] Protected routes redirect to login

### Video Ingestion
- [ ] Submitting a valid YouTube URL creates a queued job
- [ ] Invalid/private/oversized-for-plan URLs are rejected with a clear error
- [ ] Job status updates as the video downloads

### Transcription
- [ ] A 2-hour video produces a complete, timestamped transcript
- [ ] Transcript is downloadable as .srt

### Clip Generation
- [ ] Highlight detection produces multiple ranked candidate clips per video
- [ ] User can preview, trim, and discard candidate clips

### B-roll & Auto-Editing
- [ ] Approved clips render as 9:16 videos with burned-in captions
- [ ] B-roll is inserted at appropriate points without covering key visuals
- [ ] Finished clip is downloadable

### Payments
- [ ] User can purchase a credit pack via Dodo Payments checkout
- [ ] Processing a video deducts credits based on video length
- [ ] Webhook correctly updates credits/subscription status

### Quality
- [ ] All API endpoints documented in OpenAPI
- [ ] Backend test coverage 80%+
- [ ] Frontend TypeScript strict mode passes
- [ ] Docker builds and runs successfully
- [ ] Long-running video/render jobs are processed asynchronously (Celery/Redis) and never block API requests

---

## SPECIAL REQUIREMENTS

### Security
- [x] Rate limiting on auth endpoints
- [x] Input validation on all endpoints (especially YouTube URL parsing)
- [x] SQL injection prevention
- [x] XSS prevention
- [x] Signed, time-limited URLs for downloading source videos and clips
- [x] Respect YouTube ToS/copyright — only process content the user has rights to repurpose; store minimal source copies

### Integrations
- [x] Object storage (S3-compatible) for video/clip files
- [x] Celery + Redis for background processing
- [x] Speech-to-text engine (Whisper or hosted API)
- [x] LLM for highlight scoring and clip title generation
- [x] ffmpeg for video cutting, reframing, caption burn-in
- [x] Dodo Payments for billing
- [x] Email service for notifications

---

## AGENTS

> These agents build Tharunam in parallel:

| Agent | Role | Works On |
|-------|------|----------|
| DATABASE-AGENT | Creates all models and migrations | User, VideoJob, Transcript, Clip, RenderJob, Subscription |
| BACKEND-AGENT | Builds API endpoints and services | Auth, ingestion, transcription, clip generation, rendering, billing |
| FRONTEND-AGENT | Creates UI pages and components | Dashboard, video submission, clip review/editor, billing |
| DEVOPS-AGENT | Sets up Docker, CI/CD, environments | Backend, frontend, Celery workers, Redis, Postgres, object storage |
| TEST-AGENT | Writes unit and integration tests | All modules |
| REVIEW-AGENT | Security and code quality audit | All code |

---

# READY?

```bash
/generate-prp INITIAL.md
```

Then:

```bash
/execute-prp PRPs/tharunam-prp.md
```
