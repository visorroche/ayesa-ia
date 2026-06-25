PYTHON ?= python

.PHONY: install test run-dn001 run-dn002 run-dn005 run-instrucoes lint clean

install:
	$(PYTHON) -m pip install -r requirements.txt

test:
	$(PYTHON) -m pytest tests/ -v

run-dn001:
	$(PYTHON) -m app.worker.main DN001

run-dn002:
	$(PYTHON) -m app.worker.main DN002

run-dn005:
	$(PYTHON) -m app.worker.main DN005

run-instrucoes:
	$(PYTHON) -m app.worker.main --instrucoes instrucoes.json

clean:
	rm -rf resultados/*.txt logs/*.log
