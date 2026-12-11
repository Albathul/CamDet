
# CAMDET PROGRAMMING

import cv2
import os
import time
import uuid

from datetime import datetime

from flask import Flask, render_template, request, redirect, session, Response
from ultralytics import YOLO
from werkzeug.utils import secure_filename
import pymysql
import os
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")

model = YOLO("yolov8s.pt")


# DATABASE CONNECTION

def db():
    return pymysql.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
        cursorclass=pymysql.cursors.DictCursor
    )


# CREATE SESSION FOLDER

def create_session_folder(user_mail):

    user_folder = secure_filename(user_mail)

    session_folder = (
        "sessions",
        user_folder,
        "session_" + datetime.now().strftime("%Y%m%d_%H%M%S")
        + "_" + uuid.uuid4().hex[:6]
    )

    folder_path = os.path.join(app.static_folder, *session_folder)

    os.makedirs(folder_path, exist_ok=True)

    relative_path = "/".join(session_folder)

    return folder_path, relative_path


# START DETECTION SESSION

def start_detection_session(user_mail):

    conn = db()
    cur = conn.cursor()

    try:

        cur.execute("""
            INSERT INTO detection_sessions
            (user_mail, start_time, status)
            VALUES (%s, %s, %s)
        """, (user_mail, datetime.now(), "Active"))

        session_id = cur.lastrowid

        conn.commit()

        return session_id

    except Exception as e:

        conn.rollback()
        print("Session creation error:", e)

        return None

    finally:

        cur.close()
        conn.close()


# END DETECTION SESSION

def end_detection_session(session_id):

    if session_id is None:
        return

    conn = db()
    cur = conn.cursor()

    try:

        cur.execute("""
            UPDATE detection_sessions
            SET end_time = %s,
                status = 'Completed'
            WHERE session_id = %s
        """, (datetime.now(), session_id))

        conn.commit()

        print("Detection session completed:", session_id)

    except Exception as e:

        conn.rollback()
        print("Session ending error:", e)

    finally:

        cur.close()
        conn.close()


# SAVE IMAGE AND SESSION DETAILS

def save_session_image(
    session_id,
    folder_path,
    relative_path,
    detected_frame,
    detections
):

    filename = "detection_" + datetime.now().strftime(
        "%H%M%S_%f"
    ) + ".jpg"

    image_path = os.path.join(folder_path, filename)

    # SAVE IMAGE

    saved = cv2.imwrite(image_path, detected_frame)

    if not saved:
        print("Image could not be saved")
        return False

    # DATABASE IMAGE PATH

    db_image_path = relative_path + "/" + filename

    conn = db()
    cur = conn.cursor()

    try:

        # SAVE EACH DETECTED OBJECT

        for detection in detections:

            cur.execute("""
                INSERT INTO session_detections
                (session_id, object_name, category,
                 confidence, image_path, detected_at)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (
                session_id,
                detection["object_name"],
                detection["category"],
                detection["confidence"],
                db_image_path,
                datetime.now()
            ))

        # UPDATE TOTAL DETECTIONS

        cur.execute("""
            UPDATE detection_sessions
            SET total_detections = total_detections + %s
            WHERE session_id = %s
        """, (len(detections), session_id))

        conn.commit()

        print("Session image saved:", db_image_path)

        return True

    except Exception as e:

        conn.rollback()

        print("Image database error:", e)

        # Remove image if database saving fails

        if os.path.exists(image_path):
            os.remove(image_path)

        return False

    finally:

        cur.close()
        conn.close()


# REGISTRATION ROUTE


# REGISTRATION ROUTE

@app.route("/reg", methods=['GET', 'POST'])
def register():

    msg = ""

    if request.method == 'POST':

        fname = request.form['fname']
        lname = request.form['lname']
        mail = request.form['mail'].strip().lower()
        password = request.form['pass']

        con = db()
        cur = con.cursor()

        try:
            # Check whether email already exists
            cur.execute(
                "SELECT mail FROM reg WHERE mail=%s",
                (mail,)
            )

            existing_user = cur.fetchone()

            if existing_user:
                msg = "Already registered! Please login."

            else:
                cur.execute("""
                    INSERT INTO reg(fname, lname, mail, password)
                    VALUES (%s, %s, %s, %s)
                """, (fname, lname, mail, password))

                con.commit()

                # Redirect to login after successful registration
                return redirect('/?registered=1')

        except pymysql.err.IntegrityError:
            con.rollback()
            msg = "Already registered! Please login."

        except Exception as e:
            con.rollback()
            print("Registration error:", e)
            msg = "Registration failed. Please try again."

        finally:
            cur.close()
            con.close()

    return render_template('reg.html', mes=msg)

# LOGIN ROUTE


@app.route("/", methods=['GET', 'POST'])
def log():

    msg = ""

    if request.args.get('registered') == '1':
        msg = "Registration successful! Please login."

    if request.method == 'POST':

        mail = request.form['mail'].strip().lower()
        password = request.form['pass']

        con = db()
        cur = con.cursor()

        cur.execute("SELECT * FROM reg WHERE mail=%s", (mail,))
        user = cur.fetchone()

        if user is None:
            cur.close()
            con.close()
            return redirect('/reg?msg=Please register first')

        elif user['password'] != password:
            msg = "Invalid mail or password"

        else:
            session.clear()
            session['mail'] = mail
            session['fname'] = user['fname']

            cur.close()
            con.close()

            return redirect('/dashboard')

        cur.close()
        con.close()

    return render_template('login.html', mes=msg)

# DASHBOARD ROUTE


@app.route("/dashboard")
def dashboard():

    if 'mail' not in session:
        return redirect('/')

    return render_template(
        'dashboard.html',
        name=session.get('fname', 'User')
    )



# LOGOUT ROUTE

@app.route("/logout")
def logout():

    session.clear()

    return redirect('/')


# CAMERA DETECTION

from datetime import datetime, timedelta



def cleanup_history(user_mail):

    con = None
    cursor = None

    try:
        con = db()
        cursor = con.cursor()

        cursor.execute("""
            SELECT retention_days
            FROM reg
            WHERE mail = %s
        """, (user_mail,))

        user = cursor.fetchone()

        if user:
            days = user['retention_days'] or 30
            cutoff_date = datetime.now() - timedelta(days=days)

            cursor.execute("""
                DELETE sd
                FROM session_detections sd
                JOIN detection_sessions ds
                    ON sd.session_id = ds.session_id
                WHERE ds.user_mail = %s
                AND sd.detected_at < %s
            """, (user_mail, cutoff_date))

            con.commit()
            print("History cleanup completed:", user_mail)

    except Exception as e:
        if con:
            con.rollback()
        print("History cleanup error:", e)

    finally:
        if cursor:
            cursor.close()
        if con:
            con.close()


    
def gen_frames(user_mail):

    camera = cv2.VideoCapture(0)

    last_image_save = 0
    session_id = None

    if not camera.isOpened():
        print("ERROR: Camera not opened")
        camera.release()
        return

    try:

        print("CAMERA STARTED")

        # CREATE SESSION
        session_id = start_detection_session(user_mail)

        print("SESSION ID:", session_id)

        if session_id is None:
            print("ERROR: Session creation failed")
            return

        # CREATE FOLDER
        folder_path, relative_path = create_session_folder(user_mail)

        print("FOLDER PATH:", folder_path)
        print("FOLDER EXISTS:", os.path.exists(folder_path))

        while True:

            success, frame = camera.read()

            if not success:
                print("ERROR: Frame not captured")
                break

            results = model.predict(
                source=frame,
                conf=0.25,
                iou=0.5,
                imgsz=640,
                verbose=False
            )

            detections = []

            for box in results[0].boxes:

                class_id = int(box.cls[0].item())
                confidence = float(box.conf[0].item())
                object_name = model.names[class_id]

                category = classify_object(object_name)

                detections.append({
                    "object_name": object_name,
                    "category": category,
                    "confidence": confidence
                })

            detected_frame = results[0].plot()

            current_time = time.time()

            print("DETECTED OBJECTS:", len(detections))

            # SAVE IMAGE EVERY 2 SECONDS
            if detections and current_time - last_image_save >= 2:

                print("ATTEMPTING IMAGE SAVE")

                saved = save_session_image(
                    session_id,
                    folder_path,
                    relative_path,
                    detected_frame,
                    detections
                )

                print("IMAGE SAVE RESULT:", saved)

                if saved:
                    last_image_save = current_time

            ret, buffer = cv2.imencode('.jpg', detected_frame)

            if not ret:
                continue

            yield (
                b'--frame\r\n'
                b'Content-Type: image/jpeg\r\n\r\n'
                + buffer.tobytes() + b'\r\n'
            )

    except Exception as e:

        print("CAMERA ERROR:", repr(e))

    finally:

        camera.release()

        end_detection_session(session_id)

        print("CAMERA RELEASED")

# VIDEO FEED ROUTE

@app.route('/video_feed')
def video_feed():

    if 'mail' not in session:

        return "Please login first", 401

    return Response(
        gen_frames(session['mail']),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )


# SAVE DETECTION TO EXISTING HISTORY TABLE

def save_detection(user_mail, object_name, category, confidence):

    conn = db()
    cur = conn.cursor()

    try:

        cur.execute("""
            INSERT INTO detection_history
            (user_mail, object_name, category, confidence)
            VALUES (%s, %s, %s, %s)
        """, (
            user_mail,
            object_name,
            category,
            confidence
        ))

        conn.commit()

        return True

    except Exception as e:

        conn.rollback()

        print("History database error:", e)

        return False

    finally:

        cur.close()
        conn.close()


# OBJECT CLASSIFICATION

living_objects = {
    'person', 'bird', 'cat', 'dog',
    'horse', 'sheep', 'cow', 'elephant',
    'bear', 'zebra', 'giraffe',
    'potted plant'
}


def classify_object(object_name):

    if object_name in living_objects:

        return "Living"

    else:

        return "Non-living"


# HISTORY PAGE

@app.route('/history')
def history():

    if 'mail' not in session:
        return redirect('/')
    cleanup_history(session['mail'])



    conn = db()
    cur = conn.cursor()

    try:
        # Get logged-in user's detection records
        cur.execute("""
            SELECT
                sd.session_id,
                sd.object_name,
                sd.category,
                sd.confidence,
                sd.image_path,
                sd.detected_at
            FROM session_detections sd
            JOIN detection_sessions ds
                ON sd.session_id = ds.session_id
            WHERE ds.user_mail = %s
            ORDER BY sd.detected_at DESC
        """, (session['mail'],))

        records = cur.fetchall()

    except Exception as e:
        print("History error:", e)
        records = []

    finally:
        cur.close()
        conn.close()

    return render_template(
        'history.html',
        records=records,
        name=session.get('fname')
    )



# ANALYTICS PAGE

@app.route('/analytics')
def analytics():

    if 'mail' not in session:

        return redirect('/')

    conn = db()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            COUNT(*) AS total,
            COUNT(DISTINCT object_name) AS unique_objects,
            SUM(CASE WHEN category = 'Living' THEN 1 ELSE 0 END) AS living,
            SUM(CASE WHEN category = 'Non-living' THEN 1 ELSE 0 END) AS nonliving
        FROM detection_history
        WHERE user_mail = %s
    """, (session['mail'],))

    data = cur.fetchone()

    cur.close()
    conn.close()

    total = data['total'] or 0
    unique_objects = data['unique_objects'] or 0
    living = data['living'] or 0
    nonliving = data['nonliving'] or 0

    if total > 0:

        living_percent = round((living / total) * 100, 1)

        nonliving_percent = round((nonliving / total) * 100, 1)

    else:

        living_percent = 0
        nonliving_percent = 0

    return render_template(
        'analytics.html',
        name=session['fname'],
        total=total,
        unique_objects=unique_objects,
        living=living,
        nonliving=nonliving,
        living_percent=living_percent,
        nonliving_percent=nonliving_percent
    )


# RUN APPLICATION

if __name__ == "__main__":

    app.run(debug=True, use_reloader=False)
