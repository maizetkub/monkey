import sqlite3
from pathlib import Path


# =========================================================
# ตำแหน่งฐานข้อมูล
# =========================================================

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "thai_right.db"


# =========================================================
# รายชื่อจังหวัด 77 จังหวัด
# =========================================================

PROVINCES = [
    ("bangkok", "กรุงเทพมหานคร"),

    ("krabi", "กระบี่"),
    ("kanchanaburi", "กาญจนบุรี"),
    ("kalasin", "กาฬสินธุ์"),
    ("kamphaeng_phet", "กำแพงเพชร"),
    ("khon_kaen", "ขอนแก่น"),
    ("chanthaburi", "จันทบุรี"),
    ("chachoengsao", "ฉะเชิงเทรา"),
    ("chonburi", "ชลบุรี"),
    ("chai_nat", "ชัยนาท"),
    ("chaiyaphum", "ชัยภูมิ"),
    ("chumphon", "ชุมพร"),

    ("trang", "ตรัง"),
    ("trat", "ตราด"),
    ("tak", "ตาก"),

    ("nakhon_nayok", "นครนายก"),
    ("nakhon_pathom", "นครปฐม"),
    ("nakhon_phanom", "นครพนม"),
    ("nakhon_ratchasima", "นครราชสีมา"),
    ("nakhon_si_thammarat", "นครศรีธรรมราช"),
    ("nakhon_sawan", "นครสวรรค์"),

    ("nonthaburi", "นนทบุรี"),
    ("narathiwat", "นราธิวาส"),
    ("nan", "น่าน"),

    ("bueng_kan", "บึงกาฬ"),
    ("buriram", "บุรีรัมย์"),

    ("pathum_thani", "ปทุมธานี"),

    ("prachuap_khirikhan", "ประจวบคีรีขันธ์"),
    ("prachinburi", "ปราจีนบุรี"),
    ("phra_nakhon_si_ayutthaya", "พระนครศรีอยุธยา"),
    ("pattani", "ปัตตานี"),

    ("phayao", "พะเยา"),
    ("phang_nga", "พังงา"),
    ("phatthalung", "พัทลุง"),
    ("phichit", "พิจิตร"),
    ("phitsanulok", "พิษณุโลก"),
    ("phuket", "ภูเก็ต"),

    ("maha_sarakham", "มหาสารคาม"),
    ("mukdahan", "มุกดาหาร"),

    ("yasothon", "ยโสธร"),
    ("yala", "ยะลา"),

    ("roi_et", "ร้อยเอ็ด"),
    ("ranong", "ระนอง"),
    ("rayong", "ระยอง"),
    ("ratchaburi", "ราชบุรี"),

    ("lopburi", "ลพบุรี"),

    ("lampang", "ลำปาง"),
    ("lamphun", "ลำพูน"),

    ("sisaket", "ศรีสะเกษ"),
    ("sakonnakhon", "สกลนคร"),
    ("songkhla", "สงขลา"),
    ("satun", "สตูล"),

    ("samut_prakan", "สมุทรปราการ"),
    ("samut_songkhram", "สมุทรสงคราม"),
    ("samut_sakhon", "สมุทรสาคร"),

    ("sa_kaeo", "สระแก้ว"),
    ("sara_buri", "สระบุรี"),
    ("sing_buri", "สิงห์บุรี"),

    ("sukhothai", "สุโขทัย"),
    ("suphan_buri", "สุพรรณบุรี"),
    ("surat_thani", "สุราษฎร์ธานี"),
    ("surin", "สุรินทร์"),

    ("nong_khai", "หนองคาย"),
    ("nong_bua_lamphu", "หนองบัวลำภู"),

    ("ang_thong", "อ่างทอง"),
    ("amnat_charoen", "อำนาจเจริญ"),

    ("udon_thani", "อุดรธานี"),
    ("uttaradit", "อุตรดิตถ์"),
    ("uthai_thani", "อุทัยธานี"),
    ("ubon_ratchathani", "อุบลราชธานี"),

    ("chiang_mai", "เชียงใหม่"),
    ("chiang_rai", "เชียงราย"),

    ("phetchaburi", "เพชรบุรี"),
    ("phetchabun", "เพชรบูรณ์"),
    ("phrae", "แพร่"),

    ("mae_hong_son", "แม่ฮ่องสอน"),
    ("loei", "เลย"),
]


# =========================================================
# เชื่อมต่อ Database
# =========================================================

def get_connection():

    conn = sqlite3.connect(DB_PATH)

    conn.row_factory = sqlite3.Row

    return conn


# =========================================================
# สร้าง Database
# =========================================================

def init_database():

    conn = get_connection()

    cursor = conn.cursor()


    # =====================================================
    # ตารางสิทธิสวัสดิการ
    # =====================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS welfare_programs (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            external_id TEXT UNIQUE,

            name TEXT NOT NULL,

            description TEXT,

            min_age INTEGER,

            max_age INTEGER,

            income_limit INTEGER,

            required_status TEXT,

            source TEXT,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)


    # =====================================================
    # ตารางจังหวัด
    # =====================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS provinces (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            code TEXT UNIQUE NOT NULL,

            name TEXT NOT NULL
        )
    """)


    # =====================================================
    # ตารางสำหรับเก็บเงื่อนไขเพิ่มเติม
    # =====================================================

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS welfare_conditions (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            welfare_program_id INTEGER NOT NULL,

            condition_type TEXT NOT NULL,

            condition_value TEXT,

            FOREIGN KEY (welfare_program_id)
            REFERENCES welfare_programs(id)
        )
    """)


    # =====================================================
    # เพิ่มจังหวัด 77 จังหวัด
    # =====================================================

    cursor.executemany("""
        INSERT OR IGNORE INTO provinces
        (code, name)
        VALUES (?, ?)
    """, PROVINCES)


    conn.commit()

    conn.close()


    print("=================================")
    print("DATABASE INITIALIZED")
    print("=================================")
    print(f"Database : {DB_PATH}")
    print(f"จังหวัด   : {len(PROVINCES)} จังหวัด")
    print("=================================")


# =========================================================
# ตรวจสอบจังหวัด
# =========================================================

def check_provinces():

    conn = get_connection()

    cursor = conn.cursor()

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM provinces
    """)

    result = cursor.fetchone()

    total = result["total"]

    print(f"จังหวัดใน Database : {total}")


    if total == 77:

        print("✅ จังหวัดครบ 77 จังหวัด")

    else:

        print("❌ จังหวัดยังไม่ครบ")


    print("---------------------------------")


    cursor.execute("""
        SELECT id, code, name
        FROM provinces
        ORDER BY id
    """)

    provinces = cursor.fetchall()


    for province in provinces:

        print(
            province["id"],
            province["code"],
            province["name"]
        )


    conn.close()


# =========================================================
# Main
# =========================================================

if __name__ == "__main__":

    init_database()

    check_provinces()