# Poor Man's Tablet — atalhos para instalar, atualizar e empacotar.
SHELL := /bin/bash
PYTHON ?= python3

.PHONY: help setup install update check-update package test check uninstall purge clean

help:
	@echo "make setup          primeira instalação (passo root + instalação)"
	@echo "make install        só a instalação de usuário (reinstala o que está rodando)"
	@echo "make update         git pull --ff-only + reinstala (checkout)"
	@echo "make check-update   só diz quantos commits atrás você está"
	@echo "make package        gera dist/poor-mans-tablet-<tag>.tar.gz + .sha256"
	@echo "make test           roda a suíte"
	@echo "make check          compila os .py e valida a sintaxe dos scripts"
	@echo "make uninstall      remove (mantém a config)"
	@echo "make purge          remove tudo, inclusive a config"
	@echo "make clean          apaga dist/ e __pycache__"

setup:
	./scripts/setup.sh

install:
	./scripts/install.sh

update:
	./scripts/update.sh

check-update:
	./scripts/update.sh --check

package:
	./scripts/package.sh

test:
	$(PYTHON) -m unittest discover -s tests -t tests

check:
	$(PYTHON) -m compileall -q src scripts
	bash -n scripts/*.sh

uninstall:
	./scripts/uninstall.sh

purge:
	./scripts/uninstall.sh --purge

clean:
	rm -rf dist
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
