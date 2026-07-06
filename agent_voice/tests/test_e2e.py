import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

# Setup paths
CONV_DIR = Path("/home/chinhan/.gemini/antigravity/brain/eb6aaafc-eaa3-43c3-be5c-a371d6a105bc")
CONV_DIR.mkdir(parents=True, exist_ok=True)
SCREENSHOT_PATH = CONV_DIR / "e2e_test_result.png"

def run_e2e_test():
    url = "http://127.0.0.1:8888"
    print(f"Starting E2E test targeting: {url}")
    
    with sync_playwright() as p:
        # Launch headless Chromium
        print("Launching browser...")
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        
        # Capture console logs and errors
        page.on("console", lambda msg: print(f"BROWSER CONSOLE: {msg.text}"))
        page.on("pageerror", lambda err: print(f"BROWSER ERROR: {err}"))
        
        # Navigate to the voice agent URL
        print(f"Navigating to {url}...")
        page.goto(url)
        page.wait_for_load_state("domcontentloaded")
        
        # 1. Verify Page Title
        title = page.title()
        print(f"Page title: '{title}'")
        assert "AI Voice Agent" in title, f"Title mismatch: {title}"
        
        # 2. Check Connection Status Pills (wait for them to load and check classes)
        print("Checking server status indicators...")
        page.wait_for_selector("#status-stt.online", timeout=15000)
        page.wait_for_selector("#status-llm.online", timeout=15000)
        page.wait_for_selector("#status-tts.online", timeout=15000)
        
        status_stt = page.locator("#status-stt").get_attribute("class")
        status_llm = page.locator("#status-llm").get_attribute("class")
        status_tts = page.locator("#status-tts").get_attribute("class")
        
        print(f"STT status class: '{status_stt}'")
        print(f"LLM status class: '{status_llm}'")
        print(f"TTS status class: '{status_tts}'")
        
        assert "online" in status_stt, "STT server offline"
        assert "online" in status_llm, "LLM (Ollama) offline"
        assert "online" in status_tts, "TTS (Kokoro) offline"
        print("✅ All connection checks passed!")
        
        # 3. Check Voices Dropdown
        print("Verifying voices dropdown list...")
        page.wait_for_selector("#voice-select option", state="attached")
        options = page.locator("#voice-select option").all_inner_texts()
        print(f"Available voices count: {len(options)}")
        print(f"First few voices: {options[:3]}")
        assert len(options) > 0, "No voices populated"
        
        # 4. Trigger Quick Question Click
        question = "Lời khuyên để có một ngày làm việc hiệu quả?"
        print(f"Clicking quick ask button for: '{question}'...")
        
        # Locate the button by text
        ask_btn = page.locator("button.quick-ask-btn:has-text('Lời khuyên ngày mới')")
        ask_btn.click()
        
        try:
            # 5. Wait for Response Generation
            print("Waiting for Ollama response (can take up to 90 seconds)...")
            # The welcome message is index 1, User prompt is index 2, Assistant reply is index 3
            assistant_bubble = page.locator(".chat-messages-container > .chat-message:nth-child(3) .msg-bubble p")
            page.wait_for_selector(".chat-messages-container > .chat-message:nth-child(3)", timeout=90000)
            
            # Wait for the background response to be appended (contains "Trợ lý:")
            page.wait_for_function(
                "el => el.innerText.includes('Trợ lý:')",
                arg=assistant_bubble.element_handle(),
                timeout=90000
            )
            
            # 6. Verify Chat Messages
            messages = page.locator(".chat-messages-container > .chat-message").all()
            print(f"Total messages in chat history: {len(messages)}")
            assert len(messages) >= 3, f"Expected at least 3 messages, got {len(messages)}"
            
            # Verify user message content
            user_msg = page.locator(".chat-messages-container > .chat-message:nth-child(2) .msg-bubble p").inner_text()
            print(f"User message: '{user_msg}'")
            assert "hiệu quả" in user_msg, f"Expected user question to contain 'hiệu quả', got: {user_msg}"
            
            # Verify assistant response content
            assistant_msg = assistant_bubble.inner_text()
            print(f"Assistant response: '{assistant_msg[:120]}...'")
            assert len(assistant_msg) > 10, "Assistant response is too short"
            print("✅ Message flows verified!")
            
            # 6b. Verify Filler Toggle Off Behavior
            print("Testing Filler Toggle OFF...")
            # Click the filler toggle checkbox to turn it off
            filler_checkbox = page.locator("#filler-toggle")
            assert filler_checkbox.is_checked(), "Filler toggle should be default checked"
            page.evaluate("document.getElementById('filler-toggle').checked = false; document.getElementById('filler-toggle').dispatchEvent(new Event('change'));")
            assert not filler_checkbox.is_checked(), "Filler toggle failed to uncheck"
            
            # Click another suggestion button
            question_2 = "Làm sao để cân bằng giữa cuộc sống và công việc?"
            print(f"Clicking quick ask button with filler OFF: '{question_2}'...")
            ask_btn_2 = page.locator("button.quick-ask-btn:has-text('Cân bằng cuộc sống')")
            ask_btn_2.click()
            
            # The new user message is index 4, new Assistant reply is index 5
            # We wait for the assistant reply bubble (5th child) to appear upon streaming start
            print("Waiting for direct assistant response bubble to appear...")
            page.wait_for_selector(".chat-messages-container > .chat-message:nth-child(5)", timeout=30000)
            assistant_bubble_2 = page.locator(".chat-messages-container > .chat-message:nth-child(5) .msg-bubble p")
            initial_text = assistant_bubble_2.inner_text()
            print(f"Assistant initial text (filler OFF): '{initial_text}'")
            # It should contain "Trợ lý:" and NOT contain "Đang xử lý"
            assert "Trợ lý:" in initial_text, f"Assistant bubble should start with Trợ lý: {initial_text}"
            assert "Đang xử lý" not in initial_text, f"Should not show placeholder when filler is OFF: {initial_text}"
            
            # Wait for the background response to complete (contains "Trợ lý:")
            print("Waiting for response to complete with filler OFF...")
            page.wait_for_function(
                "el => el.innerText.includes('Trợ lý:') && el.innerText.length > 20",
                arg=assistant_bubble_2.element_handle(),
                timeout=90000
            )
            final_text = assistant_bubble_2.inner_text()
            print(f"Assistant final text (filler OFF): '{final_text[:120]}...'")
            assert len(final_text) > 10, "Assistant response is too short"
            print("✅ Filler toggle OFF behavior verified successfully!")
            
            # Restore the toggle for subsequent tests
            page.evaluate("document.getElementById('filler-toggle').checked = true; document.getElementById('filler-toggle').dispatchEvent(new Event('change'));")
            
            # 7. Take Screenshot of E2E verification
            print(f"Saving screenshot to {SCREENSHOT_PATH}...")
            page.screenshot(path=str(SCREENSHOT_PATH), full_page=True)
            print("✅ Screenshot saved!")
            
        except Exception as e:
            print(f"Error during verification: {e}")
            try:
                page.screenshot(path=str(SCREENSHOT_PATH), full_page=True)
                print(f"Saved failure screenshot to {SCREENSHOT_PATH}")
            except:
                pass
            raise e
            
        finally:
            browser.close()
            
        print("E2E Test completed successfully!")
        return True

if __name__ == "__main__":
    try:
        success = run_e2e_test()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"❌ E2E Test Failed with error: {e}", file=sys.stderr)
        # Try to capture screenshot on failure if browser is still active
        try:
            import traceback
            traceback.print_exc()
        except:
            pass
        sys.exit(1)
