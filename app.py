from dotenv import load_dotenv
load_dotenv()

import streamlit as st
import os
import sqlite3
import google.generativeai as genai

# configure api key
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

# function to load google gemini model and provide query as response
def get_gemini_response(question,prompt):
    model=genai.GenerativeModel('gemini-3.5-flash-lite')
    #prompt->how the model should behave; question->my text/query in natural language
    response=model.generate_content([prompt[0],question])
    return response.text

# function to retreive query from sql db
def read_sql_query(sql, db):
    conn=sqlite3.connect(db)
    cur=conn.cursor()
    cur.execute(sql)
    rows=cur.fetchall()
    conn.commit()
    conn.close()
    for row in rows:
        print(row)
    return rows

# defining my prompt
prompt=[
    """
    You are an expert in converting english questions to SQL query!
    The SQL database has the name STUDENT and has the following coloumns - NAME, CLASS, 
    SECTION and MARKS \n\nFor example, \nExample 1 - How many entries of records are present?,
    the SQL command will be something like this SELECT COUNT(*) FROM STUDENT;
    \nExample 2 - Tell me all the students studying in Software Engineer class?,
    the SQL command will be something like this SELECT * FROM STUDENT 
    WHERE CLASS = "Software Engineer";
    also the sql code should not have ``` in beginning or end and sql word in the output.
    """
]

# Streamlit app
st.set_page_config(page_title="I can retreive any sql query")
st.header("Gemini App To Retireive SQL Data")

question=st.text_input("Input: ", key="input")
submit=st.button("Ask the question")

# if submit is clicked
if submit:
    response=get_gemini_response(question, prompt)
    print(response)
    response=read_sql_query(response,"student.db")
    st.subheader("The response is: ")
    for row in response:
        print(row)
        st.header(row)