import sqlite3

#connect to sqlite
connection=sqlite3.connect("student.db")

# create a cursor obj to insert, delete, update or retreive record
cursor=connection.cursor()

# create the table
table_info="""
Create Table STUDENT(NAME VARCHAR(25),
CLASS VARCHAR(25), 
SECTION VARCHAR(25), MARKS INT);

"""

cursor.execute(table_info)

# insert more records
cursor.execute('''Insert Into STUDENT values('Krish', 'Data Science', 'A', 90)''')
cursor.execute('''Insert Into STUDENT values('Vishal', 'Software Engineer', 'B', 100)''')
cursor.execute('''Insert Into STUDENT values('Atul', 'ML Engineer', 'C', 50)''')
cursor.execute('''Insert Into STUDENT values('Priyanshu', 'Data Analyst', 'B', 70)''')
cursor.execute('''Insert Into STUDENT values('Rahul', 'Software Engineer', 'D', 60)''')

# display all the records
print("The inserted records are:")
data=cursor.execute('''Select * From STUDENT''')

for row in data:
    print(row)

# close the connection
connection.commit()
connection.close()