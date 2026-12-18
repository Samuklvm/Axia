CC ?= gcc
CFLAGS ?= -O3 -march=native -std=c99 -Wall -Wextra

all: build/kernel_axia_q16_v4.o build/kernel_axia_q16_v3.o build/kernel_axia_q16.o build/kernel_euc_fp32.o

build:
	mkdir -p build

build/kernel_axia_q16_v4.o: src/kernel_axia_q16_v4.c | build
	$(CC) $(CFLAGS) -c src/kernel_axia_q16_v4.c -o build/kernel_axia_q16_v4.o

build/kernel_axia_q16_v3.o: src/kernel_axia_q16.c | build
	$(CC) $(CFLAGS) -c src/kernel_axia_q16.c -o build/kernel_axia_q16_v3.o

build/kernel_axia_q16.o: src/kernel_axia_q16_v7_legacy.c | build
	$(CC) $(CFLAGS) -c src/kernel_axia_q16_v7_legacy.c -o build/kernel_axia_q16.o

build/kernel_euc_fp32.o: src/kernel_euc_fp32.c | build
	$(CC) $(CFLAGS) -c src/kernel_euc_fp32.c -o build/kernel_euc_fp32.o

clean:
	rm -rf build
