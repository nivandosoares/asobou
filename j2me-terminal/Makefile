JAVAC ?= javac
JAR ?= jar
SOURCES := $(shell find src -name '*.java')
RUNTIME := build/j2me-runtime.jar

.PHONY: all deb clean
all: $(RUNTIME)

$(RUNTIME): $(SOURCES) Makefile
	mkdir -p build
	rm -rf build/classes
	mkdir -p build/classes
	$(JAVAC) --release 17 -d build/classes $(SOURCES)
	$(JAR) --create --file $(RUNTIME).tmp --main-class phone.Host -C build/classes .
	mv $(RUNTIME).tmp $(RUNTIME)

deb:
	./packaging/build-deb

clean:
	rm -rf build
