/* X-H1 2.15 movie application, single-preset format selection.
 * Only a confirmed CINE choice on top of DCI 24 / 50 activates this mode.
 * No self-modifying code, host communication, I/O or persistent writes.
 * The original application owns the shutter, all buffers and file creation.
 */
.syntax unified
.arm
.arch armv7-a
.arch_extension idiv
.text
.balign 4
.global cine_selected
.type cine_selected,%function
cine_test:
    mrs ip,apsr
cine_selected:
    push {r0,r1}
    movw r1,#0xcf44
    movt r1,#0x010e
    ldr r0,[r1]
    movw r1,#0xf7d
    cmp r0,r1
    bne 1f
    movw r1,#0xb394
    movt r1,#0x020b
    ldrb r0,[r1]
    cmp r0,#1
    ldrbeq r0,[r1,#2]
    cmpeq r0,#1
    ldrbeq r0,[r1,#0x49]
    cmpeq r0,#2
    /* 2.15 value 6 is high-speed OFF. Reject all other values. */
    ldrbeq r0,[r1,#0x52]
    cmpeq r0,#6
    ldrbeq r0,[r1,#0x58]
    cmpeq r0,#1
1:
    pop {r0,r1}
    bx lr
.size cine_selected,.-cine_selected

/* The application commits a popup with MENU/OK (event 1). Preview and
 * cancel also notify the property system, with a different event. Keep
 * the original update and use only our new volatile status word. */
.section .movie_menu_confirm,"ax",%progbits
    b field_menu_confirm
.text
field_menu_confirm:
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
    cmp r1,#2
    cmpeq r2,#14
    /* Require our actual popup row, not any native shortcut sharing
     * the property number. Both menu views refer to the same row. */
    movweq r0,#0x92d4
    movteq r0,#0x012e
    ldreq r0,[r0]
    movweq r1,#0xce90
    movteq r1,#0x010e
    cmpeq r0,r1
    /* Confirming high speed (0x221) clears the indicator. A blocked
     * cinema popup cannot reactivate it while high speed is selected. */
    movweq r0,#0xb394
    movteq r0,#0x020b
    ldrbeq r0,[r0,#0x52]
    cmpeq r0,#6
    movweq r2,#0xf7d
    movne r2,#0
    movw r0,#0xcf44
    movt r0,#0x010e
    str r2,[r0]
2:
    msr APSR_nzcvq,r4
    pop {r0,r1,r2,r4}
    b resume_menu_confirm

/* Application statements with one output and no implicit flag changes. */
.macro begin_field name
    .section .movie_\name,"ax",%progbits
    b field_\name
    .text
field_\name:
    push {ip,lr}
    bl cine_test
.endm
.macro finish_field name
    msr APSR_nzcvq,ip
    pop {ip,lr}
    b resume_\name
.endm

/* Each function returns the base of one complete table. This also covers
 * the secondary sensor rows, without assuming the requested row index.
 */
.macro profile_table name, reg, stock, cinema
table_\name:
    push {r0,lr}
    bl cine_test
    movwne \reg,#(\stock & 65535)
    movtne \reg,#(\stock >> 16)
    movweq \reg,#(\cinema & 65535)
    movteq \reg,#(\cinema >> 16)
    msr APSR_nzcvq,ip
    pop {r0,pc}
.endm
profile_table readout, r3, 0x01bd7850, 0x030db280
profile_table sensor,  r3, 0x01bd7990, 0x030db3c0
profile_table sensor4, r4, 0x01bd7990, 0x030db3c0
profile_table active,  r3, 0x01bd7db8, 0x030db7e8
profile_table border,  r3, 0x01bd7ef8, 0x030db928
profile_table buffers, r3, 0x01bc2880, 0x030dba00
profile_table buffers5,r5, 0x01bc2880, 0x030dba00

.macro use_table name, profile
    .section .movie_\name,"ax",%progbits
    b field_\name
    .text
field_\name:
    push {ip,lr}
    bl table_\profile
    pop {ip,lr}
    b resume_\name
.endm
#include "table_users.inc"

/* Finish the normal table searches before considering the alternate row.
 * Its geometry, timing and sequence headers must agree for the whole clip.
 */
.macro timing_match reg
    movweq r0,#0x385c
    movteq r0,#0x01cf
    cmpeq \reg,r0
.endm
begin_field timing_row
    timing_match r5
    movweq r5,#0xbe00
    movteq r5,#0x030d
    ldrb r0,[r5,#1]
finish_field timing_row
begin_field timing_ptr
    timing_match r3
    movne r0,r3
    movweq r0,#0xbe00
    movteq r0,#0x030d
finish_field timing_ptr

/* Width and height are looked up by resolution. Only DCI uses row 34. */
begin_field width
    cmpeq r0,#34
    ldrne r0,[r3,r0,lsl #2]
    movweq r0,#3824
finish_field width
begin_field height
    cmpeq r0,#34
    ldrne r0,[r3,r0,lsl #2]
    movweq r0,#1600
finish_field height

/* The original function reads the camera alignment. Override its return
 * on the 4K scope slot only, preserving its normal epilogue. */
begin_field alignment
    moveq r0,#1
    msr APSR_nzcvq,ip
    pop {ip,lr}
    pop {fp,pc}

/* Native image origin, expressed as a line offset and byte offset. */
begin_field crop_line
    addne r2,r1,r2
    moveq r2,r1
finish_field crop_line
begin_field crop_byte
    addne r2,r2,#72
finish_field crop_byte

/* Numeric constants in the 2.15 movie pipeline, with the original case. */
.macro parameter name, reg, stock, cinema
    begin_field \name
    movwne \reg,#\stock
    movweq \reg,#\cinema
    finish_field \name
.endm
parameter crop_stride,    r2,7680,7648
parameter crop_height,    r2,2160,1600
parameter crop_rows,      r2,37,0
parameter crop_columns,   r1,36,0
parameter scale_border,   r3,67,0
parameter scale_width,    r3,3840,3824
parameter scale_height,   r3,2025,1600
parameter frame_period,   r0,24,60
parameter timecode,       r3,24,60
parameter reference_rows, r3,16,0
parameter sensor_left,    r3,460,1152
parameter sensor_width,   r3,5248,3824
parameter sensor_height,  r3,3016,1600
parameter buffer_align,   r2,2,1
parameter stream_align,   r3,2,1


/* Run the frame counter at the same rate as each tmcd sample. On
 * conventional 50p/59.94p paths the application normally pairs two
 * pictures per timecode number. The cinema slot counts every frame.
 * Convert the fractional second only at the movie recorder's own calls.
 * 60 counts -> 1000 ms, round up on save and down on restore. The shared
 * timecode library and all non-cinema callers retain the original logic.
 */
parameter tc_counter, r0,24,60
.section .movie_tc_save,"ax",%progbits
    bl cine_save
.section .movie_tc_resume,"ax",%progbits
    bl cine_resume
.section .movie_tc_resume_df,"ax",%progbits
    bl cine_resume
.text
cine_save:
    cmp r0,#60
    bne orig_save
    push {r0,lr}
    bl cine_selected
    pop {r0,lr}
    bne orig_save
    mov r2,#1000
    mul r1,r2,r1
    add r1,r1,#59
    udiv r0,r1,r0
    bx lr
cine_resume:
    cmp r0,#60
    bne orig_resume
    push {r0,lr}
    bl cine_selected
    pop {r0,lr}
    bne orig_resume
    ldrh r1,[r2,#6]
    mul r0,r1,r0
    mov r1,#1000
    udiv r0,r0,r1
    bx lr
