SHELL := /bin/bash

ROOT := $(CURDIR)
VIENEU_ROOT := $(ROOT)/VieNeu-TTS-main
CUSTOM_ROOT := $(ROOT)/vieneu-local-server
RUN_DIR := $(ROOT)/.run

HOST ?= 127.0.0.1
VIENEU_PORT ?= 7860
CUSTOM_PORT ?= 8787

VIENEU_URL := http://$(HOST):$(VIENEU_PORT)
CUSTOM_URL := http://$(HOST):$(CUSTOM_PORT)

.PHONY: help up up-custom up-vieneu up-all start-custom start-vieneu restart open open-all stop status logs test

help:
	@printf "\033[1;36mVieNeu Launcher\033[0m\n"
	@printf "  \033[1;32mmake up\033[0m        🧩 bật trang riêng/API\n"
	@printf "  \033[1;32mmake up-all\033[0m    🚀 bật UI gốc VieNeu và trang riêng\n"
	@printf "  \033[1;32mmake up-vieneu\033[0m 🦜 chỉ bật UI gốc VieNeu\n"
	@printf "  \033[1;32mmake restart\033[0m   🔄 tắt process được theo dõi rồi bật trang riêng\n"
	@printf "  \033[1;32mmake open\033[0m      🌐 mở trang riêng\n"
	@printf "  \033[1;32mmake open-all\033[0m  🌐 mở cả 2 link\n"
	@printf "  \033[1;32mmake status\033[0m  🔎 xem trạng thái server\n"
	@printf "  \033[1;32mmake logs\033[0m    📜 xem log\n"
	@printf "  \033[1;32mmake stop\033[0m    🛑 tắt process do Makefile khởi động\n"
	@printf "  \033[1;32mmake test\033[0m    🧪 chạy test trang riêng\n"

up: up-custom

up-custom: start-custom
	@printf "\n  ⏱️  Đang chờ trang riêng sẵn sàng...\n"
	@for i in {1..120}; do \
		if curl -fsS "$(CUSTOM_URL)/health" >/dev/null 2>&1; then \
			printf "\n\033[1;32m✅ Trang riêng đã sẵn sàng\033[0m\n"; \
			printf "\n\033[1;37m┌────────────────────────────────────────────────────────────┐\033[0m\n"; \
			printf "\033[1;37m│\033[0m 🧩 \033[1;32mTrang riêng của tui\033[0m \033[4;36m$(CUSTOM_URL)\033[0m      \033[1;37m│\033[0m\n"; \
			printf "\033[1;37m└────────────────────────────────────────────────────────────┘\033[0m\n\n"; \
			exit 0; \
		fi; \
		sleep 1; \
	done; \
	printf "\n\033[1;31m❌ Trang riêng chưa sẵn sàng sau thời gian chờ.\033[0m\n"; \
	printf "Xem log: 📜 $(RUN_DIR)/custom-wrapper.log\n"; \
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

up-all: start-vieneu start-custom
	@printf "\n  ⏱️  Đang chờ server sẵn sàng...\n"
	@for i in {1..120}; do \
		if curl -fsS "$(VIENEU_URL)" >/dev/null 2>&1 && curl -fsS "$(CUSTOM_URL)/health" >/dev/null 2>&1; then \
			printf "\n\033[1;32m✅ Server đã sẵn sàng\033[0m\n"; \
			printf "\n\033[1;37m┌────────────────────────────────────────────────────────────┐\033[0m\n"; \
			printf "\033[1;37m│\033[0m 🦜 \033[1;32mUI gốc VieNeu\033[0m     \033[4;36m$(VIENEU_URL)\033[0m      \033[1;37m│\033[0m\n"; \
			printf "\033[1;37m│\033[0m 🧩 \033[1;32mTrang riêng của tui\033[0m \033[4;36m$(CUSTOM_URL)\033[0m      \033[1;37m│\033[0m\n"; \
			printf "\033[1;37m└────────────────────────────────────────────────────────────┘\033[0m\n\n"; \
			exit 0; \
		fi; \
		sleep 1; \
	done; \
	printf "\n\033[1;31m❌ Server chưa sẵn sàng sau thời gian chờ.\033[0m\n"; \
	printf "Xem log:\n"; \
	printf "  📜 $(RUN_DIR)/vieneu-web.log\n"; \
	printf "  📜 $(RUN_DIR)/custom-wrapper.log\n"; \
	exit 1

restart: stop up-custom

