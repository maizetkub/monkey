import os
import requests

from dotenv import load_dotenv
from flask import Flask, jsonify, request


# =========================================================
# CONFIG
# =========================================================

load_dotenv()

AI_API_KEY = os.getenv("AI_API_KEY")
AI_API_URL = os.getenv("AI_API_URL")
AI_MODEL = os.getenv("AI_MODEL")

app = Flask(__name__)


# =========================================================
# AI CONFIG CHECK
# =========================================================

print("=================================")
print("       PSU GEMMA CONFIG")
print("=================================")

if AI_API_KEY:
    print("✅ พบ AI_API_KEY แล้ว")
    print("KEY   :", AI_API_KEY[:5] + "*****")
else:
    print("❌ ไม่พบ AI_API_KEY")

print("URL   :", AI_API_URL)
print("MODEL :", AI_MODEL)

print("=================================")


# =========================================================
# HEALTH CHECK
# =========================================================

@app.route("/api/health", methods=["GET"])
def health():

    return jsonify({
        "success": True,
        "message": "AI API พร้อมใช้งาน",
        "model": AI_MODEL
    })


# =========================================================
# AI CHAT
# =========================================================

@app.route("/api/ai/chat", methods=["POST"])
def ai_chat():

    try:

        # -------------------------------------------------
        # รับ JSON
        # -------------------------------------------------

        data = request.get_json(silent=True)

        if not data:

            return jsonify({
                "success": False,
                "message": "ต้องส่ง JSON"
            }), 400


        # -------------------------------------------------
        # รับข้อความ
        # -------------------------------------------------

        message = data.get("message", "").strip()

        if not message:

            return jsonify({
                "success": False,
                "message": "กรุณาระบุ message"
            }), 400


        # -------------------------------------------------
        # ตรวจ API CONFIG
        # -------------------------------------------------

        if not AI_API_KEY:

            return jsonify({
                "success": False,
                "message": "ไม่พบ AI_API_KEY"
            }), 500


        if not AI_API_URL:

            return jsonify({
                "success": False,
                "message": "ไม่พบ AI_API_URL"
            }), 500


        if not AI_MODEL:

            return jsonify({
                "success": False,
                "message": "ไม่พบ AI_MODEL"
            }), 500


        # -------------------------------------------------
        # URL
        # -------------------------------------------------

        url = AI_API_URL.rstrip("/") + "/v1/messages"


        # -------------------------------------------------
        # Headers
        # -------------------------------------------------

        headers = {
            "x-api-key": AI_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }


        # -------------------------------------------------
        # Request Body
        # -------------------------------------------------

        body = {
            "model": AI_MODEL,
            "max_tokens": 500,
            "messages": [
                {
                    "role": "user",
                    "content": message
                }
            ]
        }


        # -------------------------------------------------
        # ส่งไป PSU Gemma
        # -------------------------------------------------

        response = requests.post(
            url,
            headers=headers,
            json=body,
            timeout=60
        )


        # -------------------------------------------------
        # ถ้า API Error
        # -------------------------------------------------

        if response.status_code != 200:

            return jsonify({
                "success": False,
                "status_code": response.status_code,
                "message": "เรียก AI ไม่สำเร็จ",
                "error": response.text
            }), response.status_code


        # -------------------------------------------------
        # อ่าน Response
        # -------------------------------------------------

        result = response.json()


        # -------------------------------------------------
        # ดึงข้อความจาก Anthropic API
        # -------------------------------------------------

        answer = ""

        content = result.get("content", [])

        for item in content:

            if item.get("type") == "text":

                answer += item.get("text", "")


        # -------------------------------------------------
        # ส่งกลับ
        # -------------------------------------------------

        return jsonify({
            "success": True,
            "model": AI_MODEL,
            "message": message,
            "answer": answer,
            "raw": result
        })


    except requests.exceptions.Timeout:

        return jsonify({
            "success": False,
            "message": "AI API ใช้เวลานานเกินไป"
        }), 504


    except requests.exceptions.RequestException as e:

        return jsonify({
            "success": False,
            "message": "เชื่อมต่อ AI API ไม่สำเร็จ",
            "error": str(e)
        }), 502


    except Exception as e:

        return jsonify({
            "success": False,
            "message": "เกิดข้อผิดพลาด",
            "error": str(e)
        }), 500


# =========================================================
# ROOT
# =========================================================

@app.route("/", methods=["GET"])
def index():

    return jsonify({
        "success": True,
        "name": "THAI RIGHT AI",
        "model": AI_MODEL,
        "endpoints": [
            "/api/health",
            "/api/ai/chat"
        ]
    })


# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":

    print()
    print("========================================")
    print("          THAI RIGHT AI")
    print("========================================")
    print("API   : http://127.0.0.1:5000")
    print("MODEL :", AI_MODEL)
    print("========================================")
    print()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )