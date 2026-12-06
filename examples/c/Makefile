CC = clang
CFLAGS = --target=wasm32 -O2 -nostdlib \
	-Wl,--no-entry \
	-Wl,--export=run \
	-Wl,--allow-undefined

TARGET = main.wasm
SRCS = main.c

.PHONY: all clean

all: $(TARGET)

$(TARGET): $(SRCS) toio.h
	$(CC) $(CFLAGS) -o $@ $(SRCS)

clean:
	rm -f $(TARGET)
