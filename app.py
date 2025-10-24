import csv
import smtplib
from flask import Flask, render_template, request, redirect, flash, send_from_directory
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = "your_secret_key"
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['LOG_FOLDER'] = os.path.join('uploads', 'logs')
app.config['ATTACHMENT_FOLDER'] = os.path.join('uploads', 'attachments')

# Ensure folders exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['LOG_FOLDER'], exist_ok=True)
os.makedirs(app.config['ATTACHMENT_FOLDER'], exist_ok=True)


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        sender_email = request.form["sender_email"]
        sender_password = request.form["sender_password"]
        subject = request.form["subject"]
        message_body = request.form["message"]
        csv_file = request.files["csv_file"]
        attachment = request.files.get("attachment")

        if not csv_file or csv_file.filename == "":
            flash("Please upload a CSV file containing recipient emails.", "error")
            return redirect("/")

        # Save uploaded recipient CSV
        csv_path = os.path.join(app.config['UPLOAD_FOLDER'], csv_file.filename)
        csv_file.save(csv_path)

        # Read recipients
        recipients = []
        with open(csv_path, newline="") as file:
            reader = csv.reader(file)
            for row in reader:
                if row:
                    recipients.append(row[0].strip())

        # Handle optional attachment
        attachment_path = None
        if attachment and attachment.filename != "":
            attachment_path = os.path.join(app.config['ATTACHMENT_FOLDER'], attachment.filename)
            attachment.save(attachment_path)

        results = []
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_filename = f"mail_log_{timestamp}.csv"
        log_path = os.path.join(app.config['LOG_FOLDER'], log_filename)

        sent_count = 0

        try:
            with smtplib.SMTP("smtp.gmail.com", 587) as server:
                server.starttls()
                server.login(sender_email, sender_password)

                for recipient in recipients:
                    msg = MIMEMultipart()
                    msg["From"] = sender_email
                    msg["To"] = recipient
                    msg["Subject"] = subject
                    msg.attach(MIMEText(message_body, "plain"))

                    # Attach file if available
                    if attachment_path:
                        try:
                            with open(attachment_path, "rb") as attach_file:
                                part = MIMEBase("application", "octet-stream")
                                part.set_payload(attach_file.read())
                            encoders.encode_base64(part)
                            part.add_header(
                                "Content-Disposition",
                                f"attachment; filename={os.path.basename(attachment_path)}",
                            )
                            msg.attach(part)
                        except Exception as e:
                            results.append((recipient, f"❌ Attachment Error: {str(e)[:60]}"))
                            continue

                    try:
                        server.send_message(msg)
                        results.append((recipient, "✅ Sent"))
                        sent_count += 1
                    except Exception as e:
                        results.append((recipient, f"❌ Failed: {str(e)[:60]}"))

            # Write to log CSV
            with open(log_path, "w", newline="", encoding="utf-8") as logfile:
                writer = csv.writer(logfile)
                writer.writerow(["Recipient", "Status"])
                writer.writerows(results)

            flash(f"Emails sent: {sent_count}/{len(recipients)}. Log saved as {log_filename}", "success")
            return render_template("index.html", results=results, log_file=log_filename)

        except smtplib.SMTPAuthenticationError:
            flash("Authentication failed. Check your Gmail or app password.", "error")

    return render_template("index.html")


@app.route("/logs/view/<filename>")
def view_log(filename):
    file_path = os.path.join(app.config['LOG_FOLDER'], filename)
    if os.path.exists(file_path):
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        html_content = content.replace("\n", "<br>")
        return f"<h3>📄 Log File: {filename}</h3><p>{html_content}</p>"
    else:
        flash("Log file not found.", "error")
        return redirect("/")


@app.route("/logs/download/<filename>")
def download_log(filename):
    return send_from_directory(app.config['LOG_FOLDER'], filename, as_attachment=True)


if __name__ == "__main__":
    app.run(debug=True)
