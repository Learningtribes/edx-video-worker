PACKAGES = video_worker

validate: test ## Run tests and quality checks

test: clean
	pytest -q $(PACKAGES)

clean:
	coverage erase || true

quality:
	echo "quality tools not pinned on py3-master yet"
