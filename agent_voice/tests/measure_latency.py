import time
import requests
import json

def measure():
    print("=== LATENCY MEASUREMENT ===")
    
    # 1. Measure LLM Stream Latency
    url = "http://127.0.0.1:8888/api/respond/stream"
    payload = {
        "prompt": "Lời khuyên để có một ngày làm việc hiệu quả?",
        "history": []
    }
    
    start_time = time.time()
    ttft = None
    first_sentence = ""
    first_sentence_time = None
    full_text = ""
    
    print(f"Sending prompt to LLM: '{payload['prompt']}'...")
    response = requests.post(url, json=payload, stream=True)
    
    for chunk in response.iter_content(chunk_size=None):
        if not chunk:
            continue
        text = chunk.decode("utf-8")
        full_text += text
        
        current_time = time.time()
        if ttft is None:
            ttft = current_time - start_time
            print(f"-> Time to first token (TTFT): {ttft:.3f} seconds")
            
        # Detect sentence/phrase end matching app.js
        if not first_sentence_time:
            # Find the index of the first sentence-ending character (., ?, !, ;, \n)
            # or a phrase-ending character (,, :) only if there are >= 4 words before it.
            import re
            sentence_indices = [m.start() for m in re.finditer(r'[.?!;\n]', full_text)]
            phrase_indices = []
            for m in re.finditer(r'[,:]', full_text):
                idx = m.start()
                text_before = full_text[:idx]
                words = [w for w in text_before.strip().split() if w]
                if len(words) >= 4:
                    phrase_indices.append(idx)
                    
            earliest_idx = -1
            if sentence_indices and phrase_indices:
                earliest_idx = min(sentence_indices[0], phrase_indices[0])
            elif sentence_indices:
                earliest_idx = sentence_indices[0]
            elif phrase_indices:
                earliest_idx = phrase_indices[0]
                
            if earliest_idx != -1:
                first_sentence = full_text[:earliest_idx + 1]
                first_sentence_time = current_time - start_time
                print(f"-> First phrase/sentence detected: '{first_sentence.strip()}'")
                print(f"-> Time to first phrase/sentence: {first_sentence_time:.3f} seconds")
                
    total_llm_time = time.time() - start_time
    print(f"-> Total LLM generation time: {total_llm_time:.3f} seconds")
    print(f"Full LLM response: '{full_text.strip()}'")
    
    # 2. Measure TTS Latency for the first phrase
    tts_url = "http://127.0.0.1:8888/api/tts"
    # Clean the first sentence text and add a unique suffix to bypass cache
    clean_text = first_sentence.replace("##", "").replace("*", "").strip()
    import uuid
    unique_text = f"{clean_text} {uuid.uuid4().hex[:4]}."
    
    tts_payload = {
        "text": unique_text,
        "voice_id": "diem_trinh"  # Test with default Kokoro voice
    }
    
    print(f"\nSending first phrase to TTS (Kokoro/Proxy): '{tts_payload['text']}'...")
    tts_start = time.time()
    
    r = requests.post(tts_url, json=tts_payload)
    tts_duration = time.time() - tts_start
    if r.status_code == 200:
        data = r.json()
        print(f"-> TTS synthesis took: {tts_duration:.3f} seconds")
        print(f"-> TTS details: {json.dumps(data, indent=2, ensure_ascii=False)}")
    else:
        print(f"-> TTS synthesis failed: {r.status_code} - {r.text}")

if __name__ == "__main__":
    measure()
