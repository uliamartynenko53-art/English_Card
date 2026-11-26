"""EnglishCard — приложение для изучения английского языка."""

import os
import random
import pandas as pd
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

FILLER_WORDS = ["apple", "window", "tree", "money", "dream", "river", "music", "cloud"]

# ============================================================

# РАБОТА С БАЗОЙ ДАННЫХ

# ============================================================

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

def get_user_words(user_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, russian_word, english_word, 'common' AS word_type
                FROM common_words
                UNION ALL
                SELECT id, russian_word, english_word, 'personal' AS word_type
                FROM user_words
                WHERE user_id = %s
                ORDER BY russian_word
            """, (user_id,))
            rows = cur.fetchall()
        return [
            {"id": r[0], "russian_word": r[1], "english_word": r[2], "word_type": r[3]}
            for r in rows
        ]
    finally:
        conn.close()


def add_personal_word(user_id, russian_word, english_word):
    if not russian_word or not english_word:
        return False
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id FROM user_words
                WHERE user_id = %s
                  AND (LOWER(russian_word) = LOWER(%s) OR LOWER(english_word) = LOWER(%s))
            """, (user_id, russian_word, english_word))
            if cur.fetchone():
                return False
            cur.execute(
                "INSERT INTO user_words (user_id, russian_word, english_word) VALUES (%s, %s, %s)",
                (user_id, russian_word, english_word),
            )
        conn.commit()
        return True
    finally:
        conn.close()

def delete_personal_word(user_id, word_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM user_words WHERE id = %s AND user_id = %s",
                (word_id, user_id),
            )
            deleted = cur.rowcount > 0
        conn.commit()
        return deleted
    finally:
        conn.close()

def update_stats(user_id, word_id, word_type, is_correct):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, correct_answers FROM learning_stats "
                "WHERE user_id = %s AND word_id = %s AND word_type = %s",
                (user_id, word_id, word_type)
            )
            row = cur.fetchone()
            if row:
                stat_id, correct = row
                new_correct = correct + (1 if is_correct else 0)
                cur.execute("""
                    UPDATE learning_stats
                    SET correct_answers = %s,
                        total_attempts = total_attempts + 1,
                        last_reviewed = NOW()
                    WHERE id = %s
                """, (new_correct, stat_id))
            else:
                cur.execute("""
                    INSERT INTO learning_stats
                        (user_id, word_id, word_type, correct_answers, total_attempts, last_reviewed)
                    VALUES (%s, %s, %s, %s, 1, NOW())
                """, (user_id, word_id, word_type, 1 if is_correct else 0))
        conn.commit()
    finally:
        conn.close()

def get_statistics(user_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*), COALESCE(SUM(total_attempts), 0), COALESCE(SUM(correct_answers), 0) 
                FROM learning_stats
                WHERE user_id = %s
            """, (user_id,))

            words_count, attempts, correct = cur.fetchone()

            cur.execute("""
                SELECT COALESCE(cw.russian_word, uw.russian_word),
                       COALESCE(cw.english_word, uw.english_word),
                       ls.total_attempts, ls.correct_answers, ls.last_reviewed
                FROM learning_stats ls
                LEFT JOIN common_words cw ON ls.word_type = 'common' AND ls.word_id = cw.id
                LEFT JOIN user_words uw ON ls.word_type = 'personal' AND ls.word_id = uw.id
                WHERE ls.user_id = %s
                ORDER BY ls.last_reviewed DESC
            """, (user_id,))
            rows = cur.fetchall()



        percent = round(correct / attempts * 100) if attempts else 0
        history = pd.DataFrame(
            rows,
            columns=["Слово", "Перевод", "Попытки", "Правильные", "Последний раз"]
        ) 
        return {
            "words_count": words_count,
            "attempts": attempts,
            "correct": correct,
            "percent": percent,
            "history": history,
        }

    finally:
        conn.close()

# ============================================================

# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ

# ============================================================


def generate_options(correct_word, all_words):
    others = [
        w["english_word"] for w in all_words
        if w["english_word"] != correct_word["english_word"]
    ]

    
    wrong = random.sample(others, min(3, len(others)))
    
    
    while len(wrong) < 3:
        filler = random.choice(FILLER_WORDS)
        if filler not in wrong:
            wrong.append(filler)
    
    
    options = wrong + [correct_word["english_word"]]
    random.shuffle(options)
    return options


# ============================================================

# ИНТЕРФЕЙС ПРИЛОЖЕНИЯ

# ============================================================


def render_sidebar():
    with st.sidebar:
        st.header("👤 Профиль")
        
        if st.session_state.get("user_id"):
            st.success(f"Привет, **{st.session_state.username}**! 👋")
            if st.button("Выйти", use_container_width=True):
               for key in ["user_id", "username", "current_word", "options", "answered", "selected", "options_key", "delete_candidate"]:
                st.session_state.pop(key, None)
                    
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


def render_study_tab(words):
    st.subheader("📖 Тренировка")
    
    if len(words) < 4:
        st.warning(
            "Недостаточно слов для тренировки (нужно минимум 4). "
            "Добавьте свои слова во вкладке '➕ Добавить слово'."
        )
        return
    
    state = st.session_state
    
    
    current_key = (
        (state.current_word["id"], state.current_word["word_type"])
        if state.get("current_word") else None
    )
    
    if current_key not in {(w["id"], w["word_type"]) for w in words}:
        state.current_word = random.choice(words)
        current_key = (state.current_word["id"], state.current_word["word_type"])
    
    
    if state.get("options_key") != current_key:
        state.options = generate_options(state.current_word, words)
        state.options_key = current_key
        state.answered = False
        state.selected = None
    
    word = state.current_word
    st.markdown(f"### Как переводится слово: **{word['russian_word']}** ?")
    
    
    def answer(option, is_correct):
        state.selected = option
        state.answered = True
        update_stats(state.user_id, word["id"], word["word_type"], is_correct)
    
    
    cols = st.columns(2)
    for i, option in enumerate(state.options):
        with cols[i % 2]:
            st.button(
                option,
                key=f"opt_{i}",
                use_container_width=True,
                disabled=state.answered,
                on_click=answer,
                args=(option, option == word["english_word"]),
            )
    
    
    if state.answered:
        if state.selected == word["english_word"]:
            st.success(f"✅ Правильно! {word['russian_word']} — {word['english_word']}")
        else:
            st.error(
                f"❌ Неправильно. Попробуй еще раз! "
                f"Правильный ответ: **{word['english_word']}**"
            )
        
        if st.button("🔄 Следующее слово", type="primary", use_container_width=True):
            state.current_word = random.choice(words)
            state.answered = False
            state.selected = None
            state.options_key = None
            st.rerun()

def render_add_word_tab():
    st.subheader("➕ Добавить новое слово")
    
    
    with st.form("add_word_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            russian = st.text_input("Слово на русском", placeholder="Например, яблоко")
        with col2:
            english = st.text_input("Перевод на английский", placeholder="Например, apple")
        submitted = st.form_submit_button("Добавить слово", use_container_width=True)
    
    if submitted:
        if russian.strip() and english.strip():
            if add_personal_word(st.session_state.user_id, russian.strip(), english.strip()):
                st.success(f"✅ Слово «{russian.strip()} — {english.strip()}» добавлено!")
                
                
                words = get_user_words(st.session_state.user_id)
                personal_count = sum(1 for w in words if w["word_type"] == "personal")
                st.info(f"📚 Всего ваших личных слов: **{personal_count}**")
            else:
                st.warning("⚠️ Такое слово уже есть в вашем словаре.")
        else:
            st.error("Заполните оба поля!")


def render_delete_word_tab(words):
    st.subheader("🗑️ Удалить слово")
    
    
    personal = [w for w in words if w["word_type"] == "personal"]
    
    if not personal:
        st.info("У вас пока нет личных слов для удаления. Добавьте их на вкладке '➕ Добавить слово'.")
        return
    
    state = st.session_state
    
   
    selected = st.selectbox(
        "Выберите слово для удаления",
        options=personal,
        format_func=lambda w: f"{w['russian_word']} — {w['english_word']}",
        index=None,
        placeholder="Выберите слово...",
    )
    
    if st.button("🗑️ Удалить", disabled=selected is None, use_container_width=True):
        state.delete_candidate = selected
    
    
    if state.get("delete_candidate"):
        word = state.delete_candidate
        
        if (word["id"], word["word_type"]) in {(w["id"], w["word_type"]) for w in personal}:
            st.warning(f"Точно удалить «**{word['russian_word']} — {word['english_word']}**»?")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Да, удалить", type="primary", use_container_width=True):
                    if delete_personal_word(state.user_id, word["id"]):
                        st.success("✅ Слово удалено!")
                    else:
                        st.error("Не удалось удалить слово.")
                    state.delete_candidate = None
                    st.rerun()
            with col2:
                if st.button("Отмена", use_container_width=True):
                    state.delete_candidate = None
                    st.rerun()

def render_statistics_tab(user_id):
    st.subheader("📊 Ваша статистика")
    
    stats = get_statistics(user_id)
    
    col1, col2, col3 = st.columns(3)
    col1.metric("Слов в изучении", stats["words_count"])
    col2.metric("Всего попыток", stats["attempts"])
    col3.metric("Правильных ответов", f"{stats['percent']} %")
    
    if stats["attempts"]:
        st.markdown("#### История последних попыток")
        st.dataframe(stats["history"], use_container_width=True)
    else:
        st.info("Пока нет ни одной попытки. Начните изучать слова на вкладке '📖 Изучение'!")

def render_schema():
    
    with st.expander("🗄️ Схема базы данных"):
        st.markdown("Приложение использует **4 таблицы** в PostgreSQL:")
        st.code("""
users
  id          SERIAL PRIMARY KEY
  username    VARCHAR(50) UNIQUE NOT NULL
  created_at  TIMESTAMP DEFAULT NOW()

common_words
  id           SERIAL PRIMARY KEY
  russian_word VARCHAR(100) NOT NULL
  english_word VARCHAR(100) NOT NULL
  created_at   TIMESTAMP DEFAULT NOW()

user_words
  id           SERIAL PRIMARY KEY
  user_id      INTEGER REFERENCES users(id) ON DELETE CASCADE
  russian_word VARCHAR(100) NOT NULL
  english_word VARCHAR(100) NOT NULL
  created_at   TIMESTAMP DEFAULT NOW()

learning_stats
  id              SERIAL PRIMARY KEY
  user_id         INTEGER REFERENCES users(id) ON DELETE CASCADE
  word_id         INTEGER NOT NULL
  word_type       VARCHAR(20) NOT NULL
  correct_answers INTEGER DEFAULT 0
  total_attempts  INTEGER DEFAULT 0
  last_reviewed   TIMESTAMP
""", language="text")
        
        st.markdown("**Связи между таблицами:**")
        st.markdown("""
        - `user_words.user_id` → `users.id` (при удалении пользователя удаляются его слова)
        - `learning_stats.user_id` → `users.id`
        - Поле `word_type` в `learning_stats` указывает, к какой таблице относится слово (`common` или `personal`)
        """)

# ============================================================

# ГЛАВНАЯ ФУНКЦИЯ

# ============================================================



def main():
    st.title("📚 EnglishCard - Изучай английский с удовольствием!")

    for key in ["user_id", "username", "current_word", "options", 
                "options_key", "selected"]:
        if key not in st.session_state:
            st.session_state[key] = None
    if "answered" not in st.session_state:
        st.session_state.answered = False

    init_database()
    

    render_sidebar()

    if st.session_state.user_id:
        st.success(f"✅ Добро пожаловать, **{st.session_state.username}**!")
        
        
        words = get_user_words(st.session_state.user_id)
        
        
        tab1, tab2, tab3, tab4, tab5 = st.tabs([
            "📖 Изучение",
            "➕ Добавить слово",
            "🗑️ Удалить слово",
            "📊 Статистика",
            "🗄️ Схема БД", 
        ])
        
        with tab1:
            render_study_tab(words)
        
        with tab2:
            render_add_word_tab()

        with tab3:
            render_delete_word_tab(words)

        with tab4:
            render_statistics_tab(st.session_state.user_id)

        with tab5:
            render_schema()
            
            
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



