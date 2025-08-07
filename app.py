


# ---------------- Import Libraries ----------------
import os
import re
import numpy as np
import tensorflow as tf
import cv2
import sqlite3
from tensorflow.compat.v1 import ConfigProto, InteractiveSession
from tensorflow.keras.models import load_model
from flask import Flask, request, render_template, session, flash, redirect, url_for
from werkzeug.utils import secure_filename

# ---------------- GPU Memory Handling ----------------
config = ConfigProto()
config.gpu_options.per_process_gpu_memory_fraction = 0.5
config.gpu_options.allow_growth = True
session_tf = InteractiveSession(config=config)

# ---------------- Load Keras Model ----------------
MODEL_PATH = 'finger.h5'
model = load_model(MODEL_PATH)

# ---------------- Flask App Setup ----------------
app = Flask(__name__)
app.secret_key = '1a2b3c4d5e'

# ---------------- Database Initialization ----------------
DB_NAME = 'fingerprint.db'

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            email TEXT NOT NULL,
            password TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

# ---------------- Routes ----------------

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM accounts WHERE username = ? AND password = ?', (username, password))
        account = cursor.fetchone()
        conn.close()

        if account:
            session['loggedin'] = True
            session['username'] = account['username']
            return redirect(url_for('upload'))
        else:
            flash("Incorrect username/password!", "danger")
    return render_template('login.html', title="Login")

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        email = request.form['email']

        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM accounts WHERE username = ?', (username,))
        account = cursor.fetchone()

        if account:
            flash("Account already exists!", "danger")
        elif not re.match(r'[^@]+@[^@]+\.[^@]+', email):
            flash("Invalid email address!", "danger")
        elif not re.match(r'[A-Za-z0-9]+', username):
            flash("Username must contain only letters and numbers!", "danger")
        elif not username or not password or not email:
            flash("Please fill all fields!", "danger")
        else:
            cursor.execute('INSERT INTO accounts (username, email, password) VALUES (?, ?, ?)',
                           (username, email, password))
            conn.commit()
            conn.close()
            flash("Registration successful!", "success")
            return redirect(url_for('login'))
        conn.close()
    return render_template('register.html', title="Register")

@app.route('/forgot', methods=['GET', 'POST'])
def forgot():
    if request.method == 'POST':
        email = request.form['email']
        flash(f"If {email} is registered, a reset link will be sent.", "info")
    return render_template('forgot.html', title="Forgot Password")

@app.route('/upload')
def upload():
    if 'loggedin' in session:
        return render_template('upload.html')
    else:
        return redirect(url_for('login'))



@app.route('/predict', methods=['POST'])
def predict():
    if 'fingerprint' not in request.files:
        return "No file part in request", 400

    file = request.files['fingerprint']
    if file.filename == '':
        return "No selected file", 400

    filename = secure_filename(file.filename)
    upload_folder = os.path.join(os.path.dirname(__file__), 'uploads')
    os.makedirs(upload_folder, exist_ok=True)

    file_path = os.path.join(upload_folder, filename)
    file.save(file_path)

    # Predict
    image = cv2.imread(file_path)
    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    image_resized = cv2.resize(image, (100, 100))
    image_np = np.expand_dims(image_resized, axis=0)
    pred = model.predict(image_np)
    preds = np.argmax(pred)
    confidence = pred[0][preds] * 100

    label_map = {
        0: "Alteredeasy",
        1: "Alteredhard",
        2: "Alteredmedium",
        3: "Real"
    }

    label = label_map.get(preds, "Unknown")
    result = f"{label} with Accuracy {confidence:.2f}%"
    return render_template('result.html', result=result)


@app.route('/logout')
def logout():
    session.pop('loggedin', None)
    session.pop('username', None)
    return redirect(url_for('login'))

# ---------------- Run App ----------------
if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5001, debug=True)
