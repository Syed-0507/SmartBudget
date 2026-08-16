import sqlite3

def create_database():

    conn = sqlite3.connect("smartbudget.db")

    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS transactions(

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        type TEXT,

        category TEXT,

        description TEXT,

        amount REAL,

        date TEXT
    )
    """)

    conn.commit()

    conn.close()

    print("Database Created Successfully!")

create_database()