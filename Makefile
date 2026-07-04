SHELL := /bin/bash

ROOT := $(CURDIR)
VIENEU_ROOT := $(ROOT)/VieNeu-TTS-main
CUSTOM_ROOT := $(ROOT)/vieneu-local-server
AGENT_ROOT := $(ROOT)/agent_voice
RUN_DIR := $(ROOT)/.run

HOST ?= 127.0.0.1
VIENEU_PORT ?= 7860
CUSTOM_PORT ?= 8787
AGENT_PORT ?= 8888

VIENEU_URL := http://$(HOST):$(VIENEU_PORT)
CUSTOM_URL := http://$(HOST):$(CUSTOM_PORT)
AGENT_URL := http://$(HOST):$(AGENT_PORT)

.PHONY: help up up-custom up-agent up-vieneu up-all start-custom start-agent start-vieneu restart open open-all stop status logs test

help:
	@printf "\033[1;36mVieNeu Workspace Launcher\033[0m\n"
	@printf "  \033[1;32mmake up\033[0m        🧩 bật trang riêng/API TTS\n"
	@printf "  \033[1;32mmake up-agent\033[0m  🎙️  bật Voice Agent (Grok-style)\n"
	@printf "  \033[1;32mmake up-all\033[0m    🚀 bật UI gốc, trang riêng và Voice Agent\n"
	@printf "  \033[1;32mmake restart\033[0m   🔄 tắt các process rồi bật trang riêng và Voice Agent\n"
	@printf "  \033[1;32mmake open\033[0m      🌐 mở Voice Agent trong browser\n"
	@printf "  \033[1;32mmake status\033[0m    🔎 xem trạng thái các server\n"
	@printf "  \033[1;32mmake logs\033[0m      📜 xem log tất cả các server\n"
	@printf "  \033[1;32mmake stop\033[0m      🛑 tắt tất cả process được bật bằng Makefile\n"

up: up-custom

up-custom: start-custom
	@printf "\n  ⏱️  Đang chờ trang riêng/API sẵn sàng...\n"
	@for i in {1..120}; do \
		if curl -fsS "$(CUSTOM_URL)/health" >/dev/null 2>&1; then \
			printf "\n\033[1;32m✅ Trang riêng đã sẵn sàng\033[0m\n"; \
			printf "  🧩 \033[4;36m$(CUSTOM_URL)\033[0m\n\n"; \
			exit 0; \
		fi; \
		sleep 1; \
	done; \
	printf "\n\033[1;31m❌ Trang riêng chưa sẵn sàng sau thời gian chờ.\033[0m\n"; \
	printf "Xem log: 📜 $(RUN_DIR)/custom-wrapper.log\n"; \
	exit 1

up-agent: start-agent
	@printf "\n  ⏱️  Đang chờ Voice Agent sẵn sàng...\n"
	@for i in {1..120}; do \
		if curl -fsS "$(AGENT_URL)/health" >/dev/null 2>&1; then \
			printf "\n\033[1;32m✅ Voice Agent đã sẵn sàng\033[0m\n"; \
			printf "\n\033[1;37m┌────────────────────────────────────────────────────────────┐\033[0m\n"; \
			printf "\033[1;37m│\033[0m 🎙️ \033[1;32mVoice Agent (Grok-style)\033[0m \033[4;36m$(AGENT_URL)\033[0m       \033[1;37m│\033[0m\n"; \
			printf "\033[1;37m└────────────────────────────────────────────────────────────┘\033[0m\n\n"; \
			exit 0; \
		fi; \
		sleep 1; \
	done; \
	printf "\n\033[1;31m❌ Voice Agent chưa sẵn sàng sau thời gian chờ.\033[0m\n"; \
	printf "Xem log: 📜 $(RUN_DIR)/agent-voice.log\n"; \
	exit 1

up-vieneu: start-vieneu
	@printf "\n  ⏱️  Đang chờ UI gốc VieNeu sẵn sàng...\n"
	@for i in {1..120}; do \
		if curl -fsS "$(VIENEU_URL)" >/dev/null 2>&1; then \
			printf "\n\033[1;32m✅ UI gốc VieNeu đã sẵn sàng\033[0m\n"; \
			printf "  🦜 \033[4;36m$(VIENEU_URL)\033[0m\n\n"; \
			exit 0; \
		fi; \
		sleep 1; \
	done; \
	printf "\n\033[1;31m❌ UI gốc VieNeu chưa sẵn sàng sau thời gian chờ.\033[0m\n"; \
	printf "Xem log: 📜 $(RUN_DIR)/vieneu-web.log\n"; \
	exit 1

