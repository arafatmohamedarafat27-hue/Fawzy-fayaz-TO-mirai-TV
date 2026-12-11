import json
import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

CAIRO_TZ = ZoneInfo("Africa/Cairo")
BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = os.environ.get("MIRAI_DB_PATH", str(BASE_DIR / "mirai_tv.db"))


def get_db_path() -> str:
    return os.environ.get("MIRAI_DB_PATH", DEFAULT_DB_PATH)


def get_conn(db_path: str | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str | None = None) -> None:
    schema_sql = (BASE_DIR / "schema.sql").read_text(encoding="utf-8")
    conn = get_conn(db_path)
    try:
        conn.executescript(schema_sql)
        _seed_initial_data(conn)
        conn.commit()
    finally:
        conn.close()


def _seed_initial_data(conn: sqlite3.Connection) -> None:
    # 1. Roles
    roles = [
        ("Super Admin", "التحكم الكامل في المنصة والإعدادات والمستخدمين", json.dumps({"all": True})),
        ("Content Manager", "إدارة القنوات والبرامج والحلقات والفواصل والبث المباشر", json.dumps({"channels": True, "programs": True, "episodes": True, "live": True, "ticker": True, "intros": True})),
        ("Educational Supervisor", "مراجعة واعتماد البيانات التربوية وفلسفة التوكاتسو والموافقات", json.dumps({"review_episodes": True, "tokkatsu": True, "ticker": True})),
        ("Viewer", "مشاهدة المحتوى العام والمفضلة فقط", json.dumps({"view": True})),
    ]
    for name, desc, perms in roles:
        conn.execute("INSERT OR IGNORE INTO Roles (name, description, permissions_json) VALUES (?, ?, ?)", (name, desc, perms))

    # 2. Default School & Classes
    if conn.execute("SELECT COUNT(*) FROM Schools").fetchone()[0] == 0:
        cur = conn.execute(
            "INSERT INTO Schools (name, governorate, code) VALUES (?, ?, ?)",
            ("المدرسة المصرية اليابانية (محتوى تجريبي)", "الغربية", "EJS-MIRAI-01"),
        )
        school_id = cur.lastrowid
        classes = [
            (school_id, "فصل الساكورا 4/أ", "الصف الرابع الابتدائي"),
            (school_id, "فصل النيل 5/ب", "الصف الخامس الابتدائي"),
            (school_id, "فصل فوجي 6/أ", "الصف السادس الابتدائي"),
            (school_id, "فصل الشمس 3/ج", "الصف الثالث الابتدائي"),
            (school_id, "فصل الإبداع 1/إعدادي", "الصف الأول الإعدادي"),
        ]
        conn.executemany("INSERT INTO Classes (school_id, name, grade_level) VALUES (?, ?, ?)", classes)

    # 3. Tokkatsu Categories (15 core + extensible by Admin)
    tokkatsu_list = [
        ("العلاقات الإنسانية", "بناء علاقات قائمة على الاحترام والتعاطف والتعاون داخل المدرسة", 1, 1),
        ("المشاركة الاجتماعية", "الإسهام الإيجابي في خدمة المجتمع المدرسي والمحلي", 1, 2),
        ("تحقيق الذات", "اكتشاف القدرات الشخصية وبناء الثقة بالنفس وتحديد الأهداف", 1, 3),
        ("الإدارة الذاتية", "تنظيم الوقت والمهام والالتزام بالقواعد بوعي ذاتي", 1, 4),
        ("الأنشطة الجماعية", "العمل بروح الفريق الواحد لتحقيق أهداف مشتركة", 1, 5),
        ("المبادرة والاستقلالية", "تقديم أفكار جديدة والاعتماد على النفس في التنفيذ", 1, 6),
        ("اتخاذ القرارات", "المشاركة في الحوار الديمقراطي واختيار أفضل الحلول", 1, 7),
        ("حل المشكلات", "تحليل التحديات اليومية واقتراح حلول عملية وتجربتها", 1, 8),
        ("تحمل المسؤولية", "أداء الأدوار اليومية بإتقان والالتزام تجاه الفصل والزملاء", 1, 9),
        ("تحسين الحياة المدرسية", "تطوير بيئة الفصل والمدرسة لتصبح أكثر جمالًا ونظامًا", 1, 10),
        ("التعلم من خلال الممارسة والخبرة", "اكتساب القيم والمهارات عبر التجربة الفعلية والأنشطة الحية", 1, 11),
        ("مناقشة الفصل", "جلسات الحوار الصفي المنظم لتبادل الآراء واتخاذ قرارات جماعية", 1, 12),
        ("التوجيه الصفي", "أنشطة يومية لتوجيه السلوك وبناء العادات الإيجابية", 1, 13),
        ("رائد الفصل اليومي", "تدوير القيادة اليومية بين جميع الطلاب لتنمية الثقة والمسؤولية", 1, 14),
        ("الأنشطة المدرسية", "المسابقات والاحتفالات والرحلات والفعاليات التربوية الشاملة", 1, 15),
    ]
    for name, desc, is_sys, order in tokkatsu_list:
        conn.execute(
            "INSERT OR IGNORE INTO TokkatsuCategories (name, description, is_system, sort_order) VALUES (?, ?, ?, ?)",
            (name, desc, is_sys, order),
        )

    # 4. Skills & Educational Values
    skills = [
        ("التعاون", "users", "مهارات اجتماعية"),
        ("القيادة", "crown", "مهارات قيادية"),
        ("تحمل المسؤولية", "shield-check", "مهارات شخصية"),
        ("الإدارة الذاتية", "clock", "مهارات تنظيمية"),
        ("التواصل", "message-circle", "مهارات اجتماعية"),
        ("احترام الآخرين", "heart-handshake", "قيم سلوكية"),
        ("اتخاذ القرار", "compass", "مهارات تفكير"),
        ("حل المشكلات", "lightbulb", "مهارات تفكير"),
        ("التفكير الإبداعي", "sparkles", "مهارات إبداعية"),
        ("الانتماء للمجتمع", "globe", "مواطنة"),
        ("الثقة بالنفس", "award", "مهارات شخصية"),
    ]
    for name, icon, cat in skills:
        conn.execute("INSERT OR IGNORE INTO Skills (name, icon, category) VALUES (?, ?, ?)", (name, icon, cat))

    values = [
        ("التعاون والعمل بروح الفريق", "تقديم المصلحة الجماعية ومساندة الزملاء"),
        ("الاحترام المتبادل", "الاستماع الجيد وتقدير اختلاف الآراء"),
        ("الأمانة والانضباط", "الالتزام بالقواعد والوفاء بالعهود"),
        ("النظافة والنظام", "العناية بالبيئة المدرسية والملكية العامة"),
        ("الانتماء والفخر بالهوية", "الاعتزاز بالثقافة المصرية والانفتاح على التجربة اليابانية"),
        ("المثابرة والإتقان", "الاستمرار في التحسين المستمر (كايزن)"),
    ]
    for name, desc in values:
        conn.execute("INSERT OR IGNORE INTO EducationalValues (name, description) VALUES (?, ?)", (name, desc))

    # 5. Site Settings & Ticker Settings
    conn.execute("INSERT OR IGNORE INTO SiteSettings (id, logo_url, studio_bg_url) VALUES (1, '/assets/official-logo.jpeg', '/assets/studio-bg.jpg')")
    conn.execute("INSERT OR IGNORE INTO TickerSettings (id) VALUES (1)")

    # 6. 12 Suggested Demo Channels
    if conn.execute("SELECT COUNT(*) FROM Channels").fetchone()[0] == 0:
        channels_seed = [
            (1, "حكاية فصل", "class-story", "قصص الفصول اليومية وتجارب الطلاب الواقعية", "#F48FB1", "book-open", 1, 1, 1, 0),
            (2, "عالم التوكاتسو", "tokkatsu-world", "تطبيقات أنشطة التوكاتسو ومناقشات الفصل ورائد اليوم", "#E5B85C", "sun", 2, 1, 0, 0),
            (3, "إبداع ومواهب", "creativity-talents", "المواهب الفنية والمسرحية والأدبية للطلاب", "#C084FC", "palette", 3, 1, 0, 0),
            (4, "علوم وتجارب", "science-lab", "التجارب العلمية المبسطة والاستكشاف العملي", "#38BDF8", "flask-conical", 4, 1, 0, 0),
            (5, "اليابان في مدرستنا", "japan-in-school", "الجسور الثقافية بين مصر واليابان ولغة التعايش", "#FB7185", "flower-2", 5, 1, 0, 0),
            (6, "مهارات الحياة", "life-skills", "إدارة الوقت، النظافة، التغذية الصحية، والتخطيط", "#34D399", "compass", 6, 1, 0, 0),
            (7, "قيم وسلوكيات", "values-behavior", "الاحترام، الأمانة، والانضباط الإيجابي اليومي", "#FBBF24", "heart", 7, 1, 0, 0),
            (8, "لقاءات وحوارات", "interviews-talks", "حوارات مع المعلمين وأولياء الأمور والخبراء", "#60A5FA", "mic", 8, 1, 0, 0),
            (9, "مبادرات مدرسية", "school-initiatives", "مبادرات الطلاب لخدمة البيئة والمجتمع المدرسي", "#4ADE80", "sprout", 9, 1, 0, 0),
            (10, "البث المباشر", "live-broadcast", "نقل مباشر للفعاليات والاحتفالات المدرسية", "#EF4444", "radio", 10, 1, 0, 1),
            (11, "تدريب وتطوير", "training-dev", "ورش تنمية مهنية للمعلمين وأولياء الأمور", "#A78BFA", "graduation-cap", 11, 1, 0, 0),
            (12, "الفعاليات والمناسبات", "events-occasions", "اليوم الرياضي، مهرجان الساكورا، والاحتفالات الوطنية", "#F97316", "calendar-star", 12, 1, 0, 0),
        ]
        for num, name, slug, desc, color, icon, order, vis, is_def, is_live in channels_seed:
            conn.execute(
                """INSERT INTO Channels
                   (channel_number, name, slug, description, accent_color, icon, sort_order, is_visible, is_default, is_live_channel, is_demo)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
                (num, name, slug, desc, color, icon, order, vis, is_def, is_live),
            )

        # Seed Programs & Demo Episodes (clearly marked is_demo=1)
        ch_map = {r["channel_number"]: r["id"] for r in conn.execute("SELECT id, channel_number FROM Channels").fetchall()}
        tok_map = {r["name"]: r["id"] for r in conn.execute("SELECT id, name FROM TokkatsuCategories").fetchall()}
        school_id = conn.execute("SELECT id FROM Schools LIMIT 1").fetchone()["id"]

        demo_programs_episodes = [
            (
                1, "يوميات فصولنا", "توثيق حي لتعاون الفصول الدراسية",
                "01", "صباح التنظيم والابتسامة في فصل الساكورا", "فصل الساكورا 4/أ", "الصف الرابع الابتدائي",
                "الطالبة مريم أحمد", "فريق الإعلام الصفي 4/أ", "توجيه صفي وريادة يومية",
                "تعزيز الترحيب الصباحي وبناء مناخ صفي إيجابي منظم",
                "التوجيه الصفي", "تطبيق لقاء الصباح (أسا نو كاي) لتعزيز العلاقات الإنسانية وبداية اليوم بطاقة إيجابية.",
                ["التواصل", "القيادة", "احترام الآخرين", "الإدارة الذاتية"],
                ["التواصل", "احترام الآخرين"],
                ["الاحترام المتبادل", "التعاون والعمل بروح الفريق"],
                "لوحظ ارتفاع مشاركة الطلاب الخجولين في التعبير عن مشاعرهم خلال لقاء الصباح.",
                "انتظام 95% من الطلاب في الحضور الصباحي؛ تناوب 5 طلاب على دور رائد اليوم أسبوعيًا.",
            ),
            (
                2, "فصلنا مسؤوليتنا", "تطبيق عملي لفلسفة التوكاتسو في إدارة الفصل",
                "01", "معًا نجعل فصلنا أفضل", "فصل النيل 5/ب", "الصف الخامس الابتدائي",
                "الطالب يوسف محمود", "لجنة التوكاتسو الطلابية", "مناقشة فصل (جاكّيو كاتسودو)",
                "تنمية تحمل المسؤولية والعمل الجماعي",
                "مناقشة الفصل", "مشاركة الطلاب في تحسين حياتهم الصفية من خلال الحوار واتخاذ القرارات وتنفيذها بصورة جماعية.",
                ["القيادة", "التعاون", "التواصل", "الإدارة الذاتية", "حل المشكلات"],
                ["التعاون", "تحمل المسؤولية", "التواصل"],
                ["التعاون والعمل بروح الفريق", "النظافة والنظام"],
                "اتفق الطلاب ديمقراطيًا على خطة تنظيم المكتبة الصفية وتوزيع الأدوار دون تدخل مباشر من المعلم.",
                "تنفيذ خطة التنظيف اليومي ذاتيًا خلال 10 دقائق؛ تقديم 4 مقترحات طلابية قابلة للتنفيذ.",
            ),
            (
                3, "مسرح المواهب", "عرض الإبداعات الفنية والأدبية للطلاب",
                "01", "أوريجامي الحكايات: من الورق إلى المسرح", "فصل الشمس 3/ج", "الصف الثالث الابتدائي",
                "الطالبة سلمى كريم", "نادي الفنون المدرسية", "ورشة فنية ومسرحية",
                "إطلاق الخيال الإبداعي وربط الفن الياباني بالقصص المصرية",
                "تحقيق الذات", "إتاحة مساحة آمنة لكل طالب للتعبير عن موهبته وتقدير إبداعات زملائه.",
                ["التفكير الإبداعي", "الثقة بالنفس", "التعاون"],
                ["التفكير الإبداعي", "الثقة بالنفس"],
                ["الانتماء والفخر بالهوية", "المثابرة والإتقان"],
                "قدم الطلاب عرضًا مسرحيًا قصيرًا باستخدام مجسمات الأوريجامي التي صنعوها بأيديهم.",
                "مشاركة 18 طالبًا في تصميم المشاهد؛ استكمال العرض أمام أولياء الأمور بثقة عالية.",
            ),
            (
                4, "مختبر المستقبل", "استكشاف العلوم عبر التجارب العملية الآمنة",
                "01", "طاقة الشمس والماء: تجربة تنقية المياه", "فصل فوجي 6/أ", "الصف السادس الابتدائي",
                "الطالب عمر طارق", "نادي العلوم الصغير", "تجربة علمية جماعية",
                "تنمية التفكير العلمي والعمل المعملي الجماعي لحل مشكلات البيئة",
                "التعلم من خلال الممارسة والخبرة", "التعلم عبر التجربة المباشرة والربط بين المعرفة العلمية وحياة المجتمع اليومية.",
                ["حل المشكلات", "التعاون", "التفكير الإبداعي", "اتخاذ القرار"],
                ["حل المشكلات", "التعاون"],
                ["المثابرة والإتقان", "النظافة والنظام"],
                "نجحت المجموعات في تصميم مرشح مياه بسيط وتوثيق نتائج القياس بدقة علمية.",
                "تسجيل 3 ملاحظات علمية دقيقة لكل مجموعة؛ التزام كامل بقواعد السلامة المخبرية.",
            ),
            (
                5, "جسر الساكورا والنيل", "التعرف على الثقافة اليابانية وربطها بالهوية المصرية",
                "01", "مفهوم الكايزن في حياتنا اليومية", "فصل الإبداع 1/إعدادي", "الصف الأول الإعدادي",
                "الطالبة نورهان خالد", "فريق التبادل الثقافي", "نشاط ثقافي تفاعلي",
                "تعريف الطلاب بمفهوم التحسين المستمر (كايزن) وتطبيقه في المذاكرة والنظام",
                "تحسين الحياة المدرسية", "الاستفادة من القيم اليابانية العملية مع الاعتزاز بالجذور والهوية المصرية.",
                ["الإدارة الذاتية", "التفكير الإبداعي", "الانتماء للمجتمع"],
                ["الإدارة الذاتية"],
                ["المثابرة والإتقان", "الانتماء والفخر بالهوية"],
                "بدأ الطلاب بتطبيق خطوات تحسين صغيرة أسبوعية في تنظيم دفاترهم وحقائبهم.",
                "تقديم 12 فكرة كايزن يومية من طلاب الفصل وتنفيذ 8 منها فعليًا.",
            ),
            (
                6, "مهارتي قوتي", "بناء الاستقلالية والمهارات الحياتية اليومية",
                "01", "كيف نخطط لوقتنا بذكاء؟", "فصل النيل 5/ب", "الصف الخامس الابتدائي",
                "الطالب آدم شريف", "فريق مهارات الحياة", "ورشة تخطيط شخصي",
                "تمكين الطالب من بناء جدول يومي متوازن بين الدراسة واللعب والراحة",
                "الإدارة الذاتية", "تدريب الطلاب على إدارة شؤونهم اليومية باستقلالية ومسؤولية.",
                ["الإدارة الذاتية", "اتخاذ القرار", "تحمل المسؤولية"],
                ["الإدارة الذاتية", "تحمل المسؤولية"],
                ["الأمانة والانضباط", "المثابرة والإتقان"],
                "صمم كل طالب خريطة أسبوعية شخصية وراجع التزامه بها في نهاية الأسبوع.",
                "إتمام 85% من الطلاب لبطاقة التقييم الذاتي الأسبوعية.",
            ),
            (
                7, "بوصلة القيم", "غرس القيم الإنسانية والسلوك الإيجابي",
                "01", "الاحترام في الحوار: كيف نستمع لزملائنا؟", "فصل الساكورا 4/أ", "الصف الرابع الابتدائي",
                "الطالبة هنا وليد", "أصدقاء القيم", "نشاط قيمي وحواري",
                "ترسيخ آداب الاستماع الفعال وتقبل الاختلاف داخل الفصل",
                "العلاقات الإنسانية", "تنمية التعاطف والاحترام المتبادل كأساس لمجتمع مدرسي آمن وداعم.",
                ["احترام الآخرين", "التواصل", "الانتماء للمجتمع"],
                ["احترام الآخرين", "التواصل"],
                ["الاحترام المتبادل", "الأمانة والانضباط"],
                "تراجع المقاطعات أثناء الحوار الصفي وازدادت عبارات التشجيع بين الزملاء.",
                "التزام الفصل بميثاق الاستماع المتفق عليه خلال 4 جلسات متتالية.",
            ),
            (
                8, "حوارات ميراي", "لقاءات حوارية مع المعلمين والتربويين وأولياء الأمور",
                "01", "شراكة الأسرة والمدرسة في نجاح التوكاتسو", "مجلس الأمناء والمعلمين", "عام — أولياء الأمور والمعلمون",
                "أ. فوزي فياز (نموذج تجريبي)", "استوديو الحوار التربوي", "لقاء حواري تربوي",
                "توضيح دور الأسرة في دعم أنشطة التوكاتسو وبناء شخصية الطفل في المنزل",
                "المشاركة الاجتماعية", "تكامل دور المدرسة والأسرة لتعزيز القيم والمهارات الحياتية للطلاب.",
                ["التواصل", "الانتماء للمجتمع", "التعاون"],
                ["التواصل", "التعاون"],
                ["التعاون والعمل بروح الفريق", "الاحترام المتبادل"],
                "تفاعل أولياء الأمور بتقديم أمثلة عملية لتطبيق مسؤوليات يومية للأطفال بالمنزل.",
                "مشاركة 35 ولي أمر في استبيان المتابعة وتطبيق مهام منزلية أسبوعية.",
            ),
            (
                9, "بصمتنا الخضراء", "مبادرات طلابية لخدمة المدرسة والبيئة",
                "01", "مبادرة مدرستنا بلا نفايات ورقية", "فصل فوجي 6/أ", "الصف السادس الابتدائي",
                "الطالب زياد هاني", "سفراء البيئة", "مبادرة مجتمعية مدرسية",
                "تشجيع المبادرة الطلابية وإعادة التدوير للحفاظ على بيئة المدرسة",
                "المبادرة والاستقلالية", "تمكين الطلاب من رصد التحديات البيئية وقيادة حلول مستدامة.",
                ["المبادرة والاستقلالية" if False else "القيادة", "الانتماء للمجتمع", "حل المشكلات", "تحمل المسؤولية"],
                ["الانتماء للمجتمع", "تحمل المسؤولية"],
                ["النظافة والنظام", "التعاون والعمل بروح الفريق"],
                "تجهيز صناديق فرز الورق في 10 فصول وإعادة استخدام الورق في الأنشطة الفنية.",
                "انخفاض الهدر الورقي الملاحظ في سلال الفصول خلال أسبوعين من المبادرة.",
            ),
            (
                11, "أكاديمية المعلم المبدع", "تطوير مهني وتبادل خبرات تربوية",
                "01", "دور الميسر في جلسة مناقشة الفصل", "فريق التوجيه والتدريب", "المعلمون والمشرفون",
                "فريق التدريب التربوي", "وحدة التدريب المدرسي", "ورشة تطوير مهني",
                "تطوير مهارات المعلمين في إدارة الحوار الطلابي دون توجيه مفرط",
                "مناقشة الفصل", "إعداد المعلم ليكون ميسرًا داعمًا لاستقلالية الطلاب في التفكير واتخاذ القرار.",
                ["القيادة", "التواصل", "اتخاذ القرار"],
                ["التواصل"],
                ["المثابرة والإتقان", "الاحترام المتبادل"],
                "تبادل المعلمون نماذج عملية لأسئلة مفتوحة تشجع الطلاب على التحليل الجماعي.",
                "تطبيق بطاقة ملاحظة جلسة المناقشة في 6 فصول تجريبية.",
            ),
            (
                12, "احتفالات ميراي", "تغطية خاصة للفعاليات والمناسبات المدرسية",
                "01", "اليوم الرياضي المصري الياباني (أوندوكاي)", "جميع الفصول", "المرحلة الابتدائية",
                "الطالبتان ليلى وملك", "فريق تغطية الفعاليات", "فعالية مدرسية كبرى",
                "تعزيز الروح الرياضية والتشجيع الجماعي والعمل بروح الفريق الواحد",
                "الأنشطة المدرسية", "تنظيم ألعاب جماعية يتشارك فيها الجميع لتحقيق الفوز المشترك لا الفردي.",
                ["التعاون", "الانتماء للمجتمع", "الثقة بالنفس", "القيادة"],
                ["التعاون", "الانتماء للمجتمع"],
                ["التعاون والعمل بروح الفريق", "الاحترام المتبادل"],
                "سادت أجواء من التشجيع الإيجابي وتنظيم الفرق بقيادة طلاب الصف السادس.",
                "مشاركة 100% من الطلاب الحاضرين في الألعاب الجماعية؛ تنظيم طلابي كامل للمحطات.",
            ),
        ]

        now_cairo = datetime.now(CAIRO_TZ)
        today_str = now_cairo.strftime("%Y-%m-%d")

        for idx, item in enumerate(demo_programs_episodes):
            (
                ch_num, prog_title, prog_desc, ep_num, ep_title, cls_name, grade_lvl,
                presenter, crew, act_type, obj, tok_cat_name, tok_phil,
                t_skills, o_skills, t_vals, impact, indicators
            ) = item
            ch_id = ch_map[ch_num]
            p_cur = conn.execute(
                "INSERT INTO Programs (channel_id, title, description, playback_mode, is_active, is_demo) VALUES (?, ?, ?, 'vod', 1, 1)",
                (ch_id, prog_title, prog_desc),
            )
            prog_id = p_cur.lastrowid
            ep_cur = conn.execute(
                """INSERT INTO Episodes (
                    channel_id, program_id, episode_number, title, school_id, class_name, grade_level,
                    presenter_name, crew_names, activity_type, recorded_date, air_date, duration_seconds,
                    description, objective, tokkatsu_category_id, tokkatsu_philosophy,
                    targeted_skills_json, observed_skills_json, targeted_values_json,
                    educational_impact, impact_indicators, video_source_type, video_url,
                    status, approval_status, guardian_consent_verified, visibility, is_demo
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'demo', '', 'published', 'approved', 1, 'public', 1)""",
                (
                    ch_id, prog_id, ep_num, ep_title, school_id, cls_name, grade_lvl,
                    presenter, crew, act_type, today_str, today_str, 240 + (idx * 30),
                    prog_desc, obj, tok_map.get(tok_cat_name), tok_phil,
                    json.dumps(t_skills, ensure_ascii=False),
                    json.dumps(o_skills, ensure_ascii=False),
                    json.dumps(t_vals, ensure_ascii=False),
                    impact, indicators,
                ),
            )
            ep_id = ep_cur.lastrowid

            # EPG Schedule entries (Cairo Timezone)
            start_dt = now_cairo.replace(minute=0, second=0, microsecond=0) + timedelta(hours=(idx - 1))
            end_dt = start_dt + timedelta(minutes=45)
            epg_status = "airing" if idx == 1 else ("ended" if idx == 0 else "upcoming")
            day_scope = "today" if idx < 6 else ("tomorrow" if idx < 9 else "week")
            conn.execute(
                """INSERT INTO BroadcastSchedules
                   (channel_id, program_id, episode_id, day_scope, start_time, end_time, playback_mode, status, timezone)
                   VALUES (?, ?, ?, ?, ?, ?, 'scheduled', ?, 'Africa/Cairo')""",
                (ch_id, prog_id, ep_id, day_scope, start_dt.isoformat(), end_dt.isoformat(), epg_status),
            )

        # Seed Upcoming Live Broadcast on CH 10 (Scheduled, NOT fake live!)
        live_ch_id = ch_map[10]
        live_start = (now_cairo + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
        live_end = live_start + timedelta(hours=1)
        conn.execute(
            """INSERT INTO LiveStreams (
                channel_id, event_title, presenter_name, stream_url, stream_type,
                scheduled_start, scheduled_end, status, objective, tokkatsu_philosophy,
                targeted_skills_json, targeted_values_json, is_demo
            ) VALUES (?, ?, ?, '', 'hls', ?, ?, 'scheduled', ?, ?, ?, ?, 1)""",
            (
                live_ch_id,
                "مهرجان التوكاتسو والابتكار الطلابي (موعد تجريبي)",
                "فريق البث المدرسي المباشر",
                live_start.isoformat(),
                live_end.isoformat(),
                "مشاركة أولياء الأمور والمجتمع المدرسي لحظات الإبداع الطلابي المباشر",
                "الأنشطة المدرسية والمشاركة الاجتماعية الفعالة",
                json.dumps(["التواصل", "الثقة بالنفس", "الانتماء للمجتمع"], ensure_ascii=False),
                json.dumps(["التعاون والعمل بروح الفريق", "الانتماء والفخر بالهوية"], ensure_ascii=False),
            ),
        )

        # Seed Intros & Interstitials
        intros = [
            ("مقدمة قناة فوزي فياز ميراي تي ڤي الرسمية", "channel", None, None, "", 5, 1, 1),
            ("مقدمة برنامج فصلنا مسؤوليتنا", "program", ch_map[2], None, "", 4, 2, 1),
            ("ترحيب المذيع الصغير", "presenter", None, None, "", 4, 3, 1),
        ]
        conn.executemany(
            "INSERT INTO Intros (title, intro_type, channel_id, program_id, media_url, duration_seconds, sort_order, is_enabled) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            intros,
        )

        interstitials = [
            ("فاصل: بعد قليل", "coming_up", "بعد قليل.. حكاية فصل جديدة وإبداع طلابي متجدد", None, None, "", 4, "between_episodes", 1, 1),
            ("فاصل: ابقوا معنا", "stay_tuned", "ابقوا معنا على شاشة فوزي فياز ميراي تي ڤي", None, None, "", 4, "between_episodes", 2, 1),
            ("فاصل: الحلقة التالية", "next_episode", "الحلقة التالية تنطلق الآن.. مستقبل نصنعه معًا", None, None, "", 4, "between_episodes", 3, 1),
            ("فاصل: نهاية البرنامج", "end_program", "شكرًا لمتابعتكم.. نلقاكم في حلقة جديدة من الإبداع", None, None, "", 4, "end_program", 4, 1),
            ("ومضة قيم التوكاتسو", "values_clip", "قيمة اليوم: احترام الآخرين والتعاون يصنعان فصلًا سعيدًا", None, None, "", 5, "before_episode", 5, 1),
        ]
        conn.executemany(
            "INSERT INTO Interstitials (title, interstitial_type, caption_text, channel_id, program_id, media_url, duration_seconds, trigger_point, sort_order, is_enabled) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            interstitials,
        )
