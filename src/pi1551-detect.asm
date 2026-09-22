
;; Detect PI1551 in browser mode from its UI status. Newer firmware advertises
;; TCBM2SD COMPAT there and can use the TCBM2SD fastloader.

;; this must run *after* tcbm2sd detect to avoid exiting sd card image

; status_buffer ($0200) defined in t2s-detect.asm

; return C=0, A=1 - PI1551 with TCBM2SD protocol
;        C=0, A=0 - older PI1551 (ROM LOAD only)
;        C=1      - not PI1551 (1551 with or without RAMBOard)

pi1551_detect:
        !zone PI1551_Detect {

        lda #0
        sta RAM_STATUS
	ldx #39
-	sta status_buffer,x
	dex
	bpl -

        jsr ROM_CLRCHN
        lda RAM_FA
        jsr ROM_LISTEN
        jsr ROM_READST
        and #%10000000          ; device not present?
        beq +
        jsr ROM_UNLISTEN
        jmp .detect_pi1551_3

+       lda #$6F
        jsr ROM_SECOND
        lda #'U'
        jsr ROM_CIOUT
        lda #'I'
        jsr ROM_CIOUT
        jsr ROM_UNLISTEN

        lda RAM_FA
        jsr ROM_TALK
        lda #$6F
        jsr ROM_TKSA

        ldx #0                  ; read status message
-       jsr ROM_ACPTR
        sta status_buffer,x     ; message line
        jsr ROM_READST
        and #%01000000          ; eoi?
        bne .detect_pi1551_2
        inx
        cpx #30                 ; one line at most
        bne -

.detect_pi1551_2:
        jsr ROM_CLRCHN
        jsr ROM_UNTLK

.detect_pi1551_3:
        ; search for signature
        lda #<status_buffer
        sta $d0
        lda #>status_buffer
        sta $d1
        ldy #0      ; check start
        sty $d2

.detect_pi1551_sigloop1:
        ldy $d2
        ldx #0
-       lda .detect_pi1551_signature,x
        beq .detect_pi1551_detected
        cmp ($d0),y
        bne .detect_pi1551_signext
        iny
        inx
        bne -

.detect_pi1551_detected:
	; The compatibility marker fits within the first 30 status bytes:
	; "73,PI1551 V01.25 (TCBM2SD COMPAT),...".
	lda #0
	sta $d2
.detect_compat_start:
	ldy $d2
	ldx #0
-	lda .detect_compat_signature,x
	beq .detect_compat_found
	cmp status_buffer,y
	bne .detect_compat_next
	iny
	inx
	bne -
.detect_compat_next:
	inc $d2
	lda $d2
	cmp #30-7
	bne .detect_compat_start
	lda #0
        clc
        rts

.detect_compat_found:
	lda #1
	clc
	rts

.detect_pi1551_signext:            ; next character
        inc $d2
        lda $d2
        cmp #30                 ; one line at most
        bne .detect_pi1551_sigloop1
        ;; PI1551 not detected
        sec
        rts

.detect_pi1551_signature:
        !text "PI1551", 0
.detect_compat_signature:
	!text "TCBM2SD", 0
}
