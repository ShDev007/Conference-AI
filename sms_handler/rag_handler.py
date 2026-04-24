import os
import psycopg2
import psycopg2.extras
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

openai_client = OpenAI(
    base_url="https://openai-phoenix-prod.openai.azure.com/openai/v1",
    api_key=os.getenv("AZURE_OPENAI_KEY")
)

def get_db():
    return psycopg2.connect(os.getenv("DATABASE_URL"))

def get_embedding(text):
    response = openai_client.embeddings.create(
        input=text,
        model=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT")
    )
    return response.data[0].embedding

def search_similar_chunks(question, session_id, top_k=5):
    db = get_db()
    try:
        embedding = get_embedding(question)
        cursor = db.cursor()
        cursor.execute("""
            SELECT chunk_text, speaker, start_time, sentiment
            FROM transcript_chunks
            WHERE session_id = %s
            ORDER BY embedding <=> %s::vector
            LIMIT %s
        """, (session_id, embedding, top_k))
        results = cursor.fetchall()
        cursor.close()
        return results
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()

def get_chat_history(participant_id, limit=6):
    db = get_db()
    try:
        cursor = db.cursor()
        cursor.execute("""
            SELECT role, content FROM conference_chat_history
            WHERE participant_id = %s
            ORDER BY created_at DESC
            LIMIT %s
        """, (participant_id, limit))
        rows = cursor.fetchall()
        cursor.close()
        return [{"role": r[0], "content": r[1]} for r in reversed(rows)]
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()

def save_chat_history(participant_id, role, content, session_id):
    db = get_db()
    try:
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO conference_chat_history 
            (participant_id, role, content, session_id)
            VALUES (%s, %s, %s, %s)
        """, (participant_id, role, content, session_id))
        db.commit()
        cursor.close()
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()

def ask_question(question, session_id, participant_id):
    # Search similar chunks
    chunks = search_similar_chunks(question, session_id)
    context = "\n\n".join([
        f"[{c[1]} at {c[2]}s]: {c[0]}" for c in chunks
    ])

    # Get conversation history
    history = get_chat_history(participant_id)

    # Build messages
    messages = [
        {
            "role": "system",
            "content": f"""You are a helpful conference assistant.
Answer questions based on the session transcript provided.
If the answer isn't in the transcript, say so honestly.
Keep answers concise and conversational.

Relevant transcript context:
{context}"""
        },
        *history,
        {"role": "user", "content": question}
    ]

    response = openai_client.chat.completions.create(
        model=os.getenv("AZURE_OPENAI_GPT_DEPLOYMENT"),
        messages=messages,
        max_tokens=300,
        temperature=0.7
    )

    answer = response.choices[0].message.content

    # Save to history
    save_chat_history(participant_id, "user", question, session_id)
    save_chat_history(participant_id, "assistant", answer, session_id)

    return answer