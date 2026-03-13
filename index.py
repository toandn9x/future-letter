import os
import json
import smtplib
import schedule
import time
from datetime import datetime, timedelta
from flask import Flask, request, send_file, render_template_string, jsonify, Response
from email.mime.text import MIMEText
from threading import Thread

app = Flask(__name__)

DATA_DIR = "data"

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SMTP_USER = "toandn622@gmail.com"
SMTP_PASS = "YOUR_PASS"

if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

# =========================
# SAVE DATA
# =========================

def save_data(data):

    file_name = datetime.now().strftime("%Y-%m-%d") + ".txt"
    path = os.path.join(DATA_DIR, file_name)

    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False) + "\n")


# =========================
# SUBMIT API
# =========================

@app.route("/submit", methods=["POST"])
def submit():

    try:

        email = request.form.get("email")
        message = request.form.get("message")
        months = request.form.get("time")

        if not email or not message or not months:
            return jsonify({
                "status": "error",
                "message": "Thiếu dữ liệu gửi"
            })

        months = int(months)

        send_date = datetime.now() + timedelta(days=months * 30)

        data = {
            "email": email,
            "message": message,
            "time": months,
            "send_at": send_date.strftime("%Y-%m-%d"),
            "status": "pending"
        }

        save_data(data)

        return jsonify({
            "status": "success",
            "message": "Thư của bạn đã được lưu thành công!"
        })

    except Exception as e:

        return jsonify({
            "status": "error",
            "message": str(e)
        })


# =========================
# SEND EMAIL
# =========================

def send_email(to_email, content):

    msg = MIMEText(content, "plain", "utf-8")
    msg["Subject"] = "Lá thư xuyên thời gian..."
    msg["From"] = SMTP_USER
    msg["To"] = to_email

    server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
    server.starttls()
    server.login(SMTP_USER, SMTP_PASS)

    server.sendmail(SMTP_USER, to_email, msg.as_string())
    server.quit()


# =========================
# PROCESS EMAILS
# =========================

def process_emails():

    today = datetime.now().strftime("%Y-%m-%d")

    for file in os.listdir(DATA_DIR):

        path = os.path.join(DATA_DIR, file)

        lines = []

        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        new_lines = []

        for line in lines:

            data = json.loads(line)

            if data["send_at"] == today and data["status"] == "pending":

                try:
                    send_email(data["email"], data["message"])
                    data["status"] = "sent"
                except:
                    pass

            new_lines.append(json.dumps(data, ensure_ascii=False) + "\n")

        with open(path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)


# =========================
# GET ALL DATA
# =========================

def get_all():

    result = []

    for file in os.listdir(DATA_DIR):

        path = os.path.join(DATA_DIR, file)

        with open(path, "r", encoding="utf-8") as f:

            for line in f:
                result.append(json.loads(line))

    return result


# =========================
# SEND NOW API (ADMIN)
# =========================

@app.route("/admin/send_now", methods=["POST"])
def admin_send_now():
    auth = request.authorization
    if not auth or auth.username != 'admin' or auth.password != 'admin123@':
        return jsonify({"status": "error", "message": "Unauthorized"}), 401

    item = request.json
    target_email = item.get("email")
    target_message = item.get("message")
    target_send_at = item.get("send_at")

    for file in os.listdir(DATA_DIR):
        path = os.path.join(DATA_DIR, file)
        
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
            
        for line in lines:
            if not line.strip(): continue
            data = json.loads(line)
            
            if data["status"] == "pending" and data["email"] == target_email and data["message"] == target_message and data["send_at"] == target_send_at:
                try:
                    send_email(data["email"], data["message"])
                    return jsonify({"status": "success", "message": "Sent successfully! Thư vẫn được giữ pending để gửi theo đúng lịch."})
                except Exception as e:
                    return jsonify({"status": "error", "message": str(e)})
            
    return jsonify({"status": "error", "message": "Letter not found or already sent."})


# =========================
# DASHBOARD
# =========================

@app.route("/admin")
def dashboard():
    auth = request.authorization
    if not auth or auth.username != 'admin' or auth.password != 'admin123@':
        return Response(
            'Could not verify your access level for that URL.\n'
            'You have to login with proper credentials', 401,
            {'WWW-Authenticate': 'Basic realm="Login Required"'}
        )

    data = get_all()

    total = len(data)
    sent = len([d for d in data if d["status"] == "sent"])
    pending = total - sent

    html = """
    <html>
    <head>
    <title>Future Mail Dashboard</title>
    <style>
    body{
        font-family:Arial;
        background:#0c0c18;
        color:white;
        padding:40px;
    }

    table{
        width:100%;
        border-collapse:collapse;
        margin-top:20px;
    }

    td,th{
        border:1px solid #444;
        padding:10px;
    }

    th{
        background:#222;
    }

    .card{
        display:inline-block;
        margin-right:20px;
        padding:20px;
        background:#111;
        border-radius:10px;
    }
    </style>
    </head>

    <body>

    <h1>Future Mail Dashboard</h1>

    <div class="card">Total: {{total}}</div>
    <div class="card">Sent: {{sent}}</div>
    <div class="card">Pending: {{pending}}</div>

    <table>
    <tr>
    <th>Email</th>
    <th>Message</th>
    <th>Send Date</th>
    <th>Status</th>
    <th>Action</th>
    </tr>

    {% for i in data %}
    <tr>
    <td>{{i.email}}</td>
    <td>{{i.message}}</td>
    <td>{{i.send_at}}</td>
    <td>{{i.status}}</td>
    <td>
        {% if i.status == 'pending' %}
        <button style="padding: 5px 10px; cursor: pointer; background: #6e3cff; color: white; border: none; border-radius: 4px;" onclick="sendNow({{ loop.index0 }})">Send Now</button>
        {% endif %}
    </td>
    </tr>
    {% endfor %}

    </table>

    <script>
    const lettersData = {{ data | tojson }};
    function sendNow(index) {
        const item = lettersData[index];
        if(!confirm("Send this email to " + item.email + " now?")) return;
        
        fetch("/admin/send_now", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(item),
            credentials: "same-origin"
        })
        .then(res => res.json())
        .then(data => {
            if(data.status === "success") {
                alert("Email sent!");
            } else {
                alert("Error: " + data.message);
            }
        })
        .catch(err => alert("Request failed"));
    }
    </script>
    </body>
    </html>
    """

    return render_template_string(html, data=data, total=total, sent=sent, pending=pending)


# =========================
# FRONTEND
# =========================

@app.route("/")
def home():
    return send_file("template.html")


# =========================
# SCHEDULER
# =========================

schedule.every(10).minutes.do(process_emails)


def run_scheduler():

    while True:
        schedule.run_pending()
        time.sleep(60)


# =========================
# RUN APP
# =========================

if __name__ == "__main__":

    Thread(target=run_scheduler).start()


    app.run(port=5000)
