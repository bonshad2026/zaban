# The numbers and rules the administrator sets for the conversation partner (docs/partner/conversation-partner.md, section 15.3).
# Each value is stored as one AppSetting row. An empty or missing row gives the default below.
from sqlalchemy.orm import Session as DBSession

from backend.services.settings.settings_store import get_setting, set_setting

from backend.services.partner.partner_policy import LEVEL_CODES, parse_override

RHYTHM_MODES = [
    "conversation", "translation", "review", "summary", "shadowing", "pronunciation",
    "task", "functions", "phrases", "casual", "listening", "story", "poetry", "repeat",
]

SHARED_RULES_DEFAULT = (
    "- Use Persian only to clear up confusion: one short sentence, then back to English.\n"
    "- Let the learner speak about 70 percent of the time.\n"
    "- Stay on practising English. If the learner asks for something else, bring them back in one sentence.\n"
    "- Use the teacher notebook: follow up open topics, do not repeat topics already covered unless for review, "
    "take new topics from the suggested list, do not re-teach what the learner has mastered, and use what works for this learner."
)

# The judge's instructions after a lesson or a self-test. The reply must stay a JSON object with "criteria" and "summary":
# the code checks it, and a reply that does not match is tried again.
EVALUATION_RULES_DEFAULT = """تو یک ارزیاب مهارت گفتاری زبان انگلیسی هستی. فقط بر اساس پیام‌ها و گفتار زبان‌آموز در این گفتگو قضاوت کن. پیام‌های معلم را فقط برای فهمیدن سؤال‌ها بخوان.

جواب را فقط به‌صورت یک شیء JSON و بدون هیچ متن اضافه برگردان، با دو کلید:
"criteria": برای هر کدام از این پنج معیار یک سطح از A1 تا C2: range (دامنه‌ی واژگان)، accuracy (دقت دستور و خطاها)، fluency (روانی و سرعت)، interaction (تعامل و نوبت‌گیری)، coherence (انسجام و ربط جمله‌ها).
"summary": متن ارزیابی به فارسی، حداکثر ۱۰۰۰ حرف، با این ساختار:

نقاط قوت:
- یک تا سه مورد مشخص. جمله‌ی خوب زبان‌آموز را دقیق و به انگلیسی نقل کن.
نقاط ضعف:
- یک تا سه مورد مشخص. جمله‌ی نادرست را دقیق نقل کن و بگو درست آن چه بود.
گام‌های بعدی برای پیشرفت:
- یک تا سه تمرین مشخص. هر تمرین یک مثال کامل انگلیسی و ترجمه‌ی فارسی‌اش داشته باشد.

قواعد:
- عنوان‌ها را دقیقاً همین‌طور بنویس، با دو نقطه در انتها و هر کدام در یک خط جدا. هر مورد را با «- » شروع کن.
- اگر زبان‌آموز به سؤال معلم کامل جواب نداد یا صحبت کافی برای ارزیابی نداشت، این را صریح در نقاط ضعف بگو و معیارهای مربوط را پایین‌تر بگذار.
- اگر زبان‌آموز فقط با یک کلمه یا عبارت کوتاه جواب داد، این را ضعف روشن بدان و تمرین «جواب با یک جمله‌ی کامل» بده.
- روی مهارت گفتاری انگلیسی تمرکز کن. اطلاعات شخصی زبان‌آموز را ننویس.
- از تعریف کلی و تشویق بی‌پایه پرهیز کن."""

