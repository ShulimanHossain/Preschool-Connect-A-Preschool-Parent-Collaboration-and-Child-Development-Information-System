"""Central configuration for stars, badges, growth garden, and home missions."""

STAR_CATEGORIES: list[dict] = [
    {"code": "kindness", "label": "Kindness", "icon": "💖", "teacher_awardable": True},
    {"code": "sharing", "label": "Sharing", "icon": "🤝", "teacher_awardable": True},
    {"code": "listening", "label": "Listening", "icon": "👂", "teacher_awardable": True},
    {"code": "tidy_up", "label": "Tidy Up", "icon": "🧹", "teacher_awardable": True},
    {"code": "effort", "label": "Great Effort", "icon": "💪", "teacher_awardable": True},
    {"code": "teamwork", "label": "Teamwork", "icon": "🤗", "teacher_awardable": True},
    {"code": "good_behavior", "label": "Good Behavior", "icon": "😊", "teacher_awardable": True},
    {"code": "home_mission", "label": "Home Mission", "icon": "🎯", "teacher_awardable": False},
]

TEACHER_CATEGORY_CODES: set[str] = {
    c["code"] for c in STAR_CATEGORIES if c["teacher_awardable"]
}
ALL_CATEGORY_CODES: set[str] = {c["code"] for c in STAR_CATEGORIES}

DAILY_TEACHER_STAR_CAP = 5
MAX_POINTS_PER_EVENT = 3
DEFAULT_MISSION_REWARD = 2

GARDEN_THRESHOLDS: list[int] = [0, 3, 8, 15, 25]
GARDEN_STAGE_NAMES: list[str] = [
    "Seed",
    "Sprout",
    "Small plant",
    "Blooming",
    "Full garden",
]
GARDEN_THEMES: tuple[str, ...] = ("flower", "tree", "rocket")

ATTENDANCE_STREAK_LIMIT = 60
