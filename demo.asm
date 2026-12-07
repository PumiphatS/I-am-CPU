        COPY   START   1000
        FIRST  STL     RETADR
        LDA    ZERO
        STA    OUT
        CLEAR  X
RSUB
        RETADR  RESW    1
        OUT    RESW    1
        ZERO   WORD    0
        MSG    BYTE    C'EOF'
        END     FIRST