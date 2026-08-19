import os
import json
import sqlite3
import traceback
from pathlib import Path

import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask_cors import CORS

from welfare_rules import WELFARE_RULES


# =========================================================
# CONFIG
# =========================================================

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "thai_right.db"

AI_API_KEY = os.getenv("AI_API_KEY", "").strip()
AI_API_URL = os.getenv("AI_API_URL", "").strip()
AI_MODEL = os.getenv("AI_MODEL", "").strip()


# =========================================================
# FLASK
# =========================================================

app = Flask(__name__)

CORS(
    app,
    resources={
        r"/api/*": {
            "origins": "*"
        }
    }
)


# =========================================================
# DATABASE
# =========================================================

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# =========================================================
# HELPER
# =========================================================

def first_value(data, *keys, default=None):
    """
    รองรับกรณี frontend ใช้ชื่อ field ไม่เหมือน backend
    """

    for key in keys:
        if key in data:
            value = data.get(key)

            if value is not None:
                return value

    return default


def to_int(value):
    """
    แปลงค่าเป็น int อย่างปลอดภัย
    """
    if value is None:
        return 0  # เปลี่ยนจาก None เป็น 0 เพื่อให้ Rule engine ไม่ตกเงื่อนไข 'is None'

    if isinstance(value, bool):
        return int(value)

    if isinstance(value, int):
        return value

    if isinstance(value, float):
        return int(value)

    text = str(value).strip()

    if not text:
        return 0  # เปลี่ยนจาก None เป็น 0

    # รองรับเลขที่มี comma เช่น 10,0
    text = text.replace(",", "")

    try:
        return int(float(text))
    except (ValueError, TypeError):
        return 0  # เปลี่ยนจาก None เป็น 0


def to_list(value):
    """
    แปลงค่าเป็น list
    """

    if value is None:
        return []

    if isinstance(value, list):
        return value

    if isinstance(value, tuple):
        return list(value)

    if isinstance(value, str):
        text = value.strip()

        if not text:
            return []

        # รองรับ JSON array ที่ส่งมาเป็น string
        if text.startswith("[") and text.endswith("]"):
            try:
                parsed = json.loads(text)

                if isinstance(parsed, list):
                    return parsed
            except Exception:
                pass

        # รองรับ comma-separated
        if "," in text:
            return [
                item.strip()
                for item in text.split(",")
                if item.strip()
            ]

        return [text]

    return [value]


def clean_text(value):
    if value is None:
        return ""

    return str(value).strip()


# =========================================================
# HEALTH
# =========================================================

@app.route("/api/health", methods=["GET"])
def health():

    return jsonify({
        "success": True,
        "message": "ระบบ THAI RIGHT AI พร้อมใช้งาน",
        "database_exists": DB_PATH.exists()
    })


# =========================================================
# AI STATUS
# =========================================================

@app.route("/api/ai/status", methods=["GET"])
def ai_status():

    configured = bool(
        AI_API_KEY
        and AI_API_URL
        and AI_MODEL
    )

    return jsonify({
        "success": configured,
        "api_key_found": bool(AI_API_KEY),
        "api_url": AI_API_URL,
        "model": AI_MODEL
    })


# =========================================================
# RULES
# =========================================================

@app.route("/api/rules", methods=["GET"])
def get_rules():

    return jsonify({
        "success": True,
        "rules": WELFARE_RULES
    })


# =========================================================
# WELFARE DATABASE
# =========================================================

@app.route("/api/welfare", methods=["GET"])
def get_welfare():

    conn = None

    try:

        conn = get_connection()

        rows = conn.execute("""
            SELECT *
            FROM welfare_programs
            ORDER BY id
        """).fetchall()

        return jsonify({
            "success": True,
            "count": len(rows),
            "results": [
                dict(row)
                for row in rows
            ]
        })

    except sqlite3.Error as e:

        return jsonify({
            "success": False,
            "message": "ไม่สามารถอ่านฐานข้อมูลสวัสดิการได้",
            "error": str(e)
        }), 500

    except Exception as e:

        return jsonify({
            "success": False,
            "message": "เกิดข้อผิดพลาดในการอ่านข้อมูลสวัสดิการ",
            "error": str(e)
        }), 500

    finally:

        if conn:
            conn.close()


# =========================================================
# NORMALIZE USER DATA
# =========================================================

def normalize_user_data(data):

    """
    แปลงข้อมูลจาก 3.html ให้เป็นรูปแบบกลางของระบบ

    รองรับชื่อ field หลายแบบ เพื่อป้องกันปัญหา
    frontend กับ backend ใช้ชื่อไม่ตรงกัน
    """

    user = {

        # -------------------------------------------------
        # อายุ
        # -------------------------------------------------

        "age": to_int(
            first_value(
                data,
                "age",
                "user_age",
                "years",
                default=None
            )
        ),

        # -------------------------------------------------
        # จังหวัด
        # -------------------------------------------------

        "province": clean_text(
            first_value(
                data,
                "province",
                "province_name",
                "จังหวัด",
                default=""
            )
        ),

        # -------------------------------------------------
        # สัญชาติ
        # -------------------------------------------------

        "nationality": clean_text(
            first_value(
                data,
                "nationality",
                "nationality_name",
                "สัญชาติ",
                default=""
            )
        ),

        # -------------------------------------------------
        # สถานะการทำงาน
        # -------------------------------------------------

        "employment_status": clean_text(
            first_value(
                data,
                "employment_status",
                "employment",
                "job_status",
                "work_status",
                "occupation_status",
                "สถานะการทำงาน",
                default=""
            )
        ),

        # -------------------------------------------------
        # ประกันสังคม (เดือนที่จ่ายสมทบ)
        # -------------------------------------------------

        "social_security_months": to_int(
            first_value(
                data,
                "social_security_months",
                "socialSecurityMonths",
                "ประกันสังคมเดือน",
                "ประกันสังคม",
                default=0
            )
        ),

        # -------------------------------------------------
        # ประกันสังคม (สถานะ)
        # -------------------------------------------------

        # -------------------------------------------------
        # ประกันสังคม (สถานะ)
        # -------------------------------------------------

        "social_security": clean_text(
            first_value(
                data,
                "social_security",
                "socialSecurity",
                "social_security_status",
                "ประกันสังคม",
                default=""
            )
        ),

        # -------------------------------------------------
        # อายุงาน
        # -------------------------------------------------

        "work_experience": to_int(
            first_value(
                data,
                "work_experience",
                "workExperience",
                "experience",
                "years_of_work",
                "อายุงาน",
                default=None
            )
        ),

        # -------------------------------------------------
        # รายได้ส่วนตัว
        # -------------------------------------------------

        "personal_income": clean_text(
            first_value(
                data,
                "personal_income",
                "personalIncome",
                "income",
                "รายได้ส่วนตัว",
                default=""
            )
        ),

        # -------------------------------------------------
        # รายได้ครอบครัว
        # -------------------------------------------------

        "family_income": clean_text(
            first_value(
                data,
                "family_income",
                "familyIncome",
                "รายได้ครอบครัว",
                default=""
            )
        ),

        # -------------------------------------------------
        # อาชีพบิดา
        # -------------------------------------------------

        "father_job": clean_text(
            first_value(
                data,
                "father_job",
                "fatherJob",
                "บิดา",
                default=""
            )
        ),

        # -------------------------------------------------
        # อาชีพมารดา
        # -------------------------------------------------

        "mother_job": clean_text(
            first_value(
                data,
                "mother_job",
                "motherJob",
                "มารดา",
                default=""
            )
        ),

        # -------------------------------------------------
        # จำนวนสมาชิกครอบครัว
        # -------------------------------------------------

        "family_members": to_int(
            first_value(
                data,
                "family_members",
                "familyMembers",
                "members",
                "จำนวนสมาชิกครอบครัว",
                default=None
            )
        ),

        # -------------------------------------------------
        # องค์ประกอบครอบครัว
        # -------------------------------------------------

        "family_comp": to_list(
            first_value(
                data,
                "family_comp",
                "familyComp",
                "family",
                "family_status",
                "ครอบครัว",
                default=[]
            )
        ),

        # -------------------------------------------------
        # สถานะพิเศษ
        # -------------------------------------------------

        "special_status": to_list(
            first_value(
                data,
                "special_status",
                "specialStatus",
                "special",
                "statuses",
                "สถานะพิเศษ",
                default=[]
            )
        ),

        # -------------------------------------------------
        # ความต้องการ
        # -------------------------------------------------

        "needs": to_list(
            first_value(
                data,
                "needs",
                "need",
                "requirements",
                "ความต้องการ",
                default=[]
            )
        )
    }

    return user