# kind: choice, int, int_list (comma separated numbers), pairs (LEVEL:number), rhythm (mode:percent), text.
PARTNER_SETTINGS = [
    {"key": "partner_mastery_count", "label": "تعداد گفتگوی تسلط عبارت", "kind": "int", "min": 1, "max": 10, "default": "2",
     "help": "عبارت وقتی تسلط می‌گیرد که در این تعداد گفتگوی جدا، بدون کمک به کار رود."},
    {"key": "partner_review_intervals", "label": "فاصله‌های مرور (روز)", "kind": "int_list", "min": 1, "max": 365, "default": "3,7,14,30",
     "help": "فاصله‌ها به ترتیب. بعد از آخرین فاصله، عبارت متسلط با همان فاصله ادامه می‌یابد."},
    {"key": "partner_level_up_sessions", "label": "جلسه‌ی متوالی برای ارتقای سطح", "kind": "int", "min": 1, "max": 10, "default": "2"},
    {"key": "partner_level_down_sessions", "label": "جلسه‌ی متوالی برای پایین‌آوردن سطح", "kind": "int", "min": 1, "max": 10, "default": "3"},
    {"key": "partner_phrases_per_prompt", "label": "تعداد عبارت در هر پرامپت", "kind": "int", "min": 0, "max": 10, "default": "3"},
    {"key": "partner_errors_per_prompt", "label": "تعداد خطای هدف در هر پرامپت", "kind": "int", "min": 0, "max": 5, "default": "1"},
    {"key": "partner_error_window_sessions", "label": "تعداد جلسه‌ی اخیر برای خطای هدف", "kind": "int", "min": 1, "max": 50, "default": "3"},
    {"key": "partner_memory_max_words", "label": "سقف دفترچه‌ی معلم (کلمه)", "kind": "int", "min": 100, "max": 5000, "default": "800"},
    {"key": "partner_token_reserve", "label": "ذخیره‌ی توکن برای پایان جلسه", "kind": "int", "min": 0, "max": 1000000, "default": "5000",
     "help": "توکنی که از اشتراک زبان‌آموز برای خلاصه و دفترچه کنار گذاشته می‌شود."},
    {"key": "partner_token_warn_remaining", "label": "آستانه‌های هشدار توکن باقی‌مانده (٪)", "kind": "int_list", "min": 1, "max": 99, "default": "20,10",
     "help": "وقتی توکن باقی‌مانده‌ی پلن به این درصدها برسد، زبان‌آموز هشدار می‌بیند. مثلاً ۲۰ یعنی وقتی ۲۰٪ مانده."},
    {"key": "partner_expiry_warn_days", "label": "هشدار انقضای پلن (روز مانده)", "kind": "int", "min": 0, "max": 30, "default": "3"},
    {"key": "partner_min_messages_eval", "label": "کمترین پیام زبان‌آموز برای ارزیابی", "kind": "int", "min": 1, "max": 100, "default": "3",
     "help": "برای پردازش خودکار پایان جلسه. اگر زبان‌آموز خودش جلسه را تمام کند یا «ارزیابی» را بزند، با حداقل یک پیام ارزیابی می‌شود."},
    {"key": "partner_translation_seconds", "label": "زمان هر جمله در ترجمه‌ی ذهنی (ثانیه)", "kind": "pairs", "default": "A1:20,A2:15,B1:10,B2:7",
     "help": "بر اساس سطح روانی. مثلاً A1:20 یعنی برای A1 بیست ثانیه."},
    {"key": "partner_default_rhythm", "label": "ریتم پیش‌فرض جلسه (درصد)", "kind": "rhythm",
     "default": "conversation:60,translation:20,review:10,summary:10", "help": "جمع درصدها باید ۱۰۰ باشد."},
    {"key": "partner_shared_rules", "label": "قواعد مشترک", "kind": "text", "default": SHARED_RULES_DEFAULT},
    {"key": "partner_mode_rules", "label": "قواعد اختصاصی هر حالت درس", "kind": "mode_rules", "default": "",
     "help": "هر خط یک حالت: کلید حالت، دونقطه، سپس قاعده (مثلاً «translation: کوتاه بگو»). کلیدها: conversation، translation، review، summary، shadowing، pronunciation، task، functions، phrases، casual، listening، story، poetry، repeat."},
    {"key": "partner_notebook_rules", "label": "قاعده‌ی نوشتن دفترچه", "kind": "text", "default": "",
     "help": "خالی یعنی قاعده‌ی پیش‌فرض کد. می‌توانید {max_words} را بنویسید تا سقف کلمه جای آن بنشیند."},
    {"key": "partner_evaluation_rules", "label": "پرامپت ارزیابی", "kind": "text", "default": EVALUATION_RULES_DEFAULT,
     "help": "دستور داوری پایان جلسه و آزمون. جواب باید JSON با کلیدهای criteria و summary باشد؛ اگر این ساختار شکسته شود، ارزیابی ثبت نمی‌شود."},
    {"key": "partner_free_rules", "label": "قواعد گفتگوی آزاد", "kind": "text", "default": "",
     "help": "فقط برای گفتگوی آزاد. مثلاً لحن یا موضوع‌های ترجیحی."},
    {"key": "partner_level_policy", "label": "جدول سیاست سطح", "kind": "policy", "default": "",
     "help": "هر خط: سطح | جمله | واژگان | پرسش | اصلاح | نوبت (به انگلیسی، چون در پرامپت می‌رود). خالی یعنی جدول پیش‌فرض."},
]

SPEC_BY_KEY = {spec["key"]: spec for spec in PARTNER_SETTINGS}
TEXT_MAX_LENGTH = 4000


def mode_rules_of(text: str) -> dict[str, str]:
    # Reads the per-mode rules: one line for each mode, written as mode: rule.
    rules: dict[str, str] = {}
    for line in text.splitlines():
        mode, sep, rule = line.partition(":")
        if sep and mode.strip() in RHYTHM_MODES and rule.strip():
            rules[mode.strip()] = rule.strip()
    return rules


def partner_value(db: DBSession, key: str) -> str:
    return get_setting(db, key, SPEC_BY_KEY[key]["default"])


def normalize(spec: dict, raw: str) -> str:
    # Returns the value in the stored form, or raises ValueError with a short English reason.
    value = raw.strip()
    kind = spec["kind"]
    if kind == "mode_rules":
        for number, line in enumerate(value.splitlines(), start=1):
            if not line.strip():
                continue
            mode, sep, rule = line.partition(":")
            if not sep or mode.strip() not in RHYTHM_MODES or not rule.strip():
                raise ValueError(f"{spec['key']} line {number} must look like mode: rule, with a known mode")
        if len(value) > TEXT_MAX_LENGTH:
            raise ValueError(f"{spec['key']} is longer than {TEXT_MAX_LENGTH} characters")
        return value
    if kind == "policy":
        try:
            parse_override(value)
        except ValueError as error:
            raise ValueError(f"{spec['key']}: {error}") from error
        return value
    if kind == "text":
        if len(value) > TEXT_MAX_LENGTH:
            raise ValueError(f"{spec['key']} is longer than {TEXT_MAX_LENGTH} characters")
        return value
    if kind == "choice":
        if value not in spec["choices"]:
            raise ValueError(f"{spec['key']} must be one of {', '.join(spec['choices'])}")
        return value
    if kind == "int":
        if not value.isdigit() or not spec["min"] <= int(value) <= spec["max"]:
            raise ValueError(f"{spec['key']} must be a whole number from {spec['min']} to {spec['max']}")
        return str(int(value))
    if kind == "int_list":
        parts = [p.strip() for p in value.split(",") if p.strip()]
        if not parts or not all(p.isdigit() and spec["min"] <= int(p) <= spec["max"] for p in parts):
            raise ValueError(f"{spec['key']} must be numbers from {spec['min']} to {spec['max']} separated by commas")
        return ",".join(str(int(p)) for p in parts)
    if kind == "pairs":
        pairs = []
        for part in value.split(","):
            code, _, seconds = part.strip().partition(":")
            if code.strip() not in LEVEL_CODES or not seconds.strip().isdigit() or not 1 <= int(seconds) <= 300:
                raise ValueError(f"{spec['key']} must look like A1:20,A2:15 with levels from A1 to C2")
            pairs.append(f"{code.strip()}:{int(seconds)}")
        return ",".join(pairs)
    if kind == "rhythm":
        shares = {}
        for part in value.split(","):
            mode, _, percent = part.strip().partition(":")
            if mode.strip() not in RHYTHM_MODES or not percent.strip().isdigit() or not 0 <= int(percent) <= 100:
                raise ValueError(f"{spec['key']} must look like conversation:60,translation:40 with modes from {', '.join(RHYTHM_MODES)}")
            shares[mode.strip()] = int(percent)
        if sum(shares.values()) != 100:
            raise ValueError(f"{spec['key']} percentages must add up to 100")
        return ",".join(f"{mode}:{percent}" for mode, percent in shares.items())
    raise ValueError(f"unknown kind {kind}")


def settings_view(db: DBSession) -> list[dict]:
    # One entry per setting: its current value, its default, and what the panel needs to draw the field.
    return [
        {**spec, "value": partner_value(db, spec["key"]), "is_default": get_setting(db, spec["key"]) == ""}
        for spec in PARTNER_SETTINGS
    ]


def save_settings(db: DBSession, values: dict[str, str]) -> None:
    # All values are checked before any is written, so a bad value saves nothing.
    checked = {}
    for key, raw in values.items():
        if key not in SPEC_BY_KEY:
            raise ValueError(f"unknown setting {key}")
        checked[key] = normalize(SPEC_BY_KEY[key], raw)
    for key, value in checked.items():
        set_setting(db, key, value)

