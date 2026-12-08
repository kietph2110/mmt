ifeq ($(OS),Windows_NT)
PYTHON ?= python
else
PYTHON ?= python3
endif

.PHONY: venv
venv:
	$(PYTHON) -m venv .venv