# =========================================================
# VALUE MATCH
# =========================================================

def value_matches(actual, expected):
    if actual is None or expected is None:
        return False

    actual_text = str(actual).strip().lower()
    expected_text = str(expected).strip().lower()

    if not actual_text or not expected_text:
        return False

    # 1. ถ้าเหมือนกันเป๊ะ
    if actual_text == expected_text:
        return True

    aliases = {
        "thai": ["thai", "ไทย", "สัญชาติไทย"],
        "government": ["government", "ข้าราชการ", "ราชการ", "ข้าราชการ/เจ้าหน้าที่รัฐ", "เจ้าหน้าที่รัฐ", "พนักงานราชการ"],
        "children": ["children", "child", "เด็ก", "บุตร", "ลูก", "มีบุตร"],
        "marriage": ["marriage", "married", "สมรส", "แต่งงาน", "คู่สมรส", "มีคู่สมรส"],
        "elderly": ["elderly", "ผู้สูงอายุ", "สูงอายุ"],
        "farmer": ["farmer", "เกษตรกร", "ชาวนา", "ชาวสวน"]
    }

    # 2. เช็คจาก Alias (ถ้า expected เป็น key ใน alias)
    if expected_text in aliases:
        if any(alias_word in actual_text for alias_word in aliases[expected_text]):
            return True

    # 3. เช็คจาก Alias (ถ้า actual เป็น key ใน alias)
    if actual_text in aliases:
        if any(alias_word in expected_text for alias_word in aliases[actual_text]):
            return True

    # 4. แบบ Contains: เช็คว่าคำที่ต้องการ "อยู่ใน" ข้อความที่ส่งมาหรือไม่ (ยืดหยุ่นที่สุด)
    if expected_text in actual_text:
        return True
    
    if actual_text in expected_text:
        return True

    return False


# =========================================================
# FAMILY CONDITION
# =========================================================

def check_family_condition(user, conditions):

    family = user.get("family_comp", [])

    if not isinstance(family, list):
        family = [family]

    family_text = " ".join(
        str(item).strip().lower()
        for item in family
        if item is not None
    )

    # รวม special_status ด้วย
    special_status = user.get(
        "special_status",
        []
    )

    if not isinstance(special_status, list):
        special_status = [special_status]

    special_text = " ".join(
        str(item).strip().lower()
        for item in special_status
        if item is not None
    )

    combined_text = (
        family_text
        + " "
        + special_text
    ).strip()

    for condition in conditions:

        condition_text = str(
            condition
        ).strip().lower()

        # -------------------------------------------------
        # children
        # -------------------------------------------------

        if condition_text in (
            "children",
            "child",
            "เด็ก",
            "บุตร",
            "ลูก"
        ):

            words = [
                "children",
                "child",
                "เด็ก",
                "บุตร",
                "ลูก",
                "มีบุตร"
            ]

            if any(
                word in combined_text
                for word in words
            ):
                return True

        # -------------------------------------------------
        # marriage
        # -------------------------------------------------

        elif condition_text in (
            "marriage",
            "married",
            "สมรส",
            "แต่งงาน",
            "คู่สมรส"
        ):

            words = [
                "marriage",
                "married",
                "สมรส",
                "แต่งงาน",
                "คู่สมรส",
                "มีคู่สมรส"
            ]

            if any(
                word in combined_text
                for word in words
            ):
                return True

        else:

            if condition_text in combined_text:
                return True

    return False


# =========================================================
# CHECK ELDERLY
# =========================================================

def check_elderly_rule(user, rule):

    age = user.get("age")
    min_age = rule.get("min_age")

    if age is None:
        return False, "ไม่พบข้อมูลอายุ"

    if min_age is None:
        return False, "ไม่พบเกณฑ์อายุใน WELFARE_RULES"

    min_age = to_int(min_age)

    if min_age is None:
        return False, "กฎอายุไม่ถูกต้อง"

    if age >= min_age:

        return True, (
            f"อายุ {age} ปี "
            f"เข้าเกณฑ์อายุขั้นต่ำ "
            f"{min_age} ปี"
        )

    return False, (
        f"อายุ {age} ปี "
        f"ยังไม่ถึงเกณฑ์ "
        f"{min_age} ปี"
    )


# =========================================================
# CHECK GOVERNMENT PENSION
# =========================================================

def check_government_pension(user, rule):

    employment_required = rule.get(
        "employment_status"
    )

    work_required = rule.get(
        "min_work_experience"
    )

    # ถ้า rule ไม่ได้กำหนดสถานะงาน
    # ให้ถือว่าเงื่อนไขนี้ผ่านส่วนสถานะ
    if employment_required in (
        None,
        "",
        []
    ):

        employment_ok = True

    else:

        employment_ok = value_matches(
            user.get("employment_status"),
            employment_required
        )

    work = user.get(
        "work_experience"
    )

    work_required = to_int(
        work_required
    )

    # ถ้า rule ไม่ได้กำหนดอายุงาน
    # ให้ถือว่าผ่านส่วนอายุงาน
    if work_required is None:

        work_ok = True

    else:

        work_ok = (
            work is not None
            and work >= work_required
        )

    if employment_ok and work_ok:

        details = []

        if user.get("employment_status"):
            details.append(
                "สถานะการทำงานตรงตามเงื่อนไข"
            )

        if work is not None:
            details.append(
                f"มีอายุการทำงาน {work} ปี"
            )

        if not details:
            details.append(
                "ข้อมูลตรงตามเงื่อนไข"
            )

        return True, " และ ".join(details)

    reasons = []

    if not employment_ok:

        reasons.append(
            "สถานะการทำงานไม่ตรงเงื่อนไข"
        )

    if not work_ok:

        if work_required is not None:

            if work is None:

                reasons.append(
                    f"ไม่พบข้อมูลอายุงาน "
                    f"(ต้องมีอย่างน้อย {work_required} ปี)"
                )

            else:

                reasons.append(
                    f"อายุการทำงาน {work} ปี "
                    f"ไม่ถึงเกณฑ์ {work_required} ปี"
                )

    return False, " และ ".join(reasons)


# =========================================================
# SERVER RULE ENGINE
# =========================================================

