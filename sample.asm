COPY    START   1000
LOADIT  MACRO   &SRC
        LDA     &SRC
        STA     OUT
        MEND
FIRST   STL     RETADR
        LOADIT  ZERO
        CLEAR   X
        RSUB
RETADR  RESW    1
OUT     RESW    1
ZERO    WORD    0
MSG     BYTE    C'EOF'
        END     FIRST
