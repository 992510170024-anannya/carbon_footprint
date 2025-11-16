from flask import Flask, render_template, redirect, url_for, request, flash, session
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash


app = Flask(__name__)
app.secret_key = '616ab64d463fa990096553f9d0ba8d426331c16468a4a9d0e9283d9b91a3d2da'  # change to any random secure string

# ✅ MySQL connection setup
db = mysql.connector.connect(
    host="localhost",
    user="root",        # change if your MySQL username differs
    password="1234",        # add password if you have one
    database="carbon_tracker"
)
cursor = db.cursor()

@app.route('/')
def home():
    return render_template('homepage.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        business_name = request.form['business_name']
        email = request.form['email']
        password = request.form['password']

        # Hash password
        hashed_password = generate_password_hash(password)

        # Check if user already exists
        cursor.execute("SELECT * FROM users WHERE username = %s OR email = %s", (username, email))
        existing_user = cursor.fetchone()
        if existing_user:
            flash("Username or Email already exists")
            return redirect(url_for('register'))
        
        # Insert into DB
        cursor.execute(
            "INSERT INTO users (username, password_hash, business_name, email) VALUES (%s, %s, %s, %s)",
            (username, hashed_password, business_name, email)
        )
        db.commit()

        flash("Registration successful! Please log in.", "success")
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        cursor.execute("SELECT id, password_hash FROM users WHERE username=%s", (username,))
        user = cursor.fetchone()

        if user and check_password_hash(user[1], password):
            session['user_id'] = user[0]
            flash("Logged in successfully!", "success")
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid username or password", "error")

    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        flash("Please login first", "error")
        return redirect(url_for('login'))

    user_id = session['user_id']

    # Total emissions
    cursor.execute("""
        SELECT IFNULL(SUM(e.co2_emitted),0) 
        FROM activities a
        JOIN emissions e ON a.id = e.activity_id
        WHERE a.user_id=%s
    """, (user_id,))
    total_emissions = cursor.fetchone()[0]

    # Top activity
    cursor.execute("""
        SELECT a.activity_type, SUM(e.co2_emitted)
        FROM activities a
        JOIN emissions e ON a.id = e.activity_id
        WHERE a.user_id=%s
        GROUP BY a.activity_type
        ORDER BY SUM(e.co2_emitted) DESC
        LIMIT 1
    """, (user_id,))
    top_activity = cursor.fetchone()
    top_activity_name = top_activity[0] if top_activity else "N/A"
    top_activity_value = top_activity[1] if top_activity else 0

    # Most eco-friendly day
    cursor.execute("""
        SELECT a.date_logged, SUM(e.co2_emitted)
        FROM activities a
        JOIN emissions e ON a.id = e.activity_id
        WHERE a.user_id=%s
        GROUP BY a.date_logged
        ORDER BY SUM(e.co2_emitted) ASC
        LIMIT 1
    """, (user_id,))
    eco_day = cursor.fetchone()
    eco_day_date = eco_day[0] if eco_day else "N/A"
    eco_day_value = eco_day[1] if eco_day else 0

    # Monthly trend for chart
    cursor.execute("""
        SELECT YEAR(a.date_logged), MONTH(a.date_logged), SUM(e.co2_emitted)
        FROM activities a
        JOIN emissions e ON a.id = e.activity_id
        WHERE a.user_id=%s
        GROUP BY YEAR(a.date_logged), MONTH(a.date_logged)
        ORDER BY YEAR(a.date_logged), MONTH(a.date_logged)
    """, (user_id,))
    trends = cursor.fetchall()

    # Monthly goal (from users table)
    cursor.execute("SELECT target_co2 FROM users WHERE id=%s", (user_id,))
    monthly_goal_row = cursor.fetchone()
    monthly_goal = monthly_goal_row[0] if monthly_goal_row else 0

    percent_achieved = round((total_emissions / monthly_goal) * 100, 2) if monthly_goal > 0 else 0

    # Tips
    cursor.execute("SELECT activity_type, tip_text FROM tips")
    tips = cursor.fetchall()

    return render_template(
        'dashboard.html',
        total_emissions=total_emissions,
        top_activity_name=top_activity_name,
        top_activity_value=top_activity_value,
        eco_day_date=eco_day_date,
        eco_day_value=eco_day_value,
        trends=trends,
        monthly_goal=monthly_goal,
        percent_achieved=percent_achieved,
        tips=tips
    )

@app.route('/log_activity', methods=['GET', 'POST'])
def log_activity():
    if 'user_id' not in session:
        flash("Please login first", "error")
        return redirect(url_for('login'))

    # --- Tip Mapping ---
    activity_tips = {
        "driving": [
            "Consider carpooling or using public transport for shorter trips.",
            "Maintain your vehicle regularly to reduce fuel consumption."
        ],
        "electricity": [
            "Switch off lights when not in use.",
            "Use energy-efficient LED bulbs instead of incandescent ones."
        ],
        "cooking": [
            "Try using induction stoves—they’re more energy-efficient!",
            "Cook in bulk to save energy and reduce gas usage."
        ],
        "shopping": [
            "Carry reusable bags instead of plastic ones.",
            "Buy local products to reduce carbon from transport."
        ],
        "other": [
            "Track your daily habits and aim for small eco improvements!",
            "Educate friends about sustainability—every action counts!"
        ]
    }

    if request.method == 'POST':
        activity_type = request.form['activity_type']
        value = request.form['value']
        date_logged = request.form['date_logged']

        try:
            cursor = db.cursor()

            # Insert activity into DB
            cursor.execute(
                "INSERT INTO activities (user_id, activity_type, value, date_logged) VALUES (%s, %s, %s, %s)",
                (session['user_id'], activity_type, float(value), date_logged)
            )
            db.commit()

            # --- Keyword-based tip matching ---
            chosen_key = "other"
            for key in activity_tips:
                if key in activity_type.lower():
                    chosen_key = key
                    break

            import random
            random_tip = random.choice(activity_tips[chosen_key])

            # Flash combined success + eco-tip message
            flash(f"✅ Activity '{activity_type}' logged successfully! 🌿 Tip: {random_tip}", "success")

        except Exception as e:
            db.rollback()
            flash(f"Error logging activity: {str(e)}", "error")

    return render_template('log_activity.html')

@app.route('/logout')
def logout():
    session.clear()  # Clear all session data
    flash("You have been logged out.", "success")
    return redirect(url_for('login'))  # Redirect to login page

if __name__ == '__main__':
    app.run(debug=True)