def determine_rules(user):

    results = []

    # =====================================================
    # NATIONALITY
    # =====================================================

    rule = WELFARE_RULES.get(
        "nationality"
    )

    if isinstance(rule, dict):

        required = rule.get(
            "required"
        )

        eligible = value_matches(
            user.get("nationality"),
            required
        )

        results.append({

            "rule_key":
                "nationality",

            "eligible":
                eligible,

            "name":
                rule.get(
                    "name",
                    "เงื่อนไขสัญชาติ"
                ),

            "message":
                rule.get(
                    "message",
                    ""
                ),

            "reason":
                (
                    "สัญชาติตรงตามเงื่อนไข"
                    if eligible
                    else
                    "สัญชาติไม่ตรงตามเงื่อนไข"
                )
        })

    # =====================================================
    # ELDERLY
    # =====================================================

    rule = WELFARE_RULES.get(
        "elderly"
    )

    if isinstance(rule, dict):

        eligible, reason = check_elderly_rule(
            user,
            rule
        )

        results.append({

            "rule_key":
                "elderly",

            "eligible":
                eligible,

            "name":
                rule.get(
                    "name",
                    "เบี้ยยังชีพผู้สูงอายุ"
                ),

            "message":
                rule.get(
                    "message",
                    ""
                ),

            "reason":
                reason
        })

    # =====================================================
    # GOVERNMENT PENSION
    # =====================================================

    rule = WELFARE_RULES.get(
        "government_pension"
    )

    if isinstance(rule, dict):

        eligible, reason = check_government_pension(
            user,
            rule
        )

        results.append({

            "rule_key":
                "government_pension",

            "eligible":
                eligible,

            "name":
                rule.get(
                    "name",
                    "เบี้ยบำเหน็จ/บำนาญ"
                ),

            "message":
                rule.get(
                    "message",
                    ""
                ),

            "reason":
                reason
        })

    # =====================================================
    # TAX DEDUCTION
    # =====================================================

    rule = WELFARE_RULES.get(
        "tax_deduction"
    )

    if isinstance(rule, dict):

        conditions = rule.get(
            "family_conditions",
            []
        )

        family_ok = check_family_condition(
            user,
            conditions
        )

        results.append({

            "rule_key":
                "tax_deduction",

            "eligible":
                family_ok,

            "name":
                rule.get(
                    "name",
                    "การลดหย่อนภาษี"
                ),

            "message":
                rule.get(
                    "message",
                    ""
                ),

            "reason":
                (
                    "ข้อมูลครอบครัวตรงตามเงื่อนไข"
                    if family_ok
                    else
                    "ข้อมูลครอบครัวไม่ตรงตามเงื่อนไข"
                )
        })

    # =====================================================
    # NEW CATEGORIES: GOVERNMENT, STATE ENTERPRISE, PRIVATE
    # =====================================================

    # We iterate through all rules to ensure we cover everything in the new dataset
    # but we exclude the ones already handled above to avoid duplicates in 'results'
    # if the user wants them specifically. However, the prompt suggests we are
    # replacing the old logic. The old logic was hardcoded.
    # A better way is to iterate over all rules in WELFARE_RULES.

    # But wait, the previous implementation had specific logic for 'elderly', 'government_pension', etc.
    # Some rules are simple (employment_status match), some are complex (check_elderly_rule).

    # Let's implement a more robust engine that handles different rule types.

    # To avoid rewriting everything, I'll add a loop for the remaining rules
    # that don't have special handler functions.

    processed_keys = {"nationality", "elderly", "government_pension", "tax_deduction"}

    for rule_key, rule in WELFARE_RULES.items():
        if rule_key in processed_keys or not isinstance(rule, dict):
            continue

        eligible = False
        reason = ""

        # 1. Check Employment Status
        emp_req = rule.get("employment_status")
        emp_ok = True
        if emp_req:
            emp_ok = value_matches(user.get("employment_status"), emp_req)

        # 2. Check Min Work Experience
        work_req = to_int(rule.get("min_work_experience"))
        work_ok = True
        if work_req is not None and work_req > 0:
            user_work = to_int(user.get("work_experience"))
            work_ok = user_work >= work_req
            if not work_ok:
                reason = f"อายุงาน {user_work} ปี ไม่ถึงเกณฑ์ {work_req} ปี"

        # 3. Check Social Security Months
        ss_req = to_int(rule.get("social_security_months"))
        ss_ok = True
        if ss_req is not None and ss_req > 0:
            user_ss = to_int(user.get("social_security_months", 0))
            ss_ok = user_ss >= ss_req
            if not ss_ok:
                reason = f"ส่งเงินสมทบประกันสังคม {user_ss} เดือน ไม่ถึงเกณฑ์ {ss_req} เดือน"

        # Combine checks
        if emp_ok and work_ok and ss_ok:
            eligible = True
            if not reason:
                reason = "ข้อมูลตรงตามเงื่อนไข"
        else:
            eligible = False
            if not reason:
                if not emp_ok:
                    reason = "สถานะการทำงานไม่ตรงเงื่อนไข"
                elif not work_ok:
                    pass # reason already set
                elif not ss_ok:
                    pass # reason already set

        results.append({
            "rule_key": rule_key,
            "eligible": eligible,
            "name": rule.get("name", "ไม่ระบุชื่อ"),
            "message": rule.get("message", ""),
            "reason": reason
        })

    return results



# =========================================================
# AI
# =========================================================

def build_ai_url():

    if not AI_API_URL:
        return None

    base_url = AI_API_URL.rstrip("/")

    # -----------------------------------------------------
    # Anthropic
    # -----------------------------------------------------

    if "/v1/messages" in base_url:

        return base_url

    return base_url + "/v1/messages"


