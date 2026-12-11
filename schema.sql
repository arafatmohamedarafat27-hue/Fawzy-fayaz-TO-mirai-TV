-- Fawzy Fayaz Mirai TV — Complete 22-Table Relational Schema (SQLite 3)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS Roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE, -- 'Super Admin', 'Content Manager', 'Educational Supervisor', 'Viewer'
    description TEXT NOT NULL,
    permissions_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS Users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE,
    password_hash TEXT NOT NULL,
    role_id INTEGER NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    last_login_at TEXT,
    FOREIGN KEY (role_id) REFERENCES Roles(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS Schools (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    governorate TEXT DEFAULT '',
    code TEXT UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS Classes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    school_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    grade_level TEXT NOT NULL,
    academic_year TEXT DEFAULT '2026-2027',
    FOREIGN KEY (school_id) REFERENCES Schools(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS Channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_number INTEGER NOT NULL UNIQUE,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT '',
    logo_url TEXT DEFAULT '',
    accent_color TEXT NOT NULL DEFAULT '#E94560',
    icon TEXT NOT NULL DEFAULT 'tv',
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_visible INTEGER NOT NULL DEFAULT 1,
    is_default INTEGER NOT NULL DEFAULT 0,
    is_live_channel INTEGER NOT NULL DEFAULT 0,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS Programs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    cover_image_url TEXT DEFAULT '',
    playback_mode TEXT NOT NULL DEFAULT 'vod', -- vod, sequential, scheduled, live
    is_active INTEGER NOT NULL DEFAULT 1,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (channel_id) REFERENCES Channels(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS Presenters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    role_title TEXT DEFAULT 'مقدم برنامج',
    school_id INTEGER,
    bio TEXT DEFAULT '',
    FOREIGN KEY (school_id) REFERENCES Schools(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS TokkatsuCategories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT '',
    is_system INTEGER NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS Skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    icon TEXT DEFAULT 'sparkles',
    category TEXT DEFAULT 'مهارات حياتية'
);

CREATE TABLE IF NOT EXISTS EducationalValues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS Episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL,
    program_id INTEGER NOT NULL,
    episode_number TEXT NOT NULL,
    title TEXT NOT NULL,
    school_id INTEGER,
    class_id INTEGER,
    class_name TEXT DEFAULT '',
    grade_level TEXT DEFAULT '',
    presenter_id INTEGER,
    presenter_name TEXT DEFAULT '',
    crew_names TEXT DEFAULT '',
    activity_type TEXT DEFAULT '',
    recorded_date TEXT DEFAULT '',
    air_date TEXT DEFAULT '',
    duration_seconds INTEGER NOT NULL DEFAULT 300,
    cover_image_url TEXT DEFAULT '',
    description TEXT DEFAULT '',
    objective TEXT NOT NULL DEFAULT '',
    tokkatsu_category_id INTEGER,
    tokkatsu_philosophy TEXT NOT NULL DEFAULT '',
    targeted_skills_json TEXT NOT NULL DEFAULT '[]',
    observed_skills_json TEXT NOT NULL DEFAULT '[]',
    targeted_values_json TEXT NOT NULL DEFAULT '[]',
    educational_impact TEXT DEFAULT '',
    impact_indicators TEXT DEFAULT '',
    video_source_type TEXT NOT NULL DEFAULT 'demo', -- mp4, youtube, vimeo, direct, webm, hls, live, cloud, demo
    video_url TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft', -- draft, scheduled, published
    scheduled_publish_at TEXT,
    approval_status TEXT NOT NULL DEFAULT 'pending', -- pending, approved, rejected
    guardian_consent_verified INTEGER NOT NULL DEFAULT 0,
    visibility TEXT NOT NULL DEFAULT 'public', -- public, private
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_by INTEGER,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (channel_id) REFERENCES Channels(id) ON DELETE CASCADE,
    FOREIGN KEY (program_id) REFERENCES Programs(id) ON DELETE CASCADE,
    FOREIGN KEY (school_id) REFERENCES Schools(id) ON DELETE SET NULL,
    FOREIGN KEY (class_id) REFERENCES Classes(id) ON DELETE SET NULL,
    FOREIGN KEY (presenter_id) REFERENCES Presenters(id) ON DELETE SET NULL,
    FOREIGN KEY (tokkatsu_category_id) REFERENCES TokkatsuCategories(id) ON DELETE SET NULL,
    FOREIGN KEY (created_by) REFERENCES Users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS LiveStreams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL,
    event_title TEXT NOT NULL,
    presenter_name TEXT DEFAULT '',
    stream_url TEXT DEFAULT '',
    stream_type TEXT NOT NULL DEFAULT 'hls', -- hls, youtube, vimeo, mp4
    scheduled_start TEXT NOT NULL, -- ISO8601 Africa/Cairo
    scheduled_end TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'scheduled', -- scheduled, live, ended
    waiting_screen_image TEXT DEFAULT '',
    objective TEXT DEFAULT '',
    tokkatsu_philosophy TEXT DEFAULT '',
    targeted_skills_json TEXT NOT NULL DEFAULT '[]',
    targeted_values_json TEXT NOT NULL DEFAULT '[]',
    archived_episode_id INTEGER,
    is_demo INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (channel_id) REFERENCES Channels(id) ON DELETE CASCADE,
    FOREIGN KEY (archived_episode_id) REFERENCES Episodes(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS BroadcastSchedules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id INTEGER NOT NULL,
    program_id INTEGER NOT NULL,
    episode_id INTEGER,
    day_scope TEXT NOT NULL DEFAULT 'today', -- today, tomorrow, week
    start_time TEXT NOT NULL, -- ISO8601 Africa/Cairo
    end_time TEXT NOT NULL,
    playback_mode TEXT NOT NULL DEFAULT 'scheduled', -- vod, sequential, scheduled, live
    status TEXT NOT NULL DEFAULT 'upcoming', -- live, airing, upcoming, ended
    timezone TEXT NOT NULL DEFAULT 'Africa/Cairo',
    FOREIGN KEY (channel_id) REFERENCES Channels(id) ON DELETE CASCADE,
    FOREIGN KEY (program_id) REFERENCES Programs(id) ON DELETE CASCADE,
    FOREIGN KEY (episode_id) REFERENCES Episodes(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS Intros (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    intro_type TEXT NOT NULL DEFAULT 'channel', -- channel, program, presenter
    channel_id INTEGER,
    program_id INTEGER,
    media_url TEXT DEFAULT '',
    duration_seconds INTEGER NOT NULL DEFAULT 6,
    sort_order INTEGER NOT NULL DEFAULT 1,
    is_enabled INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (channel_id) REFERENCES Channels(id) ON DELETE CASCADE,
    FOREIGN KEY (program_id) REFERENCES Programs(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS Interstitials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    interstitial_type TEXT NOT NULL DEFAULT 'coming_up', -- coming_up, stay_tuned, next_episode, end_program, values_clip
    caption_text TEXT DEFAULT '',
    channel_id INTEGER,
    program_id INTEGER,
    media_url TEXT DEFAULT '',
    duration_seconds INTEGER NOT NULL DEFAULT 5,
    trigger_point TEXT NOT NULL DEFAULT 'between_episodes', -- before_episode, between_episodes, end_program
    sort_order INTEGER NOT NULL DEFAULT 1,
    is_enabled INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (channel_id) REFERENCES Channels(id) ON DELETE CASCADE,
    FOREIGN KEY (program_id) REFERENCES Programs(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS TickerSettings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    is_enabled INTEGER NOT NULL DEFAULT 1,
    auto_generate INTEGER NOT NULL DEFAULT 1,
    custom_text TEXT DEFAULT '',
    speed_seconds INTEGER NOT NULL DEFAULT 28,
    display_mode TEXT NOT NULL DEFAULT 'always', -- always, start_only
    display_duration_seconds INTEGER NOT NULL DEFAULT 60,
    font_size_px INTEGER NOT NULL DEFAULT 15,
    text_color TEXT NOT NULL DEFAULT '#FFF8F0',
    bg_color TEXT NOT NULL DEFAULT 'rgba(7, 11, 25, 0.90)',
    accent_color TEXT NOT NULL DEFAULT '#F4A261',
    position TEXT NOT NULL DEFAULT 'bottom', -- bottom, top
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS MediaFiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    original_name TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes INTEGER NOT NULL DEFAULT 0,
    storage_path TEXT NOT NULL,
    visibility TEXT NOT NULL DEFAULT 'private',
    uploaded_by INTEGER,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (uploaded_by) REFERENCES Users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS Favorites (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    viewer_token TEXT NOT NULL,
    episode_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(viewer_token, episode_id),
    FOREIGN KEY (episode_id) REFERENCES Episodes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS WatchHistory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    viewer_token TEXT NOT NULL,
    episode_id INTEGER NOT NULL,
    last_position_seconds REAL NOT NULL DEFAULT 0,
    completed INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(viewer_token, episode_id),
    FOREIGN KEY (episode_id) REFERENCES Episodes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS Analytics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    episode_id INTEGER,
    channel_id INTEGER,
    event_type TEXT NOT NULL DEFAULT 'view', -- view, channel_switch, live_join
    viewer_token TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (episode_id) REFERENCES Episodes(id) ON DELETE SET NULL,
    FOREIGN KEY (channel_id) REFERENCES Channels(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS SiteSettings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    tv_name_ar TEXT NOT NULL DEFAULT 'فوزي فياز ميراي تي ڤي',
    tv_name_en TEXT NOT NULL DEFAULT 'Fawzy Fayaz Mirai TV',
    short_name TEXT NOT NULL DEFAULT 'MIRAI TV',
    slogan_ar TEXT NOT NULL DEFAULT 'كل فصل حكاية.. وكل حلقة إبداع.. ومستقبل نصنعه معًا.',
    logo_url TEXT DEFAULT '',
    studio_bg_url TEXT DEFAULT '',
    primary_color TEXT NOT NULL DEFAULT '#070B19',
    sakura_color TEXT NOT NULL DEFAULT '#F48FB1',
    gold_color TEXT NOT NULL DEFAULT '#E5B85C',
    crimson_color TEXT NOT NULL DEFAULT '#D62839',
    tv_frame_style TEXT NOT NULL DEFAULT 'cinematic-3d', -- cinematic-3d, gold-frame, minimal-glass
    remote_style TEXT NOT NULL DEFAULT 'obsidian-metallic', -- obsidian-metallic, sakura-edition, classic-pro
    intro_music_url TEXT DEFAULT '',
    welcome_message TEXT NOT NULL DEFAULT 'مرحبًا بكم في استوديو البث التربوي التفاعلي',
    reduced_motion_default INTEGER NOT NULL DEFAULT 0,
    analytics_enabled INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS AuditLogs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    username TEXT DEFAULT 'system',
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT DEFAULT '',
    details_json TEXT DEFAULT '{}',
    ip_address TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_episodes_channel ON Episodes(channel_id);
CREATE INDEX IF NOT EXISTS idx_episodes_program ON Episodes(program_id);
CREATE INDEX IF NOT EXISTS idx_episodes_pub ON Episodes(status, approval_status, visibility);
CREATE INDEX IF NOT EXISTS idx_schedules_channel ON BroadcastSchedules(channel_id);
CREATE INDEX IF NOT EXISTS idx_audit_created ON AuditLogs(created_at DESC);
