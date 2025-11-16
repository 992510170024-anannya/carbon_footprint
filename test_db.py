import mysql.connector

try:
    conn = mysql.connector.connect(
        host="localhost",
        user="root",
        password="1234",
        database="carbon_footprint"
    )
    if conn.is_connected():
        print("Connection successful............")
except mysql.connector.Error as e:
    print("Error:", e)