def ask_ai_to_analyze(user, rule_results):

    if not AI_API_KEY:
        return None, "ไม่พบ AI_API_KEY"

    if not AI_API_URL:
        return None, "ไม่พบ AI_API_URL"

    if not AI_MODEL:
        return None, "ไม่พบ AI_MODEL"

    url = build_ai_url()

    headers = {

        "x-api-key":
            AI_API_KEY,

        "anthropic-version":
            "2023-06-01",

        "content-type":
            "application/json"
    }

    system_prompt = """
คุณคือ AI วิเคราะห์สิทธิของระบบ THAI RIGHT

หน้าที่ของคุณคือช่วยอธิบายผลการตรวจสอบเท่านั้น

กฎที่ต้องปฏิบัติอย่างเคร่งครัด:

1. ใช้ WELFARE_RULES ที่ระบบส่งมาเท่านั้น
2. ห้ามสร้างสวัสดิการใหม่
3. ห้ามสร้างเงื่อนไขใหม่
4. ห้ามเปลี่ยนเงื่อนไขของ WELFARE_RULES
5. ถ้า SERVER_RULE_CHECK ระบุว่า eligible=false
   ห้ามตอบว่าสิทธินั้น eligible=true
6. ถ้าข้อมูลไม่ครบ ห้ามเดา
7. ตอบ JSON เท่านั้น
8. ใช้ภาษาไทย
9. rule_key ต้องเป็นค่าที่มีอยู่ใน SERVER_RULE_CHECK
10. AI มีหน้าที่อธิบาย ไม่ใช่ตัดสินสิทธิแทน SERVER

รูปแบบ JSON:

{
  "eligible_rules": [
    {
      "rule_key": "key จาก SERVER_RULE_CHECK",
      "eligible": true,
      "reason": "เหตุผลภาษาไทย"
    }
  ],
  "summary": "สรุปผลภาษาไทย"
}
"""

    prompt = {

        "WELFARE_RULES":
            WELFARE_RULES,

        "USER_DATA":
            user,

        "SERVER_RULE_CHECK":
            rule_results
    }

    payload = {

        "model":
            AI_MODEL,

        "max_tokens":
            1500,

        "system":
            system_prompt,

        "messages": [

            {
                "role":
                    "user",

                "content":
                    json.dumps(
                        prompt,
                        ensure_ascii=False
                    )
            }
        ]
    }

    try:

        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=60
        )

        if response.status_code != 200:

            return None, (
                f"AI API error "
                f"{response.status_code}: "
                f"{response.text[:1000]}"
            )

        result = response.json()

        answer = ""

        content = result.get(
            "content",
            []
        )

        if isinstance(content, list):

            for item in content:

                if not isinstance(item, dict):
                    continue

                if item.get("type") == "text":

                    answer += item.get(
                        "text",
                        ""
                    )

        elif isinstance(content, str):

            answer = content

        if not answer.strip():

            return None, (
                "AI ไม่ส่งข้อความกลับมา"
            )

        answer = answer.strip()

        # -------------------------------------------------
        # ลบ Markdown JSON fence
        # -------------------------------------------------

        if answer.startswith("```"):

            lines = answer.splitlines()

            cleaned = []

            for line in lines:

                stripped = line.strip()

                if stripped.startswith("```"):
                    continue

                cleaned.append(line)

            answer = "\n".join(
                cleaned
            ).strip()

        # -------------------------------------------------
        # ถ้ามีข้อความก่อน JSON
        # ให้หา { ... }
        # -------------------------------------------------

        if not answer.startswith("{"):

            start = answer.find("{")
            end = answer.rfind("}")

            if start >= 0 and end > start:

                answer = answer[
                    start:end + 1
                ]

        ai_result = json.loads(
            answer
        )

        if not isinstance(
            ai_result,
            dict
        ):

            return None, (
                "AI ส่ง JSON ในรูปแบบไม่ถูกต้อง"
            )

        return ai_result, None

    except json.JSONDecodeError:

        return None, (
            "AI ส่งผลลัพธ์ที่ไม่ใช่ JSON"
        )

    except requests.exceptions.Timeout:

        return None, (
            "เชื่อมต่อ AI หมดเวลา"
        )

    except requests.exceptions.ConnectionError:

        return None, (
            "ไม่สามารถเชื่อมต่อ AI API ได้"
        )

    except requests.exceptions.RequestException as e:

        return None, (
            f"เชื่อมต่อ AI ไม่สำเร็จ: {e}"
        )

    except Exception as e:

        return None, str(e)


# =========================================================
# CHECK RIGHTS
# =========================================================

