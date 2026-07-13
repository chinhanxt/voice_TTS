import requests
import sys

BASE_URL = "http://127.0.0.1:8888"

def test_kb_api():
    print("Testing GET /api/kb...")
    get_res = requests.get(f"{BASE_URL}/api/kb")
    if get_res.status_code != 200:
        print(f"❌ GET /api/kb returned status {get_res.status_code}")
        sys.exit(1)
        
    data = get_res.json()
    print("✅ GET /api/kb response:")
    print(f"Active Session ID: {data.get('active_session_id')}")
    print(f"Sessions count: {len(data.get('sessions', []))}")
    
    # Verify structure
    assert "sessions" in data, "Missing sessions in KB data"
    assert "active_session_id" in data, "Missing active_session_id in KB data"
    for s in data["sessions"]:
        assert "id" in s, "Session missing id"
        assert "name" in s, "Session missing name"
        assert "topic" in s, "Session missing topic"
        assert "guidelines" in s, "Session missing guidelines"
        assert "kb_items" in s, "Session missing kb_items"
        print(f"  - Session '{s['name']}' has {len(s['kb_items'])} FAQ items.")

    print("\nTesting POST /api/kb (updating active_session_id)...")
    original_active = data["active_session_id"]
    new_active = "ao_so_mi" if original_active == "loa_bluetooth" else "loa_bluetooth"
    
    data["active_session_id"] = new_active
    post_res = requests.post(f"{BASE_URL}/api/kb", json=data)
    if post_res.status_code != 200:
        print(f"❌ POST /api/kb returned status {post_res.status_code}")
        sys.exit(1)
        
    print(f"✅ POST response: {post_res.json()}")
    
    # Verify change stuck
    get_res2 = requests.get(f"{BASE_URL}/api/kb")
    data2 = get_res2.json()
    print(f"Verified new Active Session ID: {data2.get('active_session_id')}")
    assert data2["active_session_id"] == new_active, "Active Session ID update failed to persist!"
    
    # Restore original active session id
    data2["active_session_id"] = original_active
    requests.post(f"{BASE_URL}/api/kb", json=data2)
    print("✅ Restored original active session ID.")
    print("🎉 All API checks passed successfully!")

if __name__ == "__main__":
    test_kb_api()
