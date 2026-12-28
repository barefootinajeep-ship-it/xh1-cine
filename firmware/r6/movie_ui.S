/* X-H1 2.15, native Movie Mode selector. Offline application only.
 * Volatile data at 0x10ecf40 (the original application loads zeros).
 *   +0   preview             0 stock, 1 scope
 *   +4   committed label     0 stock, 0xf7d scope
 *   +24  original template   local to the selector
 *   +28  saved template      restored on BACK
 *
 * The record path sees the original five resolution codes. ID 5
 * exists only in the UI. The active recording predicate additionally
 * checks all five movie settings at each camera application consumer.
 */
.syntax unified
.arm
.arch armv7-a
.text
.balign 4
.global select_movie
.macro state reg
    movw \reg,#0xcf40
    movt \reg,#0x010e
.endm
.macro site name
    .section .ui_\name,"ax",%progbits
    b \name
    .text
\name:
.endm
/* Only the Movie Mode selector owns ID 5. Other property requests
 * such as function-key assignments remain native. */
.macro selector_row out,tmp
    movw \out,#0x92d4
    movt \out,#0x012e
    ldr \out,[\out]
    movw \tmp,#0x1510
    movt \tmp,#0x00f7
    cmp \out,\tmp
    movwne \tmp,#0x2118
    movtne \tmp,#0x00f5
    cmpne \out,\tmp
    movwne \tmp,#0x89c8
    movtne \tmp,#0x00f4
    cmpne \out,\tmp
.endm

/* A format is passed through the existing full-profile setter. */
site select_movie
    push {r4,r5,r6,r7,r8,sb,sl,fp,lr}
    movw r3,#0x2f04
    movt r3,#0x015c
    cmp lr,r3
    movwne r3,#0x6eb0
    movtne r3,#0x015c
    cmpne lr,r3
    bne resume_select_movie
    selector_row r2,r3
    movwne r3,#0x46b8
    movtne r3,#0x00f7
    cmpne r2,r3
    bne resume_select_movie
    cmp r0,#0x4c0
    bne 1f
    state r2
    ldr r3,[r2,#4]
    movw ip,#0xf7d
    cmp r3,ip
    moveq r3,#1
    movne r3,#0
    str r3,[r2]
    /* BACK also rolls back the saved preference if the user crossed
     * the experimental row more than once. */
    ldr r3,[r2,#28]
    str r3,[r2,#24]
    b resume_select_movie
1:
    movw r3,#0x21b
    cmp r0,r3
    bne resume_select_movie
    state r2
    cmp r1,#5
    bne leaving
    /* Keep the existing preference across an unconfirmed visit. */
    ldr r3,[r2]
    cmp r3,#1
    beq choose
    push {r0,r1,lr}
    movw r0,#0x21a
    bl native_value
    state r2
    str r0,[r2,#24]
    pop {r0,r1,lr}
choose:
    mov r3,#1
    str r3,[r2]
    movw r0,#0x21a
    mov r1,#14
    b resume_select_movie
leaving:
    ldr r3,[r2]
    cmp r3,#1
    bne resume_select_movie
    mov r3,#0
    str r3,[r2]
    ldr r3,[r2,#24]
    cmp r3,#72
    bhs resume_select_movie
    push {r0,r1,lr}
    movw r0,#0x21a
    mov r1,r3
    bl native_set
    pop {r0,r1,lr}
    b resume_select_movie

/* Resolve the additional format number inside the Movie Mode selector. */
site display_resolution
    /* Only the two menu value readers may see row 5. All other
     * application queries get the normal resolution ID. */
    push {r2,ip}
    ldr r2,[fp]
    movw ip,#0xd838
    movt ip,#0x0157
    cmp r2,ip
    movwne ip,#0xb75c
    movtne ip,#0x0173
    cmpne r2,ip
    pop {r2,ip}
    bne stock_resolution
    state r3
    ldr r3,[r3]
    cmp r3,#1
    moveq r3,#5
    streq r3,[fp,#-0x28]
    beq lookup_done
stock_resolution:
    movw r3,#0xba8
    b resume_display_resolution

/* Apply availability rules only to this transient profile. */
.macro restrict name, permitted,original
site \name
    state r3
    ldr r3,[r3]
    cmp r3,#1
    bne 1f
    cmp r5,#\permitted
    moveq r4,#0
    movne r4,#2
    b available_done
1:
    cmp r5,#\original
    b resume_\name
.endm
restrict allowed_fps,1,13
restrict allowed_mbps,2,3

site captions
    ldr r0,[r3,r2]
    push {r1,ip}
    mrs ip,apsr
    movw r1,#0x21d
    cmp r5,r1
    cmpeq r4,#1
    bne 1f
    cmp r2,#4
    blo 1f
    cmp r2,#12
    bhi 1f
    state r1
    ldr r1,[r1]
    cmp r1,#1
    bne 1f
    cmp r2,#4
    moveq r0,#0
    movwne r0,#0xf7c
    cmp r2,#8
    movweq r0,#0x838
    movteq r0,#0xff00
1:
    msr APSR_nzcvq,ip
    pop {r1,ip}
    b resume_captions

site confirm
    stm ip!,{r0,r1,r2,r3}
    push {r0,r1,r2,r4}
    mrs r4,apsr
    cmp r0,#0x2c
    cmpeq r3,#0xf000
    bne 2f
    sub r1,r1,#0x218
    cmp r1,#1
    blo 2f
    cmp r1,#3
    bls 3f
    cmp r1,#5
    cmpne r1,#8
    cmpne r1,#9
    bne 2f
3:
    movw r0,#0x7208
    movt r0,#0x0137
    ldr r0,[r0]
    cmp r0,#1
    bne 2f
    /* Only OK in one of the three columns can confirm the custom row.
     * Any confirmed stock format or high speed choice clears it. */
    cmp r1,#3
    cmpeq r2,#5
    beq valid_pair
    cmp r1,#5
    cmpeq r2,#1
    beq valid_pair
    cmp r1,#8
    cmpeq r2,#2
    bne clear_mode
valid_pair:
    selector_row r0,r2
    bne clear_mode
    movw r0,#0xb3e6
    movt r0,#0x020b
    ldrb r0,[r0]
    cmp r0,#6
    bne clear_mode
    state r0
    ldr r2,[r0]
    cmp r2,#1
    bne clear_mode
    ldr r2,[r0,#24]
    str r2,[r0,#28]
    movw r2,#0xf7d
    b update_status
clear_mode:
    state r0
    mov r2,#0
    str r2,[r0]
    mov r1,#255
    str r1,[r0,#24]
    str r1,[r0,#28]
update_status:
    str r2,[r0,#4]
2:
    msr APSR_nzcvq,r4
    pop {r0,r1,r2,r4}
    b resume_confirm

/* The LCD combines its 4K filmstrip with a separate numeric rate.
 * Both numbers share the same dimensions and palette. */
site live_rate
    push {r1,r2,r3,r4,lr}
    mrs r4,apsr
    ldr r0,[r2,#8]
    movw r3,#0x2270
    movt r3,#0x58
    cmp r0,r3
    bne 1f
    movw r3,#0xba8
    movt r3,#0x130
    ldrb r3,[r3]
    cmp r3,#0x2c
    bne 1f
    bl cine_selected
    ldreq r0,[r2,#-64]
1:
    msr APSR_nzcvq,r4
    pop {r1,r2,r3,r4,lr}
    b resume_live_rate
