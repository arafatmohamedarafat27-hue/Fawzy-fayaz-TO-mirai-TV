import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .auth import (
    COOKIE_NAME,
    create_session_token,
    get_current_user,
    hash_password,
    log_audit,
    require_roles,
    verify_password,
)
from .db import CAIRO_TZ, get_conn, init_db

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"
UPLOADS_DIR = ROOT_DIR / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_VIDEO_EXTS = {".mp4", ".webm", ".mov", ".m4v", ".mkv", ".m3u8", ".png", ".jpg", ".jpeg", ".webp", ".mp3", ".ogg"}
MAX_UPLOAD_BYTES = int(os.environ.get("MIRAI_MAX_UPLOAD_MB", "2048")) * 1024 * 1024  # 2 GB default for long mobile videos
CHUNK_TMP_DIR = UPLOADS_DIR / "_chunks"
CHUNK_TMP_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="Fawzy Fayaz Mirai TV — Broadcast API",
    version="1.0.0",
    description="Educational Smart TV Platform & Broadcast Control Room API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("MIRAI_CORS_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event() -> None:
    init_db()


def _parse_episode_row(row: Any) -> dict[str, Any]:
    d = dict(row)
    for k in ("targeted_skills_json", "observed_skills_json", "targeted_values_json"):
        if k in d and isinstance(d[k], str):
            try:
                d[k.replace("_json", "")] = json.loads(d[k])
            except Exception:
                d[k.replace("_json", "")] = []
    return d


def _validate_video_url(source_type: str, url: str) -> dict[str, Any]:
    if source_type == "demo":
        return {"valid": True, "embeddable": True, "message": "وضع العرض التجريبي الداخلي جاهز للتشغيل."}
    if not url or not url.strip():
        return {"valid": False, "embeddable": False, "message": "يرجى إدخال رابط فيديو صالح أو رفع ملف."}
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") and not url.startswith("/uploads/"):
        return {"valid": False, "embeddable": False, "message": "يجب أن يبدأ الرابط بـ https:// أو يكون ملفًا مرفوعًا."}
    lower = url.lower()
    if source_type == "youtube":
        if "youtube.com" not in lower and "youtu.be" not in lower:
            return {"valid": False, "embeddable": False, "message": "رابط YouTube غير صالح."}
        return {"valid": True, "embeddable": True, "message": "رابط YouTube متوافق مع التضمين."}
    if source_type == "vimeo":
        if "vimeo.com" not in lower:
            return {"valid": False, "embeddable": False, "message": "رابط Vimeo غير صالح."}
        return {"valid": True, "embeddable": True, "message": "رابط Vimeo متوافق مع التضمين."}
    if source_type == "hls" and ".m3u8" not in lower:
        return {"valid": True, "embeddable": True, "message": "تحذير: الرابط لا ينتهي بـ .m3u8، يرجى اختباره في المعاينة."}
    return {"valid": True, "embeddable": True, "message": "الرابط صالح وجاهز للمعاينة والتشغيل."}


# ---------- Pydantic Schemas ----------
class LoginRequest(BaseModel):
    username: str
    password: str


class ChannelPayload(BaseModel):
    channel_number: int = Field(..., ge=1, le=999)
    name: str = Field(..., min_length=1, max_length=120)
    slug: str | None = None
    description: str = ""
    logo_url: str = ""
    accent_color: str = "#E94560"
    icon: str = "tv"
    sort_order: int = 0
    is_visible: bool = True
    is_default: bool = False
    is_live_channel: bool = False
    is_demo: bool = False


class ProgramPayload(BaseModel):
    channel_id: int
    title: str = Field(..., min_length=1, max_length=160)
    description: str = ""
    cover_image_url: str = ""
    playback_mode: str = "vod"
    is_active: bool = True
    is_demo: bool = False


class EpisodePayload(BaseModel):
    channel_id: int
    program_id: int
    episode_number: str = "01"
    title: str = Field(..., min_length=1, max_length=200)
    class_name: str = ""
    grade_level: str = ""
    presenter_name: str = ""
    crew_names: str = ""
    activity_type: str = ""
    recorded_date: str = ""
    air_date: str = ""
    duration_seconds: int = 300
    cover_image_url: str = ""
    description: str = ""
    objective: str = ""
    tokkatsu_category_id: int | None = None
    tokkatsu_philosophy: str = ""
    targeted_skills: list[str] = Field(default_factory=list)
    observed_skills: list[str] = Field(default_factory=list)
    targeted_values: list[str] = Field(default_factory=list)
    educational_impact: str = ""
    impact_indicators: str = ""
    video_source_type: str = "demo"
    video_url: str = ""
    status: str = "draft"
    scheduled_publish_at: str | None = None
    approval_status: str = "pending"
    guardian_consent_verified: bool = False
    visibility: str = "public"
    is_demo: bool = False


class TickerPayload(BaseModel):
    is_enabled: bool = True
    auto_generate: bool = True
    custom_text: str = ""
    speed_seconds: int = Field(28, ge=8, le=90)
    display_mode: str = "always"
    display_duration_seconds: int = 60
    font_size_px: int = Field(15, ge=11, le=28)
    text_color: str = "#FFF8F0"
    bg_color: str = "rgba(7, 11, 25, 0.90)"
    accent_color: str = "#F4A261"
    position: str = "bottom"


class LiveStreamPayload(BaseModel):
    channel_id: int
    event_title: str
    presenter_name: str = ""
    stream_url: str = ""
    stream_type: str = "hls"
    scheduled_start: str
    scheduled_end: str
    status: str = "scheduled"
    waiting_screen_image: str = ""
    objective: str = ""
    tokkatsu_philosophy: str = ""
    targeted_skills: list[str] = Field(default_factory=list)
    targeted_values: list[str] = Field(default_factory=list)
    is_demo: bool = False


class IntroPayload(BaseModel):
    title: str
    intro_type: str = "channel"
    channel_id: int | None = None
    program_id: int | None = None
    media_url: str = ""
    duration_seconds: int = 5
    sort_order: int = 1
    is_enabled: bool = True


class InterstitialPayload(BaseModel):
    title: str
    interstitial_type: str = "coming_up"
    caption_text: str = ""
    channel_id: int | None = None
    program_id: int | None = None
    media_url: str = ""
    duration_seconds: int = 4
    trigger_point: str = "between_episodes"
    sort_order: int = 1
    is_enabled: bool = True


class TokkatsuPayload(BaseModel):
    name: str
    description: str = ""
    sort_order: int = 20


class SiteSettingsPayload(BaseModel):
    tv_name_ar: str
    tv_name_en: str
    short_name: str
    slogan_ar: str
    logo_url: str = ""
    studio_bg_url: str = ""
    primary_color: str = "#070B19"
    sakura_color: str = "#F48FB1"
    gold_color: str = "#E5B85C"
    crimson_color: str = "#D62839"
    tv_frame_style: str = "cinematic-3d"
    remote_style: str = "obsidian-metallic"
    intro_music_url: str = ""
    welcome_message: str = ""
    reduced_motion_default: bool = False
    analytics_enabled: bool = True


class UserCreatePayload(BaseModel):
    username: str = Field(..., min_length=3, max_length=60)
    full_name: str
    email: str | None = None
    password: str = Field(..., min_length=8)
    role_name: str = "Content Manager"


class ViewerActionPayload(BaseModel):
    viewer_token: str = "guest"
    episode_id: int
    last_position_seconds: float = 0.0
    completed: bool = False


# ---------- Auth Routes ----------
@app.post("/api/auth/login")
def login(payload: LoginRequest, request: Request, response: Response):
    conn = get_conn()
    try:
        row = conn.execute(
            """SELECT u.id, u.username, u.full_name, u.email, u.password_hash, u.is_active, r.name AS role_name
               FROM Users u JOIN Roles r ON u.role_id = r.id
               WHERE u.username = ?""",
            (payload.username.strip(),),
        ).fetchone()
        if not row or not row["is_active"] or not verify_password(payload.password, row["password_hash"]):
            log_audit(None, "login_failed", "Users", payload.username, {"reason": "invalid_credentials"}, request.client.host if request.client else "")
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="اسم المستخدم أو كلمة المرور غير صحيحة")

        conn.execute("UPDATE Users SET last_login_at = datetime('now') WHERE id = ?", (row["id"],))
        conn.commit()
        token = create_session_token(row["id"], row["username"], row["role_name"])
        response.set_cookie(
            key=COOKIE_NAME,
            value=token,
            httponly=True,
            samesite="lax",
            secure=os.environ.get("MIRAI_HTTPS", "false").lower() == "true",
            max_age=28800,
        )
        user_info = {"id": row["id"], "username": row["username"], "full_name": row["full_name"], "role_name": row["role_name"]}
        log_audit(user_info, "login_success", "Users", row["id"], {}, request.client.host if request.client else "")
        return {"token": token, "user": user_info}
    finally:
        conn.close()


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME)
    return {"ok": True}


@app.get("/api/auth/me")
def me(user: dict = Depends(get_current_user)):
    return {"user": user}


# ---------- Public Viewer APIs (Strict published + approved + public filter) ----------
@app.get("/api/public/bootstrap")
def public_bootstrap():
    conn = get_conn()
    try:
        settings = dict(conn.execute("SELECT * FROM SiteSettings WHERE id = 1").fetchone())
        ticker = dict(conn.execute("SELECT * FROM TickerSettings WHERE id = 1").fetchone())
        channels = [dict(r) for r in conn.execute("SELECT * FROM Channels WHERE is_visible = 1 ORDER BY sort_order, channel_number").fetchall()]
        programs = [dict(r) for r in conn.execute("SELECT * FROM Programs WHERE is_active = 1 ORDER BY id").fetchall()]
        episodes = [
            _parse_episode_row(r)
            for r in conn.execute(
                """SELECT e.*, c.name AS channel_name, c.channel_number, p.title AS program_title,
                          t.name AS tokkatsu_category_name
                   FROM Episodes e
                   JOIN Channels c ON e.channel_id = c.id
                   JOIN Programs p ON e.program_id = p.id
                   LEFT JOIN TokkatsuCategories t ON e.tokkatsu_category_id = t.id
                   WHERE e.status = 'published' AND e.approval_status = 'approved' AND e.visibility = 'public' AND c.is_visible = 1
                   ORDER BY c.channel_number, e.id"""
            ).fetchall()
        ]
        live_streams = [dict(r) for r in conn.execute("SELECT * FROM LiveStreams ORDER BY scheduled_start ASC").fetchall()]
        for ls in live_streams:
            ls["targeted_skills"] = json.loads(ls.get("targeted_skills_json") or "[]")
            ls["targeted_values"] = json.loads(ls.get("targeted_values_json") or "[]")
        schedules = [
            dict(r)
            for r in conn.execute(
                """SELECT s.*, c.channel_number, c.name AS channel_name, p.title AS program_title,
                          e.episode_number, e.title AS episode_title
                   FROM BroadcastSchedules s
                   JOIN Channels c ON s.channel_id = c.id
                   JOIN Programs p ON s.program_id = p.id
                   LEFT JOIN Episodes e ON s.episode_id = e.id
                   WHERE c.is_visible = 1
                   ORDER BY s.start_time ASC"""
            ).fetchall()
        ]
        intros = [dict(r) for r in conn.execute("SELECT * FROM Intros WHERE is_enabled = 1 ORDER BY sort_order").fetchall()]
        interstitials = [dict(r) for r in conn.execute("SELECT * FROM Interstitials WHERE is_enabled = 1 ORDER BY sort_order").fetchall()]
        tokkatsu_categories = [dict(r) for r in conn.execute("SELECT * FROM TokkatsuCategories ORDER BY sort_order, id").fetchall()]
        skills = [dict(r) for r in conn.execute("SELECT * FROM Skills ORDER BY id").fetchall()]
        values = [dict(r) for r in conn.execute("SELECT * FROM EducationalValues ORDER BY id").fetchall()]
        return {
            "server_time_cairo": datetime.now(CAIRO_TZ).isoformat(),
            "settings": settings,
            "ticker": ticker,
            "channels": channels,
            "programs": programs,
            "episodes": episodes,
            "live_streams": live_streams,
            "schedules": schedules,
            "intros": intros,
            "interstitials": interstitials,
            "tokkatsu_categories": tokkatsu_categories,
            "skills": skills,
            "values": values,
        }
    finally:
        conn.close()


@app.get("/api/public/search")
def public_search(
    q: str = Query("", max_length=120),
    channel_id: int | None = None,
    tokkatsu: str = "",
    skill: str = "",
    grade: str = "",
):
    conn = get_conn()
    try:
        sql = """SELECT e.*, c.name AS channel_name, c.channel_number, p.title AS program_title,
                        t.name AS tokkatsu_category_name
                 FROM Episodes e
                 JOIN Channels c ON e.channel_id = c.id
                 JOIN Programs p ON e.program_id = p.id
                 LEFT JOIN TokkatsuCategories t ON e.tokkatsu_category_id = t.id
                 WHERE e.status = 'published' AND e.approval_status = 'approved' AND e.visibility = 'public' AND c.is_visible = 1"""
        params: list[Any] = []
        if channel_id:
            sql += " AND e.channel_id = ?"
            params.append(channel_id)
        if q.strip():
            like = f"%{q.strip()}%"
            sql += """ AND (e.title LIKE ? OR p.title LIKE ? OR c.name LIKE ? OR e.class_name LIKE ?
                            OR e.presenter_name LIKE ? OR e.activity_type LIKE ? OR e.episode_number LIKE ?
                            OR e.objective LIKE ? OR e.tokkatsu_philosophy LIKE ?)"""
            params.extend([like] * 9)
        if tokkatsu.strip():
            sql += " AND (t.name LIKE ? OR e.tokkatsu_philosophy LIKE ?)"
            params.extend([f"%{tokkatsu.strip()}%"] * 2)
        if skill.strip():
            sql += " AND (e.targeted_skills_json LIKE ? OR e.observed_skills_json LIKE ?)"
            params.extend([f"%{skill.strip()}%"] * 2)
        if grade.strip():
            sql += " AND e.grade_level LIKE ?"
            params.append(f"%{grade.strip()}%")
        sql += " ORDER BY e.air_date DESC, e.id DESC"
        rows = [_parse_episode_row(r) for r in conn.execute(sql, params).fetchall()]
        return {"count": len(rows), "episodes": rows}
    finally:
        conn.close()


@app.post("/api/public/favorites")
def toggle_favorite(payload: ViewerActionPayload):
    conn = get_conn()
    try:
        exists = conn.execute(
            "SELECT id FROM Favorites WHERE viewer_token = ? AND episode_id = ?",
            (payload.viewer_token, payload.episode_id),
        ).fetchone()
        if exists:
            conn.execute("DELETE FROM Favorites WHERE id = ?", (exists["id"],))
            conn.commit()
            return {"favorited": False}
        conn.execute(
            "INSERT INTO Favorites (viewer_token, episode_id) VALUES (?, ?)",
            (payload.viewer_token, payload.episode_id),
        )
        conn.commit()
        return {"favorited": True}
    finally:
        conn.close()


@app.post("/api/public/watch-history")
def save_watch_history(payload: ViewerActionPayload):
    conn = get_conn()
    try:
        conn.execute(
            """INSERT INTO WatchHistory (viewer_token, episode_id, last_position_seconds, completed, updated_at)
               VALUES (?, ?, ?, ?, datetime('now'))
               ON CONFLICT(viewer_token, episode_id)
               DO UPDATE SET last_position_seconds = excluded.last_position_seconds,
                             completed = excluded.completed,
                             updated_at = datetime('now')""",
            (payload.viewer_token, payload.episode_id, payload.last_position_seconds, int(payload.completed)),
        )
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


@app.post("/api/public/analytics/view")
def record_view(episode_id: int | None = None, channel_id: int | None = None, viewer_token: str = "guest"):
    conn = get_conn()
    try:
        enabled = conn.execute("SELECT analytics_enabled FROM SiteSettings WHERE id = 1").fetchone()["analytics_enabled"]
        if enabled:
            conn.execute(
                "INSERT INTO Analytics (episode_id, channel_id, event_type, viewer_token) VALUES (?, ?, 'view', ?)",
                (episode_id, channel_id, viewer_token),
            )
            conn.commit()
        return {"recorded": bool(enabled)}
    finally:
        conn.close()


# ---------- Protected Broadcast Control Room APIs ----------
ADMIN_ROLES = ("Super Admin", "Content Manager", "Educational Supervisor")
CONTENT_ROLES = ("Super Admin", "Content Manager")


@app.get("/api/admin/dashboard")
def admin_dashboard(user: dict = Depends(require_roles(*ADMIN_ROLES))):
    conn = get_conn()
    try:
        total_channels = conn.execute("SELECT COUNT(*) FROM Channels").fetchone()[0]
        total_programs = conn.execute("SELECT COUNT(*) FROM Programs").fetchone()[0]
        published_episodes = conn.execute("SELECT COUNT(*) FROM Episodes WHERE status = 'published'").fetchone()[0]
        unpublished_episodes = conn.execute("SELECT COUNT(*) FROM Episodes WHERE status != 'published'").fetchone()[0]
        upcoming_live = [dict(r) for r in conn.execute("SELECT * FROM LiveStreams WHERE status IN ('scheduled', 'live') ORDER BY scheduled_start ASC").fetchall()]
        recent_episodes = [dict(r) for r in conn.execute("SELECT id, episode_number, title, status, approval_status, created_at FROM Episodes ORDER BY id DESC LIMIT 8").fetchall()]
        total_views = conn.execute("SELECT COUNT(*) FROM Analytics WHERE event_type = 'view'").fetchone()[0]
        return {
            "total_channels": total_channels,
            "total_programs": total_programs,
            "published_episodes": published_episodes,
            "unpublished_episodes": unpublished_episodes,
            "upcoming_live": upcoming_live,
            "recent_episodes": recent_episodes,
            "total_views": total_views,
        }
    finally:
        conn.close()


# Channels CRUD
@app.get("/api/admin/channels")
def admin_list_channels(user: dict = Depends(require_roles(*ADMIN_ROLES))):
    conn = get_conn()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM Channels ORDER BY sort_order, channel_number").fetchall()]
    finally:
        conn.close()


@app.post("/api/admin/channels", status_code=201)
def admin_create_channel(payload: ChannelPayload, user: dict = Depends(require_roles(*CONTENT_ROLES))):
    conn = get_conn()
    try:
        slug = payload.slug or f"ch-{payload.channel_number}-{uuid.uuid4().hex[:6]}"
        if payload.is_default:
            conn.execute("UPDATE Channels SET is_default = 0")
        cur = conn.execute(
            """INSERT INTO Channels
               (channel_number, name, slug, description, logo_url, accent_color, icon, sort_order, is_visible, is_default, is_live_channel, is_demo)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                payload.channel_number, payload.name, slug, payload.description, payload.logo_url,
                payload.accent_color, payload.icon, payload.sort_order or payload.channel_number,
                int(payload.is_visible), int(payload.is_default), int(payload.is_live_channel), int(payload.is_demo),
            ),
        )
        conn.commit()
        ch_id = cur.lastrowid
        log_audit(user, "create_channel", "Channels", ch_id, {"name": payload.name, "number": payload.channel_number})
        return dict(conn.execute("SELECT * FROM Channels WHERE id = ?", (ch_id,)).fetchone())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


@app.put("/api/admin/channels/{channel_id}")
def admin_update_channel(channel_id: int, payload: ChannelPayload, user: dict = Depends(require_roles(*CONTENT_ROLES))):
    conn = get_conn()
    try:
        if payload.is_default:
            conn.execute("UPDATE Channels SET is_default = 0")
        cur = conn.execute(
            """UPDATE Channels SET channel_number=?, name=?, description=?, logo_url=?, accent_color=?, icon=?,
               sort_order=?, is_visible=?, is_default=?, is_live_channel=?, is_demo=? WHERE id=?""",
            (
                payload.channel_number, payload.name, payload.description, payload.logo_url, payload.accent_color,
                payload.icon, payload.sort_order, int(payload.is_visible), int(payload.is_default),
                int(payload.is_live_channel), int(payload.is_demo), channel_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Channel not found")
        conn.commit()
        log_audit(user, "update_channel", "Channels", channel_id, {"name": payload.name})
        return dict(conn.execute("SELECT * FROM Channels WHERE id = ?", (channel_id,)).fetchone())
    finally:
        conn.close()


@app.delete("/api/admin/channels/{channel_id}")
def admin_delete_channel(channel_id: int, user: dict = Depends(require_roles(*CONTENT_ROLES))):
    conn = get_conn()
    try:
        cur = conn.execute("DELETE FROM Channels WHERE id = ?", (channel_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Channel not found")
        conn.commit()
        log_audit(user, "delete_channel", "Channels", channel_id, {})
        return {"deleted": True, "id": channel_id}
    finally:
        conn.close()


# Programs CRUD
@app.get("/api/admin/programs")
def admin_list_programs(user: dict = Depends(require_roles(*ADMIN_ROLES))):
    conn = get_conn()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM Programs ORDER BY id DESC").fetchall()]
    finally:
        conn.close()


@app.post("/api/admin/programs", status_code=201)
def admin_create_program(payload: ProgramPayload, user: dict = Depends(require_roles(*CONTENT_ROLES))):
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO Programs (channel_id, title, description, cover_image_url, playback_mode, is_active, is_demo) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (payload.channel_id, payload.title, payload.description, payload.cover_image_url, payload.playback_mode, int(payload.is_active), int(payload.is_demo)),
        )
        conn.commit()
        pid = cur.lastrowid
        log_audit(user, "create_program", "Programs", pid, {"title": payload.title})
        return dict(conn.execute("SELECT * FROM Programs WHERE id = ?", (pid,)).fetchone())
    finally:
        conn.close()


# Episodes CRUD + Educational Review
@app.get("/api/admin/episodes")
def admin_list_episodes(user: dict = Depends(require_roles(*ADMIN_ROLES))):
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM Episodes ORDER BY id DESC").fetchall()
        return [_parse_episode_row(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/admin/episodes", status_code=201)
def admin_create_episode(payload: EpisodePayload, user: dict = Depends(require_roles(*CONTENT_ROLES))):
    conn = get_conn()
    try:
        cur = conn.execute(
            """INSERT INTO Episodes (
                channel_id, program_id, episode_number, title, class_name, grade_level,
                presenter_name, crew_names, activity_type, recorded_date, air_date, duration_seconds,
                cover_image_url, description, objective, tokkatsu_category_id, tokkatsu_philosophy,
                targeted_skills_json, observed_skills_json, targeted_values_json,
                educational_impact, impact_indicators, video_source_type, video_url,
                status, scheduled_publish_at, approval_status, guardian_consent_verified,
                visibility, is_demo, created_by
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                payload.channel_id, payload.program_id, payload.episode_number, payload.title,
                payload.class_name, payload.grade_level, payload.presenter_name, payload.crew_names,
                payload.activity_type, payload.recorded_date, payload.air_date, payload.duration_seconds,
                payload.cover_image_url, payload.description, payload.objective, payload.tokkatsu_category_id,
                payload.tokkatsu_philosophy,
                json.dumps(payload.targeted_skills, ensure_ascii=False),
                json.dumps(payload.observed_skills, ensure_ascii=False),
                json.dumps(payload.targeted_values, ensure_ascii=False),
                payload.educational_impact, payload.impact_indicators, payload.video_source_type, payload.video_url,
                payload.status, payload.scheduled_publish_at, payload.approval_status,
                int(payload.guardian_consent_verified), payload.visibility, int(payload.is_demo), user["id"],
            ),
        )
        conn.commit()
        eid = cur.lastrowid
        log_audit(user, "create_episode", "Episodes", eid, {"title": payload.title, "status": payload.status})
        return _parse_episode_row(conn.execute("SELECT * FROM Episodes WHERE id = ?", (eid,)).fetchone())
    finally:
        conn.close()


