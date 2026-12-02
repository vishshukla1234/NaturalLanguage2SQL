import sqlite3

conn = sqlite3.connect("student.db")
cur = conn.cursor()
cur.execute("DROP TABLE IF EXISTS STUDENT")
cur.execute("""CREATE TABLE STUDENT(
    NAME VARCHAR(25), CLASS VARCHAR(25), SECTION VARCHAR(25), MARKS INT)""")
cur.executemany("INSERT INTO STUDENT VALUES (?,?,?,?)", [
    ("Krish", "Data Science", "A", 90),
    ("Vishal", "Software Engineer", "B", 100),
    ("Atul", "ML Engineer", "C", 50),
    ("Priyanshu", "Data Analyst", "B", 70),
    ("Rahul", "Software Engineer", "D", 60),
])
conn.commit()
conn.close()
print("student.db created")