up-all: start-vieneu start-custom start-agent
	@printf "\n  ⏱️  Đang chờ toàn bộ hệ thống sẵn sàng...\n"
	@for i in {1..120}; do \
		if curl -fsS "$(VIENEU_URL)" >/dev/null 2>&1 && curl -fsS "$(CUSTOM_URL)/health" >/dev/null 2>&1 && curl -fsS "$(AGENT_URL)/health" >/dev/null 2>&1; then \
			printf "\n\033[1;32m✅ Toàn bộ hệ thống đã sẵn sàng\033[0m\n"; \
			printf "\n\033[1;37m┌────────────────────────────────────────────────────────────┐\033[0m\n"; \
			printf "\033[1;37m│\033[0m 🦜 \033[1;32mUI gốc VieNeu\033[0m     \033[4;36m$(VIENEU_URL)\033[0m      \033[1;37m│\033[0m\n"; \
			printf "\033[1;37m│\033[0m 🧩 \033[1;32mTrang riêng/API\033[0m   \033[4;36m$(CUSTOM_URL)\033[0m      \033[1;37m│\033[0m\n"; \
			printf "\033[1;37m│\033[0m 🎙️ \033[1;32mVoice Agent\033[0m       \033[4;36m$(AGENT_URL)\033[0m       \033[1;37m│\033[0m\n"; \
			printf "\033[1;37m└────────────────────────────────────────────────────────────┘\033[0m\n\n"; \
			exit 0; \
		fi; \
		sleep 1; \
	done; \
	printf "\n\033[1;31m❌ Hệ thống chưa sẵn sàng hoàn toàn sau thời gian chờ.\033[0m\n"; \
	exit 1

restart: stop up-agent

open:
	@xdg-open "$(AGENT_URL)" >/dev/null 2>&1 || true
	@printf "🌐 Đã mở Voice Agent: $(AGENT_URL)\n"

open-all:
	@xdg-open "$(VIENEU_URL)" >/dev/null 2>&1 || true
	@xdg-open "$(CUSTOM_URL)" >/dev/null 2>&1 || true
	@xdg-open "$(AGENT_URL)" >/dev/null 2>&1 || true

start-custom:
	@mkdir -p "$(RUN_DIR)"
	@printf "\n\033[1;36m🧩 Đang khởi động trang riêng/API TTS...\033[0m\n"
	@if ss -ltn "sport = :$(CUSTOM_PORT)" | grep -q LISTEN; then \
		printf "  ✅ Trang riêng/API: \033[1;32mđang chạy\033[0m (port $(CUSTOM_PORT))\n"; \
	else \
		printf "  ⏳ Trang riêng/API: đang bật...\n"; \
		cd "$(VIENEU_ROOT)"; setsid uv run python ../vieneu-local-server/server.py --host "$(HOST)" --port "$(CUSTOM_PORT)" > "$(RUN_DIR)/custom-wrapper.log" 2>&1 < /dev/null & echo $$! > "$(RUN_DIR)/custom-wrapper.pid"; \
	fi

start-agent: start-custom
	@mkdir -p "$(RUN_DIR)"
	@printf "\n\033[1;36m🎙️ Đang khởi động Voice Agent...\033[0m\n"
	@if ss -ltn "sport = :$(AGENT_PORT)" | grep -q LISTEN; then \
		printf "  ✅ Voice Agent: \033[1;32mđang chạy\033[0m (port $(AGENT_PORT))\n"; \
	else \
		printf "  ⏳ Voice Agent: đang bật...\n"; \
		cd "$(VIENEU_ROOT)"; setsid uv run python ../agent_voice/server.py > "$(RUN_DIR)/agent-voice.log" 2>&1 < /dev/null & echo $$! > "$(RUN_DIR)/agent-voice.pid"; \
	fi

start-vieneu:
	@mkdir -p "$(RUN_DIR)"
	@printf "\n\033[1;36m🦜 Đang khởi động UI gốc VieNeu...\033[0m\n"
	@if ss -ltn "sport = :$(VIENEU_PORT)" | grep -q LISTEN; then \
		printf "  ✅ UI gốc VieNeu: \033[1;32mđang chạy\033[0m (port $(VIENEU_PORT))\n"; \
	else \
		printf "  ⏳ UI gốc VieNeu: đang bật...\n"; \
		cd "$(VIENEU_ROOT)"; setsid uv run vieneu-web > "$(RUN_DIR)/vieneu-web.log" 2>&1 < /dev/null & echo $$! > "$(RUN_DIR)/vieneu-web.pid"; \
	fi

status:
	@printf "\n\033[1;36m🔎 Trạng thái VieNeu & Voice Agent Workspace\033[0m\n"
	@if curl -fsS "$(VIENEU_URL)" >/dev/null 2>&1; then printf "  🦜 UI gốc VieNeu:     \033[1;32mOK\033[0m  $(VIENEU_URL)\n"; else printf "  🦜 UI gốc VieNeu:     \033[1;31mchưa phản hồi\033[0m\n"; fi
	@if curl -fsS "$(CUSTOM_URL)/health" >/dev/null 2>&1; then printf "  🧩 Trang riêng/API:   \033[1;32mOK\033[0m  $(CUSTOM_URL)\n"; else printf "  🧩 Trang riêng/API:   \033[1;31mchưa phản hồi\033[0m\n"; fi
	@if curl -fsS "$(AGENT_URL)/health" >/dev/null 2>&1; then printf "  🎙️  Voice Agent:       \033[1;32mOK\033[0m  $(AGENT_URL)\n"; else printf "  🎙️  Voice Agent:       \033[1;31mchưa phản hồi\033[0m\n"; fi
	@printf "\nPort đang lắng nghe:\n"
	@ss -ltnp | grep -E ':($(VIENEU_PORT)|$(CUSTOM_PORT)|$(AGENT_PORT))' || true

stop:
	@printf "\n🛑 Đang tắt các process được Makefile khởi động...\n"
	@if [ -f "$(RUN_DIR)/custom-wrapper.pid" ]; then \
		PID=$$(cat "$(RUN_DIR)/custom-wrapper.pid"); \
		kill "$$PID" 2>/dev/null || true; \
		for i in {1..30}; do kill -0 "$$PID" 2>/dev/null || break; sleep 0.5; done; \
		rm -f "$(RUN_DIR)/custom-wrapper.pid"; \
	fi
	@if [ -f "$(RUN_DIR)/vieneu-web.pid" ]; then \
		PID=$$(cat "$(RUN_DIR)/vieneu-web.pid"); \
		kill "$$PID" 2>/dev/null || true; \
		for i in {1..30}; do kill -0 "$$PID" 2>/dev/null || break; sleep 0.5; done; \
		rm -f "$(RUN_DIR)/vieneu-web.pid"; \
	fi
	@if [ -f "$(RUN_DIR)/agent-voice.pid" ]; then \
		PID=$$(cat "$(RUN_DIR)/agent-voice.pid"); \
		kill "$$PID" 2>/dev/null || true; \
		for i in {1..30}; do kill -0 "$$PID" 2>/dev/null || break; sleep 0.5; done; \
		rm -f "$(RUN_DIR)/agent-voice.pid"; \
	fi
	@# Wait for ports to be fully released
	@for port in $(CUSTOM_PORT) $(AGENT_PORT) $(VIENEU_PORT); do \
		for i in {1..30}; do \
			if ! ss -ltn "sport = :$$port" | grep -q LISTEN; then break; fi; \
			sleep 0.5; \
		done; \
	done
	@printf "✅ Đã tắt toàn bộ process.\n"

logs:
	@mkdir -p "$(RUN_DIR)"
	@touch "$(RUN_DIR)/custom-wrapper.log" "$(RUN_DIR)/agent-voice.log"
	@tail -f "$(RUN_DIR)/custom-wrapper.log" "$(RUN_DIR)/agent-voice.log"

test:
	@cd "$(VIENEU_ROOT)" && uv run python -m unittest discover -s ../vieneu-local-server/tests

test-e2e:
	@printf "\n🧪 Đang chạy E2E Test cho Voice Agent...\n"
	@uv run --with playwright python agent_voice/tests/test_e2e.py