@app.put("/api/admin/episodes/{episode_id}")
def admin_update_episode(episode_id: int, payload: EpisodePayload, user: dict = Depends(require_roles(*ADMIN_ROLES))):
    conn = get_conn()
    try:
        cur = conn.execute(
            """UPDATE Episodes SET
                channel_id=?, program_id=?, episode_number=?, title=?, class_name=?, grade_level=?,
                presenter_name=?, crew_names=?, activity_type=?, recorded_date=?, air_date=?, duration_seconds=?,
                cover_image_url=?, description=?, objective=?, tokkatsu_category_id=?, tokkatsu_philosophy=?,
                targeted_skills_json=?, observed_skills_json=?, targeted_values_json=?,
                educational_impact=?, impact_indicators=?, video_source_type=?, video_url=?,
                status=?, scheduled_publish_at=?, approval_status=?, guardian_consent_verified=?,
                visibility=?, is_demo=?, updated_at=datetime('now')
               WHERE id=?""",
            (
                payload.channel_id, payload.program_id, payload.episode_number, payload.title,
                payload.class_name, payload.grade_level, payload.presenter_name, payload.crew_names,
                payload.activity_type, payload.recorded_date, payload.air_date, payload.duration_seconds,
                payload.cover_image_url, payload.description, payload.objective, payload.tokkatsu_category_id,
                payload.tokkatsu_philosophy,
                json.dumps(payload.targeted_skills, ensure_ascii=False),
                json.dumps(payload.observed_skills, ensure_ascii=False),
                json.dumps(payload.targeted_values, ensure_ascii=False),
                payload.educational_impact, payload.impact_indicators, payload.video_source_type, payload.video_url,
                payload.status, payload.scheduled_publish_at, payload.approval_status,
                int(payload.guardian_consent_verified), payload.visibility, int(payload.is_demo), episode_id,
            ),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Episode not found")
        conn.commit()
        log_audit(user, "update_episode", "Episodes", episode_id, {"title": payload.title, "approval": payload.approval_status})
        return _parse_episode_row(conn.execute("SELECT * FROM Episodes WHERE id = ?", (episode_id,)).fetchone())
    finally:
        conn.close()


@app.delete("/api/admin/episodes/{episode_id}")
def admin_delete_episode(episode_id: int, user: dict = Depends(require_roles(*CONTENT_ROLES))):
    conn = get_conn()
    try:
        cur = conn.execute("DELETE FROM Episodes WHERE id = ?", (episode_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Episode not found")
        conn.commit()
        log_audit(user, "delete_episode", "Episodes", episode_id, {})
        return {"deleted": True, "id": episode_id}
    finally:
        conn.close()


@app.post("/api/admin/video/validate")
def admin_validate_video(source_type: str = "mp4", video_url: str = "", user: dict = Depends(require_roles(*ADMIN_ROLES))):
    return _validate_video_url(source_type, video_url)


# Ticker Settings
@app.put("/api/admin/ticker")
def admin_update_ticker(payload: TickerPayload, user: dict = Depends(require_roles(*ADMIN_ROLES))):
    conn = get_conn()
    try:
        conn.execute(
            """UPDATE TickerSettings SET is_enabled=?, auto_generate=?, custom_text=?, speed_seconds=?,
               display_mode=?, display_duration_seconds=?, font_size_px=?, text_color=?, bg_color=?,
               accent_color=?, position=?, updated_at=datetime('now') WHERE id = 1""",
            (
                int(payload.is_enabled), int(payload.auto_generate), payload.custom_text, payload.speed_seconds,
                payload.display_mode, payload.display_duration_seconds, payload.font_size_px,
                payload.text_color, payload.bg_color, payload.accent_color, payload.position,
            ),
        )
        conn.commit()
        log_audit(user, "update_ticker", "TickerSettings", 1, payload.model_dump())
        return dict(conn.execute("SELECT * FROM TickerSettings WHERE id = 1").fetchone())
    finally:
        conn.close()


# Live Streams
@app.post("/api/admin/live", status_code=201)
def admin_create_live(payload: LiveStreamPayload, user: dict = Depends(require_roles(*CONTENT_ROLES))):
    conn = get_conn()
    try:
        cur = conn.execute(
            """INSERT INTO LiveStreams (
                channel_id, event_title, presenter_name, stream_url, stream_type,
                scheduled_start, scheduled_end, status, waiting_screen_image,
                objective, tokkatsu_philosophy, targeted_skills_json, targeted_values_json, is_demo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                payload.channel_id, payload.event_title, payload.presenter_name, payload.stream_url,
                payload.stream_type, payload.scheduled_start, payload.scheduled_end, payload.status,
                payload.waiting_screen_image, payload.objective, payload.tokkatsu_philosophy,
                json.dumps(payload.targeted_skills, ensure_ascii=False),
                json.dumps(payload.targeted_values, ensure_ascii=False), int(payload.is_demo),
            ),
        )
        conn.commit()
        lid = cur.lastrowid
        log_audit(user, "create_live_stream", "LiveStreams", lid, {"title": payload.event_title})
        return dict(conn.execute("SELECT * FROM LiveStreams WHERE id = ?", (lid,)).fetchone())
    finally:
        conn.close()


@app.patch("/api/admin/live/{live_id}/status")
def admin_set_live_status(live_id: int, new_status: str = Query(..., pattern="^(scheduled|live|ended)$"), user: dict = Depends(require_roles(*CONTENT_ROLES))):
    conn = get_conn()
    try:
        cur = conn.execute("UPDATE LiveStreams SET status=?, updated_at=datetime('now') WHERE id=?", (new_status, live_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Live stream not found")
        conn.commit()
        log_audit(user, "set_live_status", "LiveStreams", live_id, {"status": new_status})
        return dict(conn.execute("SELECT * FROM LiveStreams WHERE id = ?", (live_id,)).fetchone())
    finally:
        conn.close()


# Intros & Interstitials
@app.post("/api/admin/intros", status_code=201)
def admin_create_intro(payload: IntroPayload, user: dict = Depends(require_roles(*CONTENT_ROLES))):
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO Intros (title, intro_type, channel_id, program_id, media_url, duration_seconds, sort_order, is_enabled) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (payload.title, payload.intro_type, payload.channel_id, payload.program_id, payload.media_url, payload.duration_seconds, payload.sort_order, int(payload.is_enabled)),
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM Intros WHERE id = ?", (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


@app.post("/api/admin/interstitials", status_code=201)
def admin_create_interstitial(payload: InterstitialPayload, user: dict = Depends(require_roles(*CONTENT_ROLES))):
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO Interstitials (title, interstitial_type, caption_text, channel_id, program_id, media_url, duration_seconds, trigger_point, sort_order, is_enabled) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (payload.title, payload.interstitial_type, payload.caption_text, payload.channel_id, payload.program_id, payload.media_url, payload.duration_seconds, payload.trigger_point, payload.sort_order, int(payload.is_enabled)),
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM Interstitials WHERE id = ?", (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


# Tokkatsu Categories
@app.post("/api/admin/tokkatsu-categories", status_code=201)
def admin_create_tokkatsu(payload: TokkatsuPayload, user: dict = Depends(require_roles(*ADMIN_ROLES))):
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO TokkatsuCategories (name, description, is_system, sort_order) VALUES (?, ?, 0, ?)",
            (payload.name.strip(), payload.description, payload.sort_order),
        )
        conn.commit()
        log_audit(user, "create_tokkatsu_category", "TokkatsuCategories", cur.lastrowid, {"name": payload.name})
        return dict(conn.execute("SELECT * FROM TokkatsuCategories WHERE id = ?", (cur.lastrowid,)).fetchone())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


# Visual Identity / Site Settings (Super Admin only)
@app.put("/api/admin/settings")
def admin_update_settings(payload: SiteSettingsPayload, user: dict = Depends(require_roles("Super Admin"))):
    conn = get_conn()
    try:
        conn.execute(
            """UPDATE SiteSettings SET tv_name_ar=?, tv_name_en=?, short_name=?, slogan_ar=?, logo_url=?,
               studio_bg_url=?, primary_color=?, sakura_color=?, gold_color=?, crimson_color=?,
               tv_frame_style=?, remote_style=?, intro_music_url=?, welcome_message=?,
               reduced_motion_default=?, analytics_enabled=?, updated_at=datetime('now') WHERE id = 1""",
            (
                payload.tv_name_ar, payload.tv_name_en, payload.short_name, payload.slogan_ar, payload.logo_url,
                payload.studio_bg_url, payload.primary_color, payload.sakura_color, payload.gold_color,
                payload.crimson_color, payload.tv_frame_style, payload.remote_style, payload.intro_music_url,
                payload.welcome_message, int(payload.reduced_motion_default), int(payload.analytics_enabled),
            ),
        )
        conn.commit()
        log_audit(user, "update_site_settings", "SiteSettings", 1, {"tv_name_ar": payload.tv_name_ar})
        return dict(conn.execute("SELECT * FROM SiteSettings WHERE id = 1").fetchone())
    finally:
        conn.close()


# Users & Roles (Super Admin only)
@app.get("/api/admin/users")
def admin_list_users(user: dict = Depends(require_roles("Super Admin"))):
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT u.id, u.username, u.full_name, u.email, u.is_active, u.created_at, u.last_login_at, r.name AS role_name FROM Users u JOIN Roles r ON u.role_id = r.id ORDER BY u.id"
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/admin/users", status_code=201)
def admin_create_user(payload: UserCreatePayload, user: dict = Depends(require_roles("Super Admin"))):
    conn = get_conn()
    try:
        role_row = conn.execute("SELECT id FROM Roles WHERE name = ?", (payload.role_name,)).fetchone()
        if not role_row:
            raise HTTPException(status_code=400, detail="Invalid role name")
        pw_hash = hash_password(payload.password)
        cur = conn.execute(
            "INSERT INTO Users (username, full_name, email, password_hash, role_id) VALUES (?, ?, ?, ?, ?)",
            (payload.username.strip(), payload.full_name.strip(), payload.email, pw_hash, role_row["id"]),
        )
        conn.commit()
        log_audit(user, "create_user", "Users", cur.lastrowid, {"username": payload.username, "role": payload.role_name})
        return {"id": cur.lastrowid, "username": payload.username, "role_name": payload.role_name}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    finally:
        conn.close()


# Audit Logs, Media Upload & Backup/Restore
@app.get("/api/admin/audit-logs")
def admin_audit_logs(limit: int = 50, user: dict = Depends(require_roles("Super Admin"))):
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM AuditLogs ORDER BY id DESC LIMIT ?", (min(limit, 200),)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/admin/media/upload")
async def admin_upload_media(file: UploadFile = File(...), visibility: str = "private", user: dict = Depends(require_roles(*CONTENT_ROLES))):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTS:
        raise HTTPException(status_code=400, detail=f"نوع الملف غير مدعوم: {ext}")
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="حجم الملف يتجاوز الحد المسموح.")
    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest = UPLOADS_DIR / safe_name
    dest.write_bytes(data)
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO MediaFiles (filename, original_name, mime_type, size_bytes, storage_path, visibility, uploaded_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (safe_name, file.filename or safe_name, file.content_type or "application/octet-stream", len(data), str(dest), visibility, user["id"]),
        )
        conn.commit()
        log_audit(user, "upload_media", "MediaFiles", cur.lastrowid, {"original_name": file.filename})
        return {"id": cur.lastrowid, "url": f"/uploads/{safe_name}", "size_bytes": len(data)}
    finally:
        conn.close()




class ChunkInitPayload(BaseModel):
    filename: str
    mime_type: str = "video/mp4"
    total_size: int = 0
    visibility: str = "private"


@app.post("/api/admin/media/upload/init")
def admin_chunk_init(payload: ChunkInitPayload, user: dict = Depends(require_roles(*CONTENT_ROLES))):
    ext = Path(payload.filename or "").suffix.lower()
    if ext not in ALLOWED_VIDEO_EXTS:
        raise HTTPException(status_code=400, detail=f"نوع الملف غير مدعوم: {ext}")
    if payload.total_size > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail=f"حجم الفيديو يتجاوز الحد المسموح ({MAX_UPLOAD_BYTES // (1024 * 1024)} MB).")
    upload_id = uuid.uuid4().hex
    meta = {
        "upload_id": upload_id,
        "original_name": payload.filename,
        "ext": ext,
        "mime_type": payload.mime_type,
        "visibility": payload.visibility,
        "user_id": user["id"],
        "received_bytes": 0,
    }
    (CHUNK_TMP_DIR / f"{upload_id}.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    (CHUNK_TMP_DIR / f"{upload_id}.part").write_bytes(b"")
    return {"upload_id": upload_id, "max_bytes": MAX_UPLOAD_BYTES}


@app.post("/api/admin/media/upload/chunk")
async def admin_chunk_append(
    upload_id: str = Query(...),
    chunk: UploadFile = File(...),
    user: dict = Depends(require_roles(*CONTENT_ROLES)),
):
    safe_id = re.sub(r"[^a-f0-9]", "", upload_id)
    meta_path = CHUNK_TMP_DIR / f"{safe_id}.json"
    part_path = CHUNK_TMP_DIR / f"{safe_id}.part"
    if not meta_path.exists() or not part_path.exists():
        raise HTTPException(status_code=404, detail="جلسة الرفع غير موجودة أو منتهية")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    data = await chunk.read()
    new_size = meta["received_bytes"] + len(data)
    if new_size > MAX_UPLOAD_BYTES:
        part_path.unlink(missing_ok=True)
        meta_path.unlink(missing_ok=True)
        raise HTTPException(status_code=413, detail="تجاوز الملف الحد الأقصى المسموح به")
    with open(part_path, "ab") as f:
        f.write(data)
    meta["received_bytes"] = new_size
    meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    return {"upload_id": safe_id, "received_bytes": new_size}


@app.post("/api/admin/media/upload/complete")
def admin_chunk_complete(upload_id: str = Query(...), user: dict = Depends(require_roles(*CONTENT_ROLES))):
    safe_id = re.sub(r"[^a-f0-9]", "", upload_id)
    meta_path = CHUNK_TMP_DIR / f"{safe_id}.json"
    part_path = CHUNK_TMP_DIR / f"{safe_id}.part"
    if not meta_path.exists() or not part_path.exists():
        raise HTTPException(status_code=404, detail="جلسة الرفع غير موجودة")
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    final_name = f"{safe_id}{meta['ext']}"
    dest = UPLOADS_DIR / final_name
    part_path.replace(dest)
    meta_path.unlink(missing_ok=True)
    size_bytes = dest.stat().st_size
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO MediaFiles (filename, original_name, mime_type, size_bytes, storage_path, visibility, uploaded_by) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (final_name, meta["original_name"], meta["mime_type"], size_bytes, str(dest), meta["visibility"], user["id"]),
        )
        conn.commit()
        log_audit(user, "upload_media_chunked", "MediaFiles", cur.lastrowid, {"original_name": meta["original_name"], "size_bytes": size_bytes})
        return {"id": cur.lastrowid, "url": f"/uploads/{final_name}", "size_bytes": size_bytes}
    finally:
        conn.close()


@app.get("/api/admin/backup")
def admin_backup(user: dict = Depends(require_roles("Super Admin"))):
    conn = get_conn()
    try:
        tables = [
            "Schools", "Classes", "Channels", "Programs", "Presenters", "TokkatsuCategories",
            "Skills", "EducationalValues", "Episodes", "LiveStreams", "BroadcastSchedules",
            "Intros", "Interstitials", "TickerSettings", "SiteSettings",
        ]
        snapshot = {t: [dict(r) for r in conn.execute(f"SELECT * FROM {t}").fetchall()] for t in tables}
        log_audit(user, "export_backup", "System", "all", {"tables": len(tables)})
        return {"exported_at": datetime.now(CAIRO_TZ).isoformat(), "schema_version": "1.0", "data": snapshot}
    finally:
        conn.close()


# ---------- Frontend Static Serving ----------
if (FRONTEND_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR / "assets")), name="assets")


@app.get("/uploads/{filename}")
def serve_upload(filename: str):
    safe = Path(filename).name
    target = UPLOADS_DIR / safe
    if not target.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(str(target))


@app.get("/", response_class=HTMLResponse)
@app.get("/admin", response_class=HTMLResponse)
@app.get("/admin/login", response_class=HTMLResponse)
def serve_spa():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        return HTMLResponse("<h1>Fawzy Fayaz Mirai TV</h1><p>Frontend not built yet.</p>")
    return HTMLResponse(index_file.read_text(encoding="utf-8"))
