// Android ARM32 uses the base procedure call standard (softfp).
// Preserve the caller's arguments and tail-call the Thumb or ARM target.
.syntax unified
.arm
.text
.p2align 2
.global cezanne_agps_dispatch
.type cezanne_agps_dispatch, %function
cezanne_agps_dispatch:
    .cfi_startproc
    push {r0-r4, lr}
    .cfi_def_cfa_offset 24
    .cfi_offset lr, -4
    bl cezanne_lookup_agps
    mov ip, r0
    pop {r0-r4, lr}
    .cfi_def_cfa_offset 0
    .cfi_restore lr
    bx ip
    .cfi_endproc
.size cezanne_agps_dispatch, .-cezanne_agps_dispatch
.hidden cezanne_lookup_agps
.section .note.GNU-stack,"",%progbits
