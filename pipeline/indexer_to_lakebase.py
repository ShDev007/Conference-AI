import os
import requests
import psycopg2
from openai import AzureOpenAI
from dotenv import load_dotenv
import time

import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

load_dotenv()

# Clients
from openai import OpenAI

openai_client = OpenAI(
    base_url="https://openai-phoenix-prod.openai.azure.com/openai/v1",
    api_key=os.getenv("AZURE_OPENAI_KEY")
)

db = psycopg2.connect(os.getenv("DATABASE_URL"))

def get_video_indexer_token():
    return os.getenv("VIDEO_INDEXER_ACCESS_TOKEN")

def get_video_insights(video_id, token):
    url = f"https://api.videoindexer.ai/{os.getenv('VIDEO_INDEXER_LOCATION')}/Accounts/{os.getenv('VIDEO_INDEXER_ACCOUNT_ID')}/Videos/{video_id}/Index"
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.get(url, headers=headers, verify=False)
    return response.json()

def extract_chunks(insights, session_id):
    chunks = []
    video = insights.get("videos", [{}])[0]
    insights_data = video.get("insights", {})
    transcript = insights_data.get("transcript", [])
    speakers = {s["id"]: s.get("name", f"Speaker {s['id']}") 
                for s in insights_data.get("speakers", [])}
    keywords = [k["text"] for k in insights_data.get("keywords", [])]

    for entry in transcript:
        text = entry.get("text", "").strip()
        if not text:
            continue
        instances = entry.get("instances", [{}])
        speaker_id = entry.get("speakerId")
        chunks.append({
            "session_id": session_id,
            "speaker": speakers.get(speaker_id, "Unknown"),
            "chunk_text": text,
            "keywords": keywords[:10],
            "sentiment": entry.get("sentiment", "neutral"),
            "start_time": time_to_seconds(instances[0].get("adjustedStart", "0:00:00")),
            "end_time": time_to_seconds(instances[0].get("adjustedEnd", "0:00:00")),
        })
    return chunks

def get_embedding(text):
    response = openai_client.embeddings.create(
        input=text,
        model=os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT")
    )
    return response.data[0].embedding

def save_chunk(chunk):
    embedding = get_embedding(chunk["chunk_text"])
    cursor = db.cursor()
    cursor.execute("""
        INSERT INTO transcript_chunks 
        (session_id, speaker, chunk_text, keywords, sentiment, start_time, end_time, embedding)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, (
        chunk["session_id"],
        chunk["speaker"],
        chunk["chunk_text"],
        chunk["keywords"],
        chunk["sentiment"],
        chunk["start_time"],
        chunk["end_time"],
        embedding
    ))
    db.commit()
    cursor.close()

def process_video(video_id, session_id):
    print(f"🎬 Processing video {video_id}...")
    token = get_video_indexer_token()
    insights = get_video_insights(video_id, token)
    import json
    print(json.dumps(insights, indent=2))
    chunks = extract_chunks(insights, session_id)
    print(f"📝 Found {len(chunks)} transcript chunks")
    for i, chunk in enumerate(chunks):
        save_chunk(chunk)
        print(f"✅ Saved chunk {i+1}/{len(chunks)}: {chunk['speaker']} — {chunk['chunk_text'][:50]}...")
        time.sleep(0.1)  # avoid rate limiting
    print("🎉 Done! All chunks saved to Lakebase.")

def time_to_seconds(time_str):
    """Convert '0:00:01.08' format to seconds as float"""
    try:
        parts = str(time_str).split(":")
        if len(parts) == 3:
            hours, minutes, seconds = parts
            return float(hours) * 3600 + float(minutes) * 60 + float(seconds)
        elif len(parts) == 2:
            minutes, seconds = parts
            return float(minutes) * 60 + float(seconds)
        return float(time_str)
    except:
        return 0.0

if __name__ == "__main__":
    VIDEO_ID = input("Enter Video Indexer Video ID: ")
    SESSION_ID = input("Enter Session Name (e.g. keynote-april-2026): ")
    process_video(VIDEO_ID, SESSION_ID)