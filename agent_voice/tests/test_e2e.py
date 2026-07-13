import os
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

# Setup paths
CONV_DIR = Path("/home/chinhan/.gemini/antigravity/brain/fdadd4e3-0cb4-45ef-a3a3-307143caa774")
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
            
            # 6c. Verify Siri Voice Control toggle and state changes
            print("Testing Siri Voice Control toggle and state changes...")
            siri_checkbox = page.locator("#voice-control-toggle")
            assert not siri_checkbox.is_checked(), "Siri toggle should be default unchecked"
            
            # Enable Siri mode
            page.evaluate("document.getElementById('voice-control-toggle').checked = true; document.getElementById('voice-control-toggle').dispatchEvent(new Event('change'));")
            assert siri_checkbox.is_checked(), "Siri toggle failed to check"
            
            # Verify Siri status box and global floating bar become visible and active
            page.wait_for_selector("#siri-status-container", state="visible")
            page.wait_for_selector("#siri-global-bar", state="visible")
            siri_status_style = page.locator("#siri-status-container").get_attribute("style")
            assert "display: none" not in (siri_status_style or ""), "Siri status container should be visible"
            global_siri_style = page.locator("#siri-global-bar").get_attribute("style")
            assert "display: none" not in (global_siri_style or ""), "Global Siri floating bar should be visible"
            
            siri_text = page.locator("#siri-status-text").inner_text()
            global_siri_text = page.locator("#siri-global-status-text").inner_text()
            print(f"Siri status text: '{siri_text}', Global status text: '{global_siri_text}'")
            assert "Ok" in siri_text or "Hey" in siri_text, f"Unexpected Siri status text: {siri_text}"
            assert "Ok" in global_siri_text or "Hey" in global_siri_text, f"Unexpected Global Siri status text: {global_siri_text}"
            
            # Verify Vietnamese wake word spellings like "ô kê" / "ôkê"
            assert page.evaluate("checkWakeWord('ô kê chuyển sang tab hai')"), "Vietnamese ô kê wake word check failed"
            assert page.evaluate("checkWakeWord('ôkê chuyển sang tab hai')"), "Vietnamese ôkê wake word check failed"
            extracted_req = page.evaluate("extractRequest('ô kê chuyển sang tab hai')")
            assert extracted_req == "chuyển sang tab hai", f"Extracted request from ô kê was: {extracted_req}"
            print("✅ Vietnamese wake word spellings verified successfully!")
            
            # Verify tab switching matchAndExecuteCommand programmatically
            print("Testing tab-switching control commands via matchAndExecuteCommand...")
            result_tab_tiktok = page.evaluate("matchAndExecuteCommand('chuyển sang táp hai')")
            assert result_tab_tiktok is not None, "Tab 2 command execution returned null"
            assert result_tab_tiktok["command"] == "switch_tab_tiktok", f"Expected switch_tab_tiktok, got {result_tab_tiktok['command']}"
            
            # Verify tiktok tab button has active class
            tiktok_btn_active = page.locator(".tab-btn[data-tab='tiktok']").evaluate("el => el.classList.contains('active')")
            assert tiktok_btn_active, "TikTok tab button should be active"
            
            # Test "trang ba" keyword
            result_tab_kb = page.evaluate("matchAndExecuteCommand('mở trang ba')")
            assert result_tab_kb is not None, "Tab 3 command execution returned null"
            assert result_tab_kb["command"] == "switch_tab_kb", f"Expected switch_tab_kb, got {result_tab_kb['command']}"
            
            kb_btn_active = page.locator(".tab-btn[data-tab='kb']").evaluate("el => el.classList.contains('active')")
            assert kb_btn_active, "Knowledge Base tab button should be active"
            
            # Test "trang 1" keyword
            result_tab_agent = page.evaluate("matchAndExecuteCommand('quay lại trang 1')")
            assert result_tab_agent is not None, "Tab 1 command execution returned null"
            assert result_tab_agent["command"] == "switch_tab_agent", f"Expected switch_tab_agent, got {result_tab_agent['command']}"
            
            agent_btn_active = page.locator(".tab-btn[data-tab='agent']").evaluate("el => el.classList.contains('active')")
            assert agent_btn_active, "Agent tab button should be active"
            print("✅ Tab-switching control commands verified successfully!")
            
            # Test phonetic homophone normalization: "kết nối thịt toát chinhanxt"
            print("Testing phonetic homophone speech normalization...")
            result_homophone = page.evaluate("matchAndExecuteCommand('kết nối thịt toát chinhanxt')")
            assert result_homophone is not None, "Homophone command execution returned null"
            assert result_homophone["command"] == "tiktok_connect", f"Expected tiktok_connect, got {result_homophone['command']}"
            # Test default activation for toggles and Banned Keywords modal
            print("Testing default activation commands for toggles and modal...")
            
            # 1. Trả lời mọi cmt (không từ khóa) -> ON without 'bật' using 'comment' variations
            result_respond_all = page.evaluate("matchAndExecuteCommand('trả lời mọi comment')")
            assert result_respond_all is not None
            assert result_respond_all["command"] == "respond_all_on"
            expect(page.locator("#tiktok-respond-all")).to_be_checked(timeout=10000)
            
            # 2. Đọc thành tiếng mọi cmt (STT) -> ON without 'bật' using 'cmt' variations
            result_read_comments = page.evaluate("matchAndExecuteCommand('đọc thành tiếng mọi cmt')")
            assert result_read_comments is not None
            assert result_read_comments["command"] == "read_comments_on"
            expect(page.locator("#tiktok-read-comments")).to_be_checked(timeout=10000)
            
            # 3. Bật từ khóa cấm modal
            result_keywords_open = page.evaluate("matchAndExecuteCommand('bật từ khóa cấm')")
            assert result_keywords_open is not None
            assert result_keywords_open["command"] == "banned_keywords_open"
            modal_visible = page.locator("#keywords-modal").evaluate("el => el.classList.contains('active')")
            assert modal_visible, "Keywords modal should be active/visible"
            
            # 4. Tắt từ khóa cấm modal
            result_keywords_close = page.evaluate("matchAndExecuteCommand('tắt từ khóa cấm')")
            assert result_keywords_close is not None
            assert result_keywords_close["command"] == "banned_keywords_close"
            modal_hidden = page.locator("#keywords-modal").evaluate("el => !el.classList.contains('active')")
            assert modal_hidden, "Keywords modal should be closed/hidden"
            
            print("✅ Default activation commands and Banned Keywords modal verified successfully!")
            
            # Disable Siri mode
            page.evaluate("document.getElementById('voice-control-toggle').checked = false; document.getElementById('voice-control-toggle').dispatchEvent(new Event('change'));")
            assert not siri_checkbox.is_checked(), "Siri toggle failed to uncheck"
            
            # Verify Siri status box becomes hidden
            page.wait_for_selector("#siri-status-container", state="hidden")
            print("✅ Siri Voice Control toggle and display state verified successfully!")
            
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