open:
	@xdg-open "$(CUSTOM_URL)" >/dev/null 2>&1 || true
	@printf "🌐 Đã gửi lệnh mở browser:\n"
	@printf "  🧩 $(CUSTOM_URL)\n"

open-all:
	@xdg-open "$(VIENEU_URL)" >/dev/null 2>&1 || true
	@xdg-open "$(CUSTOM_URL)" >/dev/null 2>&1 || true
	@printf "🌐 Đã gửi lệnh mở browser:\n"
	@printf "  🦜 $(VIENEU_URL)\n"
	@printf "  🧩 $(CUSTOM_URL)\n"

start-custom:
	@mkdir -p "$(RUN_DIR)"
	@printf "\n\033[1;36m🧩 Đang khởi động trang riêng/API...\033[0m\n"
	@if ss -ltn "sport = :$(CUSTOM_PORT)" | grep -q LISTEN; then \
		printf "  ✅ Trang riêng/API: \033[1;32mđang chạy\033[0m\n"; \
	else \
		printf "  ⏳ Trang riêng/API: đang bật...\n"; \
		cd "$(VIENEU_ROOT)"; setsid "$(VIENEU_ROOT)/.venv/bin/python" ../vieneu-local-server/server.py --host "$(HOST)" --port "$(CUSTOM_PORT)" > "$(RUN_DIR)/custom-wrapper.log" 2>&1 < /dev/null & echo $$! > "$(RUN_DIR)/custom-wrapper.pid"; \
	fi

start-vieneu:
	@mkdir -p "$(RUN_DIR)"
	@printf "\n\033[1;36m🦜 Đang khởi động UI gốc VieNeu...\033[0m\n"
	@if ss -ltn "sport = :$(VIENEU_PORT)" | grep -q LISTEN; then \
		printf "  ✅ UI gốc VieNeu: \033[1;32mđang chạy\033[0m\n"; \
	else \
		printf "  ⏳ UI gốc VieNeu: đang bật...\n"; \
		cd "$(VIENEU_ROOT)"; setsid "$(VIENEU_ROOT)/.venv/bin/vieneu-web" > "$(RUN_DIR)/vieneu-web.log" 2>&1 < /dev/null & echo $$! > "$(RUN_DIR)/vieneu-web.pid"; \
	fi

status:
	@printf "\n\033[1;36m🔎 Trạng thái VieNeu workspace\033[0m\n"
	@if curl -fsS "$(VIENEU_URL)" >/dev/null 2>&1; then printf "  🦜 UI gốc VieNeu:     \033[1;32mOK\033[0m  $(VIENEU_URL)\n"; else printf "  🦜 UI gốc VieNeu:     \033[1;31mchưa phản hồi\033[0m\n"; fi
	@if curl -fsS "$(CUSTOM_URL)/health" >/dev/null 2>&1; then printf "  🧩 Trang riêng/API:   \033[1;32mOK\033[0m  $(CUSTOM_URL)\n"; else printf "  🧩 Trang riêng/API:   \033[1;31mchưa phản hồi\033[0m\n"; fi
	@printf "\nPort đang lắng nghe:\n"
	@ss -ltnp | grep -E ':($(VIENEU_PORT)|$(CUSTOM_PORT))' || true

stop:
	@printf "\n🛑 Đang tắt process do Makefile khởi động...\n"
	@if [ -f "$(RUN_DIR)/custom-wrapper.pid" ]; then \
		kill "$$(cat "$(RUN_DIR)/custom-wrapper.pid")" 2>/dev/null || true; \
		rm -f "$(RUN_DIR)/custom-wrapper.pid"; \
	fi
	@if [ -f "$(RUN_DIR)/vieneu-web.pid" ]; then \
		kill "$$(cat "$(RUN_DIR)/vieneu-web.pid")" 2>/dev/null || true; \
		rm -f "$(RUN_DIR)/vieneu-web.pid"; \
	fi
	@printf "✅ Đã gửi lệnh tắt cho process được theo dõi. Process bật thủ công thì cần tắt thủ công.\n"

logs:
	@mkdir -p "$(RUN_DIR)"
	@touch "$(RUN_DIR)/vieneu-web.log" "$(RUN_DIR)/custom-wrapper.log"
	@tail -f "$(RUN_DIR)/vieneu-web.log" "$(RUN_DIR)/custom-wrapper.log"

test:
	@cd "$(VIENEU_ROOT)" && uv run python -m unittest discover -s ../vieneu-local-server/tests
