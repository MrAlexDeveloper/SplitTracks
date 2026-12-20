DOMAIN = splittracks
LOCALE_DIR = src/locale
POT_FILE = $(LOCALE_DIR)/$(DOMAIN).pot
LANGS = da zh_CN ar it de es ru vi

VERSION := $(strip $(shell cat VERSION 2>/dev/null || echo "1.0.0"))

# Reproducible Builds standard (SOURCE_DATE_EPOCH) with fallback to current UTC time
DATE_FMT = +%Y-%m-%d %H:%M:%S UTC
ifdef SOURCE_DATE_EPOCH
    BUILD_DATE ?= $(shell date -u -d "@$(SOURCE_DATE_EPOCH)" "$(DATE_FMT)" 2>/dev/null || date -u -r "$(SOURCE_DATE_EPOCH)" "$(DATE_FMT)" 2>/dev/null || date -u "$(DATE_FMT)")
else
    BUILD_DATE ?= $(shell date -u "$(DATE_FMT)")
endif

# System installation paths (override with PREFIX=/usr/local if needed)
PREFIX ?= /usr
APP_DIR ?= $(PREFIX)/share/$(DOMAIN)
BINDIR ?= $(PREFIX)/bin
DESKTOPDIR ?= $(PREFIX)/share/applications
LOCALEDIR_SYS ?= $(PREFIX)/share/locale

BUILD_MARKER = BUILD_DATE
PY_FILES = $(wildcard src/*.py)
DESKTOP_IN = src/$(DOMAIN).desktop.in
DESKTOP_OUT = src/$(DOMAIN).desktop

.PHONY: all build_date pot po mo desktop install uninstall deb clean

# Default target: write BUILD_DATE marker, extract strings, update .po, compile .mo, and build .desktop
all: build_date pot po mo desktop

# 0. Write plain-text build date marker file in project root
build_date:
	printf '%s\n' "$(BUILD_DATE)" > $(BUILD_MARKER)
	@echo "Updated $(BUILD_MARKER): $(BUILD_DATE)"

# 1. Extract translatable strings
pot: $(PY_FILES) $(DESKTOP_IN)
	@mkdir -p $(LOCALE_DIR)
	xgettext --language=Python --keyword=_ --from-code=UTF-8 \
		--package-name=$(DOMAIN) --package-version=$(VERSION) \
		--output=$(POT_FILE) $(PY_FILES)
	xgettext --language=Desktop --join-existing --from-code=UTF-8 \
		--output=$(POT_FILE) $(DESKTOP_IN)
	@echo "Updated template $(POT_FILE)"

# 2. Initialize or update .po files without losing existing translations
po: pot
	@for lang in $(LANGS); do \
		po_file="$(LOCALE_DIR)/$$lang/LC_MESSAGES/$(DOMAIN).po"; \
		mkdir -p "$$(dirname $$po_file)"; \
		if [ -f "$$po_file" ]; then \
			msgmerge --update --backup=none "$$po_file" $(POT_FILE); \
			msgattrib --no-obsolete -o "$$po_file" "$$po_file"; \
			echo "Updated $$po_file"; \
		else \
			msginit --no-translator --input=$(POT_FILE) --locale=$$lang.UTF-8 --output="$$po_file"; \
			echo "Created $$po_file"; \
		fi; \
	done

# 3. Compile .po files into binary .mo files
mo:
	@for lang in $(LANGS); do \
		po_file="$(LOCALE_DIR)/$$lang/LC_MESSAGES/$(DOMAIN).po"; \
		mo_file="$(LOCALE_DIR)/$$lang/LC_MESSAGES/$(DOMAIN).mo"; \
		if [ -f "$$po_file" ]; then \
			msgfmt "$$po_file" -o "$$mo_file"; \
			echo "Compiled $$mo_file"; \
		fi; \
	done

# 4. Merge translations back into the final .desktop file
desktop: mo $(DESKTOP_IN) VERSION
	@tmpdir=$$(mktemp -d); \
	echo "$(LANGS)" > "$$tmpdir/LINGUAS"; \
	for lang in $(LANGS); do \
		ln -s "$(CURDIR)/$(LOCALE_DIR)/$$lang/LC_MESSAGES/$(DOMAIN).po" "$$tmpdir/$$lang.po"; \
	done; \
	msgfmt --desktop --template=$(DESKTOP_IN) -d "$$tmpdir" -o $(DESKTOP_OUT).tmp; \
	rm -rf "$$tmpdir"
	sed -e 's|@BINDIR@|$(BINDIR)|g' $(DESKTOP_OUT).tmp > $(DESKTOP_OUT)
	rm -f $(DESKTOP_OUT).tmp
	@echo "Generated $(DESKTOP_OUT) (v$(VERSION))"

# 5. Install scripts, desktop file, markers, and compiled locales
install: all
	install -d $(DESTDIR)$(APP_DIR)
	install -d $(DESTDIR)$(BINDIR)
	install -Dm644 $(DESKTOP_OUT) $(DESTDIR)$(DESKTOPDIR)/$(notdir $(DESKTOP_OUT))
	install -Dm755 src/splittracks.py $(DESTDIR)$(APP_DIR)/splittracks.py
	@for mod in $(filter-out src/splittracks.py, $(PY_FILES)); do \
		install -Dm644 "$$mod" "$(DESTDIR)$(APP_DIR)/$$(basename $$mod)"; \
	done
	install -Dm644 VERSION $(DESTDIR)$(APP_DIR)/VERSION
	install -Dm644 $(BUILD_MARKER) $(DESTDIR)$(APP_DIR)/$(BUILD_MARKER)
	ln -sf $(APP_DIR)/splittracks.py $(DESTDIR)$(BINDIR)/$(DOMAIN)
	@for lang in $(LANGS); do \
		mo_file="$(LOCALE_DIR)/$$lang/LC_MESSAGES/$(DOMAIN).mo"; \
		if [ -f "$$mo_file" ]; then \
			install -v -Dm644 "$$mo_file" "$(DESTDIR)$(LOCALEDIR_SYS)/$$lang/LC_MESSAGES/$(DOMAIN).mo"; \
		fi; \
	done
	@echo "Installation complete."

# 6. Remove installed files from the system
uninstall:
	rm -f $(DESTDIR)$(BINDIR)/$(DOMAIN)
	rm -f $(DESTDIR)$(DESKTOPDIR)/$(notdir $(DESKTOP_OUT))
	@if [ -n "$(APP_DIR)" ] && [ "$(APP_DIR)" != "/" ]; then \
		rm -rf "$(DESTDIR)$(APP_DIR)"; \
	fi
	@for lang in $(LANGS); do \
		rm -f "$(DESTDIR)$(LOCALEDIR_SYS)/$$lang/LC_MESSAGES/$(DOMAIN).mo"; \
	done
	@echo "Uninstallation complete."

# 7. Build a Debian/Ubuntu/Mint .deb package
deb: all
	@pkg_dir="build_deb/$(DOMAIN)_$(VERSION)_all"; \
	rm -rf build_deb; \
	mkdir -p "$$pkg_dir/DEBIAN"; \
	$(MAKE) install DESTDIR="$(CURDIR)/$$pkg_dir" PREFIX=/usr; \
	printf '%s\n' \
		"Package: $(DOMAIN)" \
		"Version: $(VERSION)" \
		"Section: sound" \
		"Priority: optional" \
		"Architecture: all" \
		"Depends: python3, python3-gi, gir1.2-gtk-3.0, ffmpeg" \
		"Maintainer: MrAlexDeveloper <https://github.com>" \
		"Description: Split audio and video mixes into tagged MP3 tracks" \
		" A lightweight GTK3 / XFCE desktop utility for splitting long audio" \
		" and video mixes into individual MP3 tracks with ID3 tags." \
		> "$$pkg_dir/DEBIAN/control"; \
	dpkg-deb --build --root-owner-group "$$pkg_dir"; \
	mv "build_deb/$(DOMAIN)_$(VERSION)_all.deb" .; \
	rm -rf build_deb; \
	echo "Built $(DOMAIN)_$(VERSION)_all.deb"

# Clean generated build artifacts (keeps BUILD_DATE marker and .po files intact)
clean:
	rm -rf build_deb
	rm -f $(POT_FILE) $(DESKTOP_OUT) $(DESKTOP_OUT).tmp $(LOCALE_DIR)/*/LC_MESSAGES/*.mo $(DOMAIN)_*_all.deb
	@echo "Cleaned build artifacts."
