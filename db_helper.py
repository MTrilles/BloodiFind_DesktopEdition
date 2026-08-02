import mysql.connector

def get_db_connection():
    try:
        conn = mysql.connector.connect(
            host='localhost',
            user='root',
            password='kramallijem6',  # Make sure this matches your local DB
            database='bloodifind'
        )
        return conn
    except mysql.connector.Error as err:
        print(f"Error: {err}")
        return None