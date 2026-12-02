PYTHON ?= python3

.PHONY: test demo

test:
	$(PYTHON) -m unittest discover -s tests -v

demo:
	./qnx-buildfile-lens tests/fixtures/synthetic_example.build
