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


def login_user(username):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE username = %s", (username,))
            row = cur.fetchone()
            if row:
                return row[0]
            cur.execute(
                "INSERT INTO users (username) VALUES (%s) RETURNING id",
                (username,),
            )
            new_id = cur.fetchone()[0]
        conn.commit()
        return new_id
    finally:
        conn.close() 

def render_sidebar():
    with st.sidebar:
        st.header("👤 Профиль")
        
        if st.session_state.get("user_id"):
            # Пользователь вошел
            st.success(f"Привет, **{st.session_state.username}**! 👋")
            if st.button("Выйти", use_container_width=True):
                st.session_state.pop("user_id", None)
                st.session_state.pop("username", None)
                st.rerun()
        else:
            name = st.text_input("Введите ваше имя", placeholder="Например, Юлия")
            if st.button("Войти", use_container_width=True):
                if name.strip():
                    user_id = login_user(name.strip())
                    st.session_state.user_id = user_id
                    st.session_state.username = name.strip()
                    st.rerun()
                else:
                    st.warning("Пожалуйста, введите имя")


def main():
    st.title("📚 EnglishCard - Изучай английский с удовольствием!")

    if "user_id" not in st.session_state:
        st.session_state.user_id = None
    if "username" not in st.session_state:
        st.session_state.username = None

    init_database()
    

    render_sidebar()

    if st.session_state.user_id:
        st.success(f"✅ Добро пожаловать, **{st.session_state.username}**!")
        st.info("🎉 Вы успешно вошли в систему! На следующем шаге мы добавим вкладки с функционалом.")
    else:
        st.markdown("---")
        st.markdown(
            """
            ### 👋 Добро пожаловать в EnglishCard!

            Это приложение поможет вам выучить английские слова с помощью интерактивных карточек.

            **Что вас ждет:**
            - 📖 **Тренировка** — угадайте перевод слова, выбрав один из 4 вариантов
            - ➕ **Добавление слов** — создайте свой личный словарь
            - 🗑️ **Удаление слов** — управляйте своим словарем
            - 📊 **Статистика** — отслеживайте свой прогресс

            **Для начала работы** введите ваше имя в боковой панели слева и нажмите "Войти".
            """
        )


if __name__ == "__main__":
    main()



