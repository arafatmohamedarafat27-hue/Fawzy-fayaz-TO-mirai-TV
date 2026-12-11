-- Fawzy Fayaz Mirai TV — PostgreSQL / Supabase 22-Table Schema with RLS Guidance
CREATE TABLE IF NOT EXISTS roles (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL,
    permissions_json JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE,
    password_hash TEXT NOT NULL,
    role_id INTEGER NOT NULL REFERENCES roles(id) ON DELETE RESTRICT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_login_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS schools (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    governorate TEXT DEFAULT '',
    code TEXT UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS classes (
    id SERIAL PRIMARY KEY,
    school_id INTEGER NOT NULL REFERENCES schools(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    grade_level TEXT NOT NULL,
    academic_year TEXT DEFAULT '2026-2027'
);

CREATE TABLE IF NOT EXISTS channels (
    id SERIAL PRIMARY KEY,
    channel_number INTEGER NOT NULL UNIQUE,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT '',
    logo_url TEXT DEFAULT '',
    accent_color TEXT NOT NULL DEFAULT '#E94560',
    icon TEXT NOT NULL DEFAULT 'tv',
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_visible BOOLEAN NOT NULL DEFAULT TRUE,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    is_live_channel BOOLEAN NOT NULL DEFAULT FALSE,
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS programs (
    id SERIAL PRIMARY KEY,
    channel_id INTEGER NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    cover_image_url TEXT DEFAULT '',
    playback_mode TEXT NOT NULL DEFAULT 'vod',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS presenters (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    role_title TEXT DEFAULT 'مقدم برنامج',
    school_id INTEGER REFERENCES schools(id) ON DELETE SET NULL,
    bio TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS tokkatsu_categories (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT '',
    is_system BOOLEAN NOT NULL DEFAULT FALSE,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS skills (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    icon TEXT DEFAULT 'sparkles',
    category TEXT DEFAULT 'مهارات حياتية'
);

CREATE TABLE IF NOT EXISTS educational_values (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    description TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS episodes (
    id SERIAL PRIMARY KEY,
    channel_id INTEGER NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
    program_id INTEGER NOT NULL REFERENCES programs(id) ON DELETE CASCADE,
    episode_number TEXT NOT NULL,
    title TEXT NOT NULL,
    school_id INTEGER REFERENCES schools(id) ON DELETE SET NULL,
    class_id INTEGER REFERENCES classes(id) ON DELETE SET NULL,
    class_name TEXT DEFAULT '',
    grade_level TEXT DEFAULT '',
    presenter_id INTEGER REFERENCES presenters(id) ON DELETE SET NULL,
    presenter_name TEXT DEFAULT '',
    crew_names TEXT DEFAULT '',
    activity_type TEXT DEFAULT '',
    recorded_date DATE,
    air_date DATE,
    duration_seconds INTEGER NOT NULL DEFAULT 300,
    cover_image_url TEXT DEFAULT '',
    description TEXT DEFAULT '',
    objective TEXT NOT NULL DEFAULT '',
    tokkatsu_category_id INTEGER REFERENCES tokkatsu_categories(id) ON DELETE SET NULL,
    tokkatsu_philosophy TEXT NOT NULL DEFAULT '',
    targeted_skills_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    observed_skills_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    targeted_values_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    educational_impact TEXT DEFAULT '',
    impact_indicators TEXT DEFAULT '',
    video_source_type TEXT NOT NULL DEFAULT 'demo',
    video_url TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft',
    scheduled_publish_at TIMESTAMPTZ,
    approval_status TEXT NOT NULL DEFAULT 'pending',
    guardian_consent_verified BOOLEAN NOT NULL DEFAULT FALSE,
    visibility TEXT NOT NULL DEFAULT 'public',
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS live_streams (
    id SERIAL PRIMARY KEY,
    channel_id INTEGER NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
    event_title TEXT NOT NULL,
    presenter_name TEXT DEFAULT '',
    stream_url TEXT DEFAULT '',
    stream_type TEXT NOT NULL DEFAULT 'hls',
    scheduled_start TIMESTAMPTZ NOT NULL,
    scheduled_end TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL DEFAULT 'scheduled',
    waiting_screen_image TEXT DEFAULT '',
    objective TEXT DEFAULT '',
    tokkatsu_philosophy TEXT DEFAULT '',
    targeted_skills_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    targeted_values_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    archived_episode_id INTEGER REFERENCES episodes(id) ON DELETE SET NULL,
    is_demo BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS broadcast_schedules (
    id SERIAL PRIMARY KEY,
    channel_id INTEGER NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
    program_id INTEGER NOT NULL REFERENCES programs(id) ON DELETE CASCADE,
    episode_id INTEGER REFERENCES episodes(id) ON DELETE SET NULL,
    day_scope TEXT NOT NULL DEFAULT 'today',
    start_time TIMESTAMPTZ NOT NULL,
    end_time TIMESTAMPTZ NOT NULL,
    playback_mode TEXT NOT NULL DEFAULT 'scheduled',
    status TEXT NOT NULL DEFAULT 'upcoming',
    timezone TEXT NOT NULL DEFAULT 'Africa/Cairo'
);

CREATE TABLE IF NOT EXISTS intros (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    intro_type TEXT NOT NULL DEFAULT 'channel',
    channel_id INTEGER REFERENCES channels(id) ON DELETE CASCADE,
    program_id INTEGER REFERENCES programs(id) ON DELETE CASCADE,
    media_url TEXT DEFAULT '',
    duration_seconds INTEGER NOT NULL DEFAULT 6,
    sort_order INTEGER NOT NULL DEFAULT 1,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS interstitials (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    interstitial_type TEXT NOT NULL DEFAULT 'coming_up',
    caption_text TEXT DEFAULT '',
    channel_id INTEGER REFERENCES channels(id) ON DELETE CASCADE,
    program_id INTEGER REFERENCES programs(id) ON DELETE CASCADE,
    media_url TEXT DEFAULT '',
    duration_seconds INTEGER NOT NULL DEFAULT 5,
    trigger_point TEXT NOT NULL DEFAULT 'between_episodes',
    sort_order INTEGER NOT NULL DEFAULT 1,
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS ticker_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    auto_generate BOOLEAN NOT NULL DEFAULT TRUE,
    custom_text TEXT DEFAULT '',
    speed_seconds INTEGER NOT NULL DEFAULT 28,
    display_mode TEXT NOT NULL DEFAULT 'always',
    display_duration_seconds INTEGER NOT NULL DEFAULT 60,
    font_size_px INTEGER NOT NULL DEFAULT 15,
    text_color TEXT NOT NULL DEFAULT '#FFF8F0',
    bg_color TEXT NOT NULL DEFAULT 'rgba(7, 11, 25, 0.90)',
    accent_color TEXT NOT NULL DEFAULT '#F4A261',
    position TEXT NOT NULL DEFAULT 'bottom',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS media_files (
    id SERIAL PRIMARY KEY,
    filename TEXT NOT NULL,
    original_name TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes BIGINT NOT NULL DEFAULT 0,
    storage_path TEXT NOT NULL,
    visibility TEXT NOT NULL DEFAULT 'private',
    uploaded_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS favorites (
    id SERIAL PRIMARY KEY,
    viewer_token TEXT NOT NULL,
    episode_id INTEGER NOT NULL REFERENCES episodes(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(viewer_token, episode_id)
);

CREATE TABLE IF NOT EXISTS watch_history (
    id SERIAL PRIMARY KEY,
    viewer_token TEXT NOT NULL,
    episode_id INTEGER NOT NULL REFERENCES episodes(id) ON DELETE CASCADE,
    last_position_seconds DOUBLE PRECISION NOT NULL DEFAULT 0,
    completed BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(viewer_token, episode_id)
);

CREATE TABLE IF NOT EXISTS analytics (
    id SERIAL PRIMARY KEY,
    episode_id INTEGER REFERENCES episodes(id) ON DELETE SET NULL,
    channel_id INTEGER REFERENCES channels(id) ON DELETE SET NULL,
    event_type TEXT NOT NULL DEFAULT 'view',
    viewer_token TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS site_settings (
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
    tv_frame_style TEXT NOT NULL DEFAULT 'cinematic-3d',
    remote_style TEXT NOT NULL DEFAULT 'obsidian-metallic',
    intro_music_url TEXT DEFAULT '',
    welcome_message TEXT NOT NULL DEFAULT 'مرحبًا بكم في استوديو البث التربوي التفاعلي',
    reduced_motion_default BOOLEAN NOT NULL DEFAULT FALSE,
    analytics_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    username TEXT DEFAULT 'system',
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT DEFAULT '',
    details_json JSONB DEFAULT '{}'::jsonb,
    ip_address TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Enable Row-Level Security (RLS) for Supabase deployments
ALTER TABLE episodes ENABLE ROW LEVEL SECURITY;
CREATE POLICY public_read_approved_episodes ON episodes
    FOR SELECT USING (status = 'published' AND approval_status = 'approved' AND visibility = 'public');
