PKG      := brother-p950nw-cups
VERSION  := 1.1.0
DEB      := $(PKG)_$(VERSION)_all.deb
STAGE    := build/$(PKG)

FILTER_DIR := /usr/lib/cups/filter
PPD_DIR    := /usr/share/ppd/brother-p950nw
DOC_DIR    := /usr/share/doc/$(PKG)

.PHONY: all deb test install uninstall clean

all: deb

test:
	python3 -I tests/test_filter.py

deb: $(DEB)

$(DEB): brother-p950nw Brother-PT-P950NW.ppd README.md debian/control
	rm -rf $(STAGE)
	install -D -m 0755 brother-p950nw         $(STAGE)$(FILTER_DIR)/brother-p950nw
	install -D -m 0644 Brother-PT-P950NW.ppd  $(STAGE)$(PPD_DIR)/Brother-PT-P950NW.ppd
	install -D -m 0644 README.md              $(STAGE)$(DOC_DIR)/README.md
	install -D -m 0644 debian/copyright       $(STAGE)$(DOC_DIR)/copyright
	install -D -m 0644 debian/control         $(STAGE)/DEBIAN/control
	sed -i 's/@VERSION@/$(VERSION)/' $(STAGE)/DEBIAN/control
	echo "Installed-Size: $$(du -sk $(STAGE) | cut -f1)" >> $(STAGE)/DEBIAN/control
	dpkg-deb --root-owner-group --build $(STAGE) $@

# Install without packaging (e.g. for a quick test on one machine)
install:
	install -D -m 0755 brother-p950nw        $(DESTDIR)$(FILTER_DIR)/brother-p950nw
	install -D -m 0644 Brother-PT-P950NW.ppd $(DESTDIR)$(PPD_DIR)/Brother-PT-P950NW.ppd

uninstall:
	rm -f $(DESTDIR)$(FILTER_DIR)/brother-p950nw
	rm -rf $(DESTDIR)$(PPD_DIR)

clean:
	rm -rf build $(PKG)_*.deb __pycache__ tests/__pycache__
