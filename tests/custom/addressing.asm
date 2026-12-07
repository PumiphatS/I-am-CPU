TEST    START   1000
FIRST   LDA     #10
        LDA     VALUE
        LDA     @VALUE
        LDA     VALUE,X
        +LDA    VALUE
        CLEAR   X
        COMPR   A,X
        RSUB
VALUE   WORD    25
        END     FIRST