@app.route(
    "/api/check-rights",
    methods=["POST", "OPTIONS"]
)
def check_rights():

    # -----------------------------------------------------
    # CORS preflight
    # -----------------------------------------------------

    if request.method == "OPTIONS":

        return jsonify({
            "success": True
        })

    try:

        # =================================================
        # GET JSON
        # =================================================

        data = request.get_json(
            silent=True
        )

        if not isinstance(data, dict):

            data = {}

        print()
        print("=" * 70)
        print("ข้อมูลจาก 3.html")
        print("=" * 70)

        print(
            json.dumps(
                data,
                ensure_ascii=False,
                indent=2
            )
        )

        print("=" * 70)

        # =================================================
        # NORMALIZE
        # =================================================

        user = normalize_user_data(
            data
        )

        print()
        print("=" * 70)
        print("ข้อมูลหลัง NORMALIZE")
        print("=" * 70)

        print(
            json.dumps(
                user,
                ensure_ascii=False,
                indent=2
            )
        )

        print("=" * 70)

        # =================================================
        # VALIDATE
        # =================================================

        # อายุเป็นข้อมูลหลัก
        if user["age"] is None:

            return jsonify({

                "success":
                    False,

                "message":
                    "กรุณาระบุอายุ",

                "field":
                    "age",

                "received_data":
                    data

            }), 400

        # อายุสมเหตุสมผล
        if user["age"] < 0 or user["age"] > 150:

            return jsonify({

                "success":
                    False,

                "message":
                    "อายุไม่ถูกต้อง",

                "field":
                    "age"

            }), 400

        # จังหวัด
        if not user["province"]:

            return jsonify({

                "success":
                    False,

                "message":
                    "กรุณาเลือกจังหวัด",

                "field":
                    "province"

            }), 400

        # สัญชาติ
        if not user["nationality"]:

            return jsonify({

                "success":
                    False,

                "message":
                    "กรุณาเลือกสัญชาติ",

                "field":
                    "nationality"

            }), 400

        # =================================================
        # IMPORTANT
        #
        # ไม่บังคับ employment_status แล้ว
        #
        # เพราะบางสิทธิ เช่น ผู้สูงอายุ
        # ไม่จำเป็นต้องมีข้อมูลสถานะการทำงาน
        # =================================================

        # =================================================
        # SERVER RULE ENGINE
        # =================================================

        rule_results = determine_rules(
            user
        )

        print()
        print("=" * 70)
        print("ผลตรวจ WELFARE_RULES")
        print("=" * 70)

        print(
            json.dumps(
                rule_results,
                ensure_ascii=False,
                indent=2
            )
        )

        print("=" * 70)

        # =================================================
        # SERVER ELIGIBLE
        # =================================================

        server_eligible = [

            item

            for item in rule_results

            if item.get("eligible") is True

        ]

        # =================================================
        # AI ANALYSIS
        # =================================================

        ai_result, ai_error = ask_ai_to_analyze(
            user,
            rule_results
        )

        # =================================================
        # AI ERROR
        #
        # ใช้ SERVER เป็นตัวตัดสินแทน
        # =================================================

        if ai_result is None:

            print()
            print(
                "AI ERROR:",
                ai_error
            )

            final_rights = [

                {

                    "rule_key":
                        item["rule_key"],

                    "name":
                        item["name"],

                    "message":
                        item["message"],

                    "reason":
                        item["reason"],

                    "eligible":
                        True,

                    "source":
                        "WELFARE_RULES"

                }

                for item in server_eligible

            ]

            ai_summary = (
                "ระบบตรวจสอบสิทธิจาก "
                "WELFARE_RULES "
                "โดยไม่ได้ใช้ AI"
            )

            response_data = {

                "success":
                    True,

                "ai_used":
                    False,

                "ai_error":
                    ai_error,

                "message":
                    "ตรวจสอบสิทธิจาก WELFARE_RULES สำเร็จ",

                "user":
                    user,

                "rules":
                    rule_results,

                "rights":
                    final_rights,

                "total":
                    len(final_rights),

                "ai_summary":
                    ai_summary

            }

            print()
            print("=" * 70)
            print("ผลที่จะส่งไป 4.html")
            print("=" * 70)

            print(
                json.dumps(
                    response_data,
                    ensure_ascii=False,
                    indent=2
                )
            )

            print("=" * 70)

            return jsonify(
                response_data
            )

        # =================================================
        # AI RESULT
        # =================================================

        server_map = {

            item["rule_key"]:
                item

            for item in rule_results

        }

        ai_items = ai_result.get(
            "eligible_rules",
            []
        )

        if not isinstance(
            ai_items,
            list
        ):

            ai_items = []

        final_rights = []

        # =================================================
        # AI FILTER
        # =================================================

        for ai_item in ai_items:

            if not isinstance(
                ai_item,
                dict
            ):
                continue

            rule_key = ai_item.get(
                "rule_key"
            )

            if not rule_key:
                continue

            if rule_key not in server_map:
                continue

            server_rule = server_map[
                rule_key
            ]

            # -------------------------------------------------
            # SERVER เป็นตัวตัดสินเสมอ
            # -------------------------------------------------

            if server_rule.get(
                "eligible"
            ) is not True:

                continue

            final_rights.append({

                "rule_key":
                    rule_key,

                "name":
                    server_rule["name"],

                "message":
                    server_rule["message"],

                "reason":
                    ai_item.get(
                        "reason"
                    ) or server_rule["reason"],

                "eligible":
                    True,

                "source":
                    "WELFARE_RULES + AI"

            })

        # =================================================
        # SAFETY FALLBACK
        # =================================================

        if not final_rights:

            final_rights = [

                {

                    "rule_key":
                        item["rule_key"],

                    "name":
                        item["name"],

                    "message":
                        item["message"],

                    "reason":
                        item["reason"],

                    "eligible":
                        True,

                    "source":
                        "WELFARE_RULES"

                }

                for item in server_eligible

            ]

        # =================================================
        # SUMMARY
        # =================================================

        ai_summary = ai_result.get(
            "summary",
            ""
        )

        if not isinstance(
            ai_summary,
            str
        ):

            ai_summary = str(
                ai_summary
            )

        ai_summary = ai_summary.strip()

        if not ai_summary:

            if final_rights:

                ai_summary = (
                    f"พบสวัสดิการที่ตรงเงื่อนไข "
                    f"{len(final_rights)} รายการ"
                )

            else:

                ai_summary = (
                    "ไม่พบสวัสดิการที่ตรงกับข้อมูล"
                )

        # =================================================
        # RESPONSE
        # =================================================

        response_data = {

            "success":
                True,

            "ai_used":
                True,

            "message":
                "ตรวจสอบสิทธิสำเร็จ",

            "user":
                user,

            "rules":
                rule_results,

            "rights":
                final_rights,

            "total":
                len(final_rights),

            "ai_summary":
                ai_summary

        }

        print()
        print("=" * 70)
        print("ผลที่จะส่งไป 4.html")
        print("=" * 70)

        print(
            json.dumps(
                response_data,
                ensure_ascii=False,
                indent=2
            )
        )

        print("=" * 70)

        return jsonify(
            response_data
        )

    except Exception as e:

        print()
        print("=" * 70)
        print("CHECK RIGHTS ERROR")
        print("=" * 70)

        traceback.print_exc()

        print("=" * 70)

        return jsonify({

            "success":
                False,

            "message":
                "เกิดข้อผิดพลาดในการตรวจสอบสิทธิ",

            "error":
                str(e)

        }), 500


# =========================================================
# ROOT
# =========================================================

@app.route("/", methods=["GET"])
def index():

    return jsonify({

        "success":
            True,

        "name":
            "THAI RIGHT AI API",

        "version":
            "4.1",

        "ai_model":
            AI_MODEL,

        "database":
            str(DB_PATH),

        "database_exists":
            DB_PATH.exists(),

        "rules_count":
            len(WELFARE_RULES),

        "endpoints": [

            "/api/health",

            "/api/ai/status",

            "/api/rules",

            "/api/welfare",

            "/api/check-rights"

        ]

    })


# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    print()
    print("=" * 70)
    print("THAI RIGHT AI")
    print("=" * 70)

    print(
        f"Database : {DB_PATH}"
    )

    print(
        f"DB Exists: {DB_PATH.exists()}"
    )

    print(
        f"AI URL   : {AI_API_URL}"
    )

    print(
        f"AI MODEL : {AI_MODEL}"
    )

    print(
        "AI KEY   : "
        + (
            "พบแล้ว"
            if AI_API_KEY
            else "ไม่พบ"
        )
    )

    print(
        f"Rules    : {len(WELFARE_RULES)}"
    )

    print(
        "API      : http://127.0.0.1:5000"
    )

    print("=" * 70)
    print()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )