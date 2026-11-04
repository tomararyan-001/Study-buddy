import os
import traceback
from groq import Groq
from models.db import messages_col

client = Groq(api_key=os.getenv("GROQ_API_KEY"))
TEXT_MODEL = os.getenv("TEXT_MODEL", "llama-3.1-8b-instant")
VISION_MODEL = os.getenv("VISION_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")

def ask_stream_with_context(messages, user_id, subject, model=TEXT_MODEL, include_history=True):
    try:
        full_messages = [messages[0]] # Add the System prompt
        
        if include_history:
            # Fetch ONLY the last 2 messages (1 interaction) to save tokens for the free API
            past_msgs = list(messages_col.find({"user_id": user_id, "subject": subject}).sort("_id", -1).limit(2))
            past_msgs.reverse()
            for m in past_msgs:
                safe_content = m["content"]
                # Aggressively trim old chat history so it NEVER blows up the payload
                if isinstance(safe_content, str) and len(safe_content) > 800:
                    safe_content = safe_content[:800] + " ...[truncated by system]"
                full_messages.append({"role": m["role"], "content": safe_content})
                
        full_messages.extend(messages[1:]) # Add current user message
        
        # Connect to Groq API
        stream = client.chat.completions.create(model=model, messages=full_messages, max_tokens=1024, stream=True)
        full_response = ""
        
        for chunk in stream:
            content = chunk.choices[0].delta.content
            if content:
                full_response += content
                yield content
                
        # Only save to MongoDB chat memory if it was a standard chat/teach interaction
        if include_history:
            if len(messages) > 1 and isinstance(messages[-1]["content"], str):
                messages_col.insert_one({"user_id": user_id, "subject": subject, "role": "user", "content": messages[-1]["content"]})
            messages_col.insert_one({"user_id": user_id, "subject": subject, "role": "assistant", "content": full_response})
        
    except Exception as e:
        err = traceback.format_exc()
        yield f"\n\n**System Error:** API Connection failed. \n```\n{err}\n```"