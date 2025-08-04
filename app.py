from flask import Flask, render_template, request, redirect, url_for, session, send_file
import mysql.connector
import pandas as pd
from flask_bcrypt import Bcrypt
from datetime import date
import os

app = Flask(__name__)
app.secret_key = "your_secret_key"
bcrypt = Bcrypt(app)

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="Sanju@2004",
        database="bus_system"
    )

def create_users_table():
    db = get_db_connection()
    cursor = db.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users1 (
            id INT AUTO_INCREMENT PRIMARY KEY,
            email VARCHAR(255) UNIQUE NOT NULL,
            password VARCHAR(255) NOT NULL,
            role VARCHAR(50) NOT NULL
        )
    """)
    db.commit()
    cursor.close()
    db.close()

create_users_table()

@app.route('/')
def home():
    return redirect(url_for('signup1'))

@app.route('/signup1', methods=['GET', 'POST'])
def signup1():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        
        try:
            db = get_db_connection()
            cursor = db.cursor()
            cursor.execute("INSERT INTO users1 (email, password, role) VALUES (%s, %s, %s)", 
                           (email, hashed_password, role))
            db.commit()
            cursor.close()
            db.close()
            return redirect(url_for('login1'))
        except mysql.connector.IntegrityError:
            return "Error: Email already exists!"
    
    return render_template("signup.html")

@app.route('/login1', methods=['GET', 'POST'])
def login1():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        db = get_db_connection()
        cursor = db.cursor()
        cursor.execute("SELECT id, password, role FROM users1 WHERE email=%s", (email,))
        user = cursor.fetchone()
        cursor.close()
        db.close()

        if user and bcrypt.check_password_hash(user[1], password):
            session['user_id'] = user[0]
            session['role'] = user[2]
            return redirect(url_for('dashboard'))
        else:
            return "Invalid email or password!"
    return render_template("login.html")

@app.route('/dashboard')
def dashboard():
    filter_type = request.args.get('filter')
    search_query = request.args.get('search', '')
    db = get_db_connection()
    cursor = db.cursor(dictionary=True)
    today = date.today().strftime("%Y-%m-%d")
    
    query = "SELECT NumberPlate, Date, Time, Status FROM busrecords"
    conditions = []
    params = []

    if filter_type == 'departure':
        conditions.append("Status='Departure'")
        conditions.append("Date=%s")
        params.append(today)
    elif filter_type == 'arrival':
        conditions.append("Status='Arrival'")
        conditions.append("Date=%s")
        params.append(today)

    if search_query:
        conditions.append("NumberPlate LIKE %s")
        params.append(f"%{search_query}%")

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY Date DESC, Time DESC"

    cursor.execute(query, tuple(params))
    data = cursor.fetchall()
    cursor.close()
    db.close()
    
    return render_template('dashboard.html', data=data, search_query=search_query)

@app.route('/download_report')
def download_report():
    filter_type = request.args.get('filter', 'all')
    db = get_db_connection()
    cursor = db.cursor()
    today = date.today().strftime("%Y-%m-%d")

    query = "SELECT NumberPlate, Date, Time, Status FROM busrecords"
    conditions = []
    params = []

    if filter_type == 'departure':
        conditions.append("Status='Departure'")
        conditions.append("Date=%s")
        params.append(today)
    elif filter_type == 'arrival':
        conditions.append("Status='Arrival'")
        conditions.append("Date=%s")
        params.append(today)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    cursor.execute(query, tuple(params))
    data = cursor.fetchall()
    cursor.close()
    db.close()
    
    df = pd.DataFrame(data, columns=["NumberPlate", "Date", "Time", "Status"])
    file_path = "bus_report.xlsx"
    df.to_excel(file_path, index=False)
    
    return send_file(file_path, as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True)
