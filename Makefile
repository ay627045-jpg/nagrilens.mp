.PHONY: test pipeline eval demo

test:
	python -m unittest discover -s tests -v

pipeline:
	python scripts/run_pipeline.py

eval:
	python scripts/evaluate.py --seed-demo-feedback

demo:
	python scripts/run_demo.py
