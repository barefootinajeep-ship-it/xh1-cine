/* X-H1 2.15 application only. Register scheduling experiment for the virtual camera.
 * Shadow all 71 shutter/line timing entries. Only the confirmed 4K scope row
 * differs. Preserve the original table, CPSR flags, LR and all live registers.
 */
.syntax unified
.arm
.arch armv7-a
.text
.balign 4
.global timing_r3

/* Each original MOVW / MOVT pair sets one dead destination. The stack
 * contains that register and the incoming LR. Swap in the continuation
 * before selecting the table, then return with LR and SP restored. */
.macro timing reg
timing_\reg:
    ldr \reg,[sp,#4]
    str lr,[sp,#4]
    str \reg,[sp]
    mrs \reg,apsr
    bl cine_selected
    movwne lr,#0xe608
    movtne lr,#0x01c2
    movweq lr,#0x27c0
    movteq lr,#0x01d0
    msr APSR_nzcvq,\reg
    mov \reg,lr
    ldr lr,[sp],#4
    pop {pc}
.endm
timing r3
timing r2
timing r4
timing ip

/* This is the native sensor program builder, after it copies the
 * addresses and the first eight values, before submitting any commands.
 * r0 indexes the selected register sequence in words. Do not touch the
 * shared source or any of the gain, exposure, PLL or calibration commands.
 */
.section .sensor_window,"ax",%progbits
    b sensor_window
.text
sensor_window:
    str r1,[r3,#0x5c4]
    push {r1,r2,ip,lr}
    mrs ip,apsr
    bl cine_selected
    cmpeq r0,#1728
    bne 1f
    ldr r1,[r3,#0x5a8]
    cmp r1,#10
    ldreq r1,[r3,#0x5b0]
    cmpeq r1,#11
    ldreq r1,[r3,#0x5b8]
    cmpeq r1,#12
    ldreq r1,[r3,#0x5c0]
    cmpeq r1,#13
    bne 1f
    mov r1,#0xc8
    str r1,[r3,#0x5ac]
    mov r1,#4
    str r1,[r3,#0x5b4]
    mov r1,#0x60
    str r1,[r3,#0x5bc]
    mov r1,#6
    str r1,[r3,#0x5c4]
1:
    msr APSR_nzcvq,ip
    pop {r1,r2,ip,lr}
    b resume_window

.section .sensor_top,"ax",%progbits
    b dma_top
.text
dma_top:
    push {ip,lr}
    mrs ip,apsr
    bl cine_selected
    movne r3,#0
    moveq r3,#200
    msr APSR_nzcvq,ip
    pop {ip,lr}
    b resume_top
#include "timing_users.inc"

/* The movie encoder assigns its timestamp step independently of the
 * 56-byte stream descriptor. Use the fractional path's 1001 ticks in
 * the active custom row. Non-custom integral modes still get 1000. */
.section .sensor_step,"ax",%progbits
    b video_step
.text
video_step:
    push {ip,lr}
    mrs ip,apsr
    bl cine_selected
    movne r2,#1000
    movweq r2,#1001
    msr APSR_nzcvq,ip
    pop {ip,lr}
    b resume_step

/* PCM remains 48,000 samples per second. A 60-picture group now spans
 * 1.001 seconds, so the audio packetizer must use the original 59.94p
 * branch for 48,048 samples. Only change its local jump-table index.
 * Leave the native timecode selector and 48 kHz codec untouched. */
.section .sensor_audio,"ax",%progbits
    b pcm_group
.text
pcm_group:
    push {ip,lr}
    mrs ip,apsr
    bl cine_selected
    cmpeq r0,#2
    moveq r0,#5
    subne r0,r0,#1
    msr APSR_nzcvq,ip
    pop {ip,lr}
    b resume_audio

/* The exposure scheduler independently chooses a time base. Program
 * 36 with rate lookup 0x1ee normally requests 24p even with a new line
 * length. Select the validated 59.94p rate key for this conversion only,
 * keeping the parity (primary or alternate) and the complete native
 * integration calculation. Do not change the program ID or write any
 * calibration data. The register programs for movie and preview differ. */
.section .sensor_rate,"ax",%progbits
    b rate_key
.text
rate_key:
    push {ip,lr}
    mrs ip,apsr
    bl cine_selected
    cmpeq r4,#36
    mov r0,r5
    bne 1f
    sub r0,r5,#0x1e0
    sub r0,r0,#14
    cmp r0,#1
    subls r0,r5,#24
    movhi r0,r5
1:
    msr APSR_nzcvq,ip
    pop {ip,lr}
    b resume_rate

/* Preserve the other two consumers of the integration table's rate key.
 * One reports the selected frame period and one derives exposure limits.
 * Both call the native rate resolver with the movie timing key in r0. */
.section .sensor_monitor,"ax",%progbits
    bl exposure_rate
.section .sensor_limit,"ax",%progbits
    bl exposure_rate
.text
exposure_rate:
    push {r1,r2,ip,lr}
    mrs ip,apsr
    bl cine_selected
    bne 1f
    movw r1,#0x1ee
    sub r1,r0,r1
    cmp r1,#1
    subls r0,r0,#24
1:
    msr APSR_nzcvq,ip
    pop {r1,r2,ip,lr}
    b native_rate

/* Numerical and enumerated nominal rates are used to calculate limits
 * and setup intervals. Native index 12 is nominal 60. This does not
 * replace the fractional timing used for the actual frame period. */
.macro rate_enum name, src
.section .sensor_\name,"ax",%progbits
    b enum_\name
.text
enum_\name:
    push {r1,r2,ip,lr}
    mrs ip,apsr
    bl cine_selected
    movweq r1,#0x5db8
    movteq r1,#0x01cf
    cmpeq \src,r1
    ldrbne r0,[\src,#6]
    moveq r0,#12
    msr APSR_nzcvq,ip
    pop {r1,r2,ip,lr}
    b resume_\name
.endm
rate_enum nominal,r0
rate_enum raw_id,r3

/* Native movie thread. Preserve the original frame-loss count, the
 * 31-loss abort and every card/error condition. At loss two only, while
 * actively recording the matched preset, ask the existing duration
 * limiter to end this clip at the nearest complete group. Never change
 * the maximum upwards or call an I/O service from an interrupt. */
.section .sensor_safe,"ax",%progbits
    b pressure_stop
.text
pressure_stop:
    str r0,[r3,#0x1c0]
    /* The original leaf pushes fp only. Seven registers give an
     * aligned SP before entering either subroutine. */
    push {r0,r1,r2,r3,r4,ip,lr}
    mrs r4,apsr
    cmp r0,#2
    bne 1f
    bl cine_selected
    bne 1f
    movw r1,#0x9254
    movt r1,#0x1d5
    ldr r2,[r1]
    movw r0,#0x0102
    movt r0,#5
    cmp r2,r0
    ldrbeq r2,[r1,#4]
    cmpeq r2,#2
    bleq group_stop
1:
    msr APSR_nzcvq,r4
    pop {r0,r1,r2,r3,r4,ip,lr}
    b resume_safe
