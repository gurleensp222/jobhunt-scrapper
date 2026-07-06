python3 << 'PYEOF'
content = '''"""Send email summary from GitHub Actions."""
import smtplib
import os
import sys
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

SENDER = os.environ["GMAIL_SENDER"]
RECIPIENT = os.environ["GMAIL_RECIPIENT"]
APP_PASSWORD = os.environ["GMAIL_APP_PASSWORD"]

def send_summary(subject, body):
    msg = MIMEMultipart()
    msg["From"] = SENDER
    msg["To"] = RECIPIENT
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(SENDER, APP_PASSWORD)
        server.send_message(msg)
    print(f"Email sent to {RECIPIENT}")

if __name__ == "__main__":
    subject = sys.argv[1] if len(sys.argv) > 1 else "Job Hunt Update"

    if os.path.exists("run_summary.txt"):
        with open("run_summary.txt") as f:
            body = f.read()
    else:
        body = sys.stdin.read() or "No summary available."

    send_summary(subject, body)
'''

with open("send_email.py", "w") as f:
    f.write(content)

print(f"✅ send_email.py created ({len(content)} bytes)")
PYEOF