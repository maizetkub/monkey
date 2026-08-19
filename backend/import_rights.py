import json
import sqlite3
from pathlib import Path


# =========================================================
# PATH
# =========================================================

BASE_DIR = Path(__file__).resolve().parent

DB_PATH = BASE_DIR / "thai_right.db"

RIGHTS_FILE = BASE_DIR.parent / "data" / "rights.json"


# =========================================================
# โหลด JSON
# =========================================================

def load_rights():

    print("=================================")
    print("กำลังโหลดข้อมูลสิทธิ")
    print("=================================")

    print(f"ไฟล์ : {RIGHTS_FILE}")

    if not RIGHTS_FILE.exists():

        print("❌ ไม่พบไฟล์ rights.json")

        return []


    try:

        with open(
            RIGHTS_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            data = json.load(file)


        # รองรับกรณี JSON เป็น list
        if isinstance(data, list):

            rights = data


        # รองรับกรณี JSON เป็น object
        elif isinstance(data, dict):

            if isinstance(data.get("rights"), list):

                rights = data["rights"]

            elif isinstance(data.get("programs"), list):

                rights = data["programs"]

            else:

                rights = []


        else:

            rights = []


        print(f"พบข้อมูลสิทธิ : {len(rights)} รายการ")

        return rights


    except json.JSONDecodeError as e:

        print("❌ rights.json รูปแบบไม่ถูกต้อง")

        print(e)

        return []


    except Exception as e:

        print("❌ ไม่สามารถอ่าน rights.json")

        print(e)

        return []


# =========================================================
# เชื่อม Database
# =========================================================

def get_connection():

    conn = sqlite3.connect(DB_PATH)

    conn.row_factory = sqlite3.Row

    return conn


# =========================================================
# เตรียมตารางสำหรับข้อมูลเพิ่มเติม
# =========================================================

def prepare_tables(conn):

    cursor = conn.cursor()


    # -----------------------------------------------------
    # เพิ่ม conditions_json ถ้ายังไม่มี
    # -----------------------------------------------------

    cursor.execute("""
        PRAGMA table_info(welfare_programs)
    """)

    columns = [
        row["name"]
        for row in cursor.fetchall()
    ]


    if "conditions_json" not in columns:

        cursor.execute("""
            ALTER TABLE welfare_programs
            ADD COLUMN conditions_json TEXT
        """)


    # -----------------------------------------------------
    # ตารางความต้องการ
    # -----------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS welfare_needs (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            welfare_program_id INTEGER NOT NULL,

            need TEXT NOT NULL,

            FOREIGN KEY (welfare_program_id)
            REFERENCES welfare_programs(id)
        )
    """)


    conn.commit()


# =========================================================
# แปลงค่าเป็นข้อความ
# =========================================================

def to_text(value):

    if value is None:

        return None


    if isinstance(value, (dict, list)):

        return json.dumps(
            value,
            ensure_ascii=False
        )


    return str(value)


# =========================================================
# Import Rights
# =========================================================

def import_rights():

    rights = load_rights()


    if not rights:

        print("❌ ไม่มีข้อมูลสิทธิให้นำเข้า")

        return


    conn = get_connection()

    cursor = conn.cursor()


    prepare_tables(conn)


    imported = 0

    skipped = 0


    print()
    print("=================================")
    print("กำลังนำเข้าข้อมูล")
    print("=================================")


    for index, right in enumerate(rights, start=1):

        try:

            # =================================================
            # ข้อมูลพื้นฐาน
            # =================================================

            external_id = right.get("id")

            name = right.get("name")

            description = right.get("description")

            source = right.get("source")


            # =================================================
            # Conditions
            # =================================================

            conditions = right.get(
                "conditions",
                {}
            )


            if not isinstance(conditions, dict):

                conditions = {}


            min_age = conditions.get(
                "min_age"
            )


            max_age = conditions.get(
                "max_age"
            )


            income = conditions.get(
                "income"
            )


            status = conditions.get(
                "status"
            )


            # =================================================
            # แปลงข้อมูลเป็นข้อความสำหรับ Database
            # =================================================

            required_status = to_text(status)

            conditions_json = json.dumps(
                conditions,
                ensure_ascii=False
            )


            # =================================================
            # ตรวจว่ามีข้อมูลนี้แล้วหรือไม่
            # =================================================

            existing = None


            if external_id is not None:

                cursor.execute("""
                    SELECT id
                    FROM welfare_programs
                    WHERE external_id = ?
                """, (
                    str(external_id),
                ))

                existing = cursor.fetchone()


            # =================================================
            # INSERT / UPDATE
            # =================================================

            if existing:

                welfare_id = existing["id"]


                cursor.execute("""
                    UPDATE welfare_programs

                    SET
                        name = ?,
                        description = ?,
                        min_age = ?,
                        max_age = ?,
                        required_status = ?,
                        source = ?,
                        conditions_json = ?

                    WHERE id = ?
                """, (

                    name,
                    description,
                    min_age,
                    max_age,
                    required_status,
                    source,
                    conditions_json,
                    welfare_id
                ))


                # ลบ needs เดิมก่อน
                cursor.execute("""
                    DELETE FROM welfare_needs
                    WHERE welfare_program_id = ?
                """, (
                    welfare_id,
                ))


            else:

                cursor.execute("""
                    INSERT INTO welfare_programs (

                        external_id,
                        name,
                        description,
                        min_age,
                        max_age,
                        income_limit,
                        required_status,
                        source,
                        conditions_json

                    )

                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (

                    str(external_id)
                    if external_id is not None
                    else None,

                    name,

                    description,

                    min_age,

                    max_age,

                    None,

                    required_status,

                    source,

                    conditions_json
                ))


                welfare_id = cursor.lastrowid


            # =================================================
            # Needs
            # =================================================

            needs = right.get(
                "needs",
                []
            )


            if isinstance(needs, list):

                for need in needs:

                    if need is None:

                        continue


                    cursor.execute("""
                        INSERT INTO welfare_needs (

                            welfare_program_id,
                            need

                        )

                        VALUES (?, ?)
                    """, (

                        welfare_id,

                        str(need)
                    ))


            # =================================================
            # สำเร็จ
            # =================================================

            imported += 1


            print(
                f"[{index}/{len(rights)}] "
                f"นำเข้า: {name}"
            )


        except Exception as e:

            skipped += 1

            print(
                f"❌ รายการที่ {index} "
                f"นำเข้าไม่สำเร็จ"
            )

            print(e)


    conn.commit()

    conn.close()


    # =========================================================
    # สรุป
    # =========================================================

    print()
    print("=================================")
    print("IMPORT สำเร็จ")
    print("=================================")

    print(
        f"ข้อมูลจาก JSON : {len(rights)}"
    )

    print(
        f"นำเข้าสำเร็จ   : {imported}"
    )

    print(
        f"ข้าม/ผิดพลาด   : {skipped}"
    )

    print("=================================")


# =========================================================
# ตรวจสอบข้อมูลใน Database
# =========================================================

def check_database():

    conn = get_connection()

    cursor = conn.cursor()


    # -----------------------------------------------------
    # จำนวนสิทธิ
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM welfare_programs
    """)

    total_rights = cursor.fetchone()["total"]


    # -----------------------------------------------------
    # จำนวน needs
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM welfare_needs
    """)

    total_needs = cursor.fetchone()["total"]


    # -----------------------------------------------------
    # จำนวนจังหวัด
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM provinces
    """)

    total_provinces = cursor.fetchone()["total"]


    print()
    print("=================================")
    print("ตรวจสอบ DATABASE")
    print("=================================")

    print(
        f"สิทธิ              : {total_rights}"
    )

    print(
        f"ความต้องการ        : {total_needs}"
    )

    print(
        f"จังหวัด             : {total_provinces}"
    )

    print("=================================")


    # -----------------------------------------------------
    # แสดงตัวอย่าง 5 สิทธิ
    # -----------------------------------------------------

    cursor.execute("""
        SELECT
            id,
            external_id,
            name,
            min_age,
            max_age,
            required_status,
            source

        FROM welfare_programs

        ORDER BY id

        LIMIT 5
    """)


    rows = cursor.fetchall()


    print()
    print("ตัวอย่างข้อมูล")
    print("---------------------------------")


    for row in rows:

        print()
        print(
            f"ID          : {row['id']}"
        )

        print(
            f"External ID : {row['external_id']}"
        )

        print(
            f"ชื่อ         : {row['name']}"
        )

        print(
            f"อายุ         : "
            f"{row['min_age']} - "
            f"{row['max_age']}"
        )

        print(
            f"สถานะ        : "
            f"{row['required_status']}"
        )

        print(
            f"แหล่งข้อมูล  : "
            f"{row['source']}"
        )


    conn.close()


# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    import_rights()

    check_database()