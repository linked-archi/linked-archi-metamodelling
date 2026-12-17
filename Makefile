# linked-archi-metamodelling
# `make check` validates the committed Agent Skill and runs the tests; there is no build step.

PY      ?= python3
SCRIPTS := skills/linked-archi-metamodel/scripts
PYPATH  := PYTHONPATH=$(SCRIPTS)
SKILLS_DIR ?= $(HOME)/.kiro/skills

.PHONY: help check test test-quiet skills doctor install-local uninstall-local \
        version bump release-notes release-check clean

help:
	@echo "check           validate the skill and run the tests"
	@echo "test            run the tests (verbose); the tests through Metamodel Studio run when"
	@echo "                la-studio is on PATH or LA_STUDIO names it"
	@echo "test-quiet      run the tests (summary only)"
	@echo "skills          validate SKILL.md frontmatter and links"
	@echo "doctor          show what la-metamodel runs with"
	@echo "install-local   symlink the skill directories into SKILLS_DIR ($(SKILLS_DIR))"
	@echo "uninstall-local remove those symlinks"
	@echo "version         print the manifest version"
	@echo "bump            set the version everywhere it is stated (TO=X.Y.Z)"
	@echo "release-notes   print the CHANGELOG section of the manifest's version"
	@echo "release-check   check that the tree is ready to be tagged as that version"
	@echo "clean           remove caches and work folders"

check: skills test-quiet

test:
	$(PYPATH) $(PY) -m unittest discover -s tests -t . -v

test-quiet:
	$(PYPATH) $(PY) -m unittest discover -s tests -t .

skills:
	$(PY) tests/validate_skills.py

doctor:
	$(PY) $(SCRIPTS)/la-metamodel doctor

# Installation links exactly what is committed. It never generates or copies runtime.
install-local:
	@mkdir -p "$(SKILLS_DIR)"
	@for s in skills/*/; do \
	  name=$$(basename "$$s"); target="$(SKILLS_DIR)/$$name"; \
	  if [ -d "$$target" ] && [ ! -L "$$target" ]; then \
	    echo "  REFUSED $$name: $$target is a real directory"; \
	    if [ "$(FORCE)" != "1" ]; then continue; fi; \
	    rm -rf "$$target"; \
	  fi; \
	  rm -f "$$target"; ln -s "$(CURDIR)/skills/$$name" "$$target"; \
	  echo "  linked $$name -> $$target"; \
	done

uninstall-local:
	@for s in skills/*/; do \
	  name=$$(basename "$$s"); \
	  if [ -L "$(SKILLS_DIR)/$$name" ]; then rm "$(SKILLS_DIR)/$$name"; echo "  unlinked $$name"; \
	  elif [ -d "$(SKILLS_DIR)/$$name" ]; then echo "  SKIPPED $$name: real directory"; fi; \
	done

VERSION ?= $(shell $(PY) -c "import re,pathlib;m=re.search(r'^version:\s*(\S+)',pathlib.Path('apm.yml').read_text(),re.M);print(m.group(1).strip(chr(34)+chr(39)))")

# Prints the version alone, for a caller that compares it with something: the release job
# refuses a tag that disagrees with it.
version:
	@echo "$(VERSION)"

# The version is stated beside apm.yml where it cannot be read from it: in each SKILL.md,
# the only version an installed skill carries; in each runtime package, whose command reports
# it; and in the README's install line. TO, not VERSION: VERSION reads the
# manifest, and a bump writes it.
bump:
	@test -n "$(TO)" || { echo "usage: make bump TO=X.Y.Z" >&2; exit 1; }
	@$(PY) tests/version_sync.py --set "$(TO)"
	@echo "  now write the CHANGELOG section for $(TO): release-notes needs it"

# The CHANGELOG section of VERSION, which the release job publishes as the release's notes.
release-notes:
	@notes=$$(awk -v v="$(VERSION)" \
	  '$$0 ~ "^## \\[" v "\\]" {found=1; next} \
	   found && (/^## \[/ || /^\[[^]]+\]: /) {exit} \
	   found {print}' CHANGELOG.md \
	  | sed -e '/./,$$!d' \
	  | awk 'NF{last=NR} {line[NR]=$$0} END{for(i=1;i<=last;i++) print line[i]}'); \
	if [ -z "$$(printf '%s' "$$notes" | tr -d '[:space:]')" ]; then \
	  echo "REFUSED: CHANGELOG.md has no section for $(VERSION)." >&2; \
	  echo "  Add '## [$(VERSION)] - YYYY-MM-DD' with what changed, then retry." >&2; \
	  exit 1; \
	fi; \
	printf '%s\n' "$$notes"

# What a maintainer runs before tagging. It tags nothing and pushes nothing.
release-check: check
	@printf '\n'
	@$(PY) tests/version_sync.py
	@if [ -n "$$(git status --porcelain)" ]; then \
	  echo "REFUSED: the working tree has changes. Commit them first:"; \
	  git status --short | sed 's/^/    /'; exit 1; \
	fi
	@echo "  working tree clean"
	@$(MAKE) --no-print-directory release-notes >/dev/null
	@echo "  release notes: $$($(MAKE) --no-print-directory release-notes | wc -l | tr -d ' ') lines from CHANGELOG.md"
	@printf 'Ready. Push the release commit to main and wait for CI, then tag it:\n'
	@printf '  git tag -a v$(VERSION) -m "v$(VERSION)"\n'
	@printf '  git push origin v$(VERSION)\n'
	@printf 'The release job checks the tag against apm.yml and publishes the notes.\n'

clean:
	@find . -name __pycache__ -type d -prune -exec rm -rf {} +
	@rm -rf .cache out dist
