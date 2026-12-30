# BunOS — Userspace Microkernel & Systems Layer

Status: normative reference for `bun:os` (`lib/bun/os.bun`), `bun:sys`
(`lib/bun/sys.bun`), and `examples/bunos.bun`.

## 1. Honest scope

**BunOS is a deterministic userspace microkernel written in pure Bun**, not
a bare-metal x86 BIOS/UEFI bootloader. It proves that Bun's core language,
type checker, and native C backend (`bun build`) can host OS abstractions:
a bitmap page-frame allocator, an inode-based virtual filesystem, a
priority round-robin PCB scheduler, bounded IPC pipes, an interrupt vector
table, a POSIX-like shell, ELF64 header tooling, and USTAR TAR archives.

Zero new keywords were added, so every module works across all 118
human-language packs (`R7`) and compiles cleanly with `bun build`.

## 2. Running and compiling BunOS

```console
$ python3 -m bun examples/bunos.bun
$ python3 -m bun --engine c examples/bunos.bun
$ python3 -m bun build examples/bunos.bun -o bunos && ./bunos
```

## 3. `bun:os` API

| Subsystem | Functions |
|---|---|
| Physical memory | `mem_init`, `mem_alloc`, `mem_free`, `mem_stats` |
| Virtual filesystem | `vfs_init`, `vfs_mkdir`, `vfs_write`, `vfs_read`, `vfs_ls`, `vfs_rm`, `vfs_stat`, `vfs_chmod`, `vfs_exists` |
| Process scheduler | `sched_init`, `proc_spawn`, `proc_tick`, `proc_signal`, `proc_exit`, `proc_list` |
| IPC pipes | `pipe_new`, `pipe_write`, `pipe_read`, `pipe_close` |
| Interrupt table | `idt_new`, `idt_register`, `idt_raise` |
| Kernel & shell | `os_new`, `shell_exec` (`uname`, `pwd`, `cd`, `ls`, `mkdir`, `write`, `cat`, `rm`, `stat`, `chmod`, `ps`, `spawn`, `tick`, `kill`, `mem`, `env`, `export`, `echo`, `help`) |

## 4. `bun:sys` API

| Subsystem | Functions |
|---|---|
| Endianness | `u16_le`, `read_u16_le`, `u32_le`, `read_u32_le`, `u64_le`, `read_u64_le`, `u16_be`, `read_u16_be`, `u32_be`, `read_u32_be` |
| Buffers | `pad_bytes`, `ascii_bytes_fixed`, `read_cstr`, `bytes_eq` |
| Checksums | `checksum16`, `fletcher32`, `xor_fold` |
| ELF64 | `elf64_header`, `elf64_parse` |
| USTAR TAR | `tar_pack`, `tar_unpack` |
