/* Freestanding PIE. No interpreter, initialized writable data or relocations.
 * Keep code and constants RX, zero-filled storage RW and the stack NX. */
ENTRY(_start)
PHDRS {
 text PT_LOAD FILEHDR PHDRS FLAGS(5);
 zero PT_LOAD FLAGS(6);
 stack PT_GNU_STACK FLAGS(6);
}
SECTIONS {
 . = SIZEOF_HEADERS;
 .text : { *(.text .text.*) *(.rodata .rodata.*) } :text
 .relocations : { *(.rela.* .rel.*) } :text
 .got : { *(.got .got.*) } :text
 ASSERT(SIZEOF(.got) <= 32, "unexpected GOT")
 .data : { *(.data .data.*) } :text
 ASSERT(SIZEOF(.relocations) == 0, "unexpected relocations")
 ASSERT(SIZEOF(.data) == 0, "unexpected data")
 . = ALIGN(4096);
 .bss (NOLOAD) : { *(.bss .bss.* COMMON) } :zero
 ASSERT(SIZEOF(.bss) <= 4096, "worker exceeds one writable page")
 /DISCARD/ : { *(.dynamic .dynsym .dynstr .hash .gnu.hash .comment .note.* .eh_frame*) }
}
