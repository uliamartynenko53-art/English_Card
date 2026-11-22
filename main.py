"""EnglishCard — приложение для изучения английского языка."""

import os
import psycopg2
import streamlit as st
from dotenv import load_dotenv

load_dotenv()


st.set_page_config(
    page_title="EnglishCard - Изучение английского",
    page_icon="📚", 
    layout="wide"
)

SEED_WORDS = [
    ("красный", "red"), ("синий", "blue"), ("зелёный", "green"),
    ("кот", "cat"), ("собака", "dog"), ("книга", "book"),
    ("вода", "water"), ("хлеб", "bread"), ("друг", "friend"),
    ("город", "city"), ("небо", "sky"), ("солнце", "sun"),
]


def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        database=os.getenv("DB_NAME", "english_card"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "postgres"),
    )

def init_database():
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                created_at TIMESTAMP DEFAULT NOW()
                );    
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS common_words (
                    id SERIAL PRIMARY KEY,
                    russian_word VARCHAR(100) NOT NULL,
                    english_word VARCHAR(100) NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW()
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS user_words (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                    russian_word VARCHAR(100) NOT NULL,
                    english_word VARCHAR(100) NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW()
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS learning_stats (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
                    word_id INTEGER NOT NULL,
                    word_type VARCHAR(20) NOT NULL,
                    correct_answers INTEGER DEFAULT 0,
                    total_attempts INTEGER DEFAULT 0,
                    last_reviewed TIMESTAMP
                );
            """)
            cur.execute("SELECT COUNT(*) FROM common_words")
            if cur.fetchone()[0] == 0:
                 cur.executemany(
                      "INSERT INTO common_words (russian_word, english_word)  VALUES (%s, %s)",
                       SEED_WORDS,)
            conn.commit()
    finally:
            conn.close()        





def main():
    st.title("📚 EnglishCard - Изучай английский с удовольствием!")

    init_database()
    st.success("База данных подключена и таблицы созданы!")


if __name__ == "__main__":
    main()



