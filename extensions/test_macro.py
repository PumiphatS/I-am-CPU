from extensions.macroExpander import expand_source, MacroError

SAMPLE = """\
COPY    START   1000
RDBUFF  MACRO   &INDEV,&BUFADR,&RECLTH
        CLEAR   X
        CLEAR   A
$LOOP   TD      =X'&INDEV'
        JEQ     $LOOP
        RD      =X'&INDEV'
        COMPR   A,S
        JEQ     $EXIT
        STCH    &BUFADR,X
        TIXR    T
        JLT     $LOOP
$EXIT   STX     &RECLTH
        MEND
FIRST   STL     RETADR
CLOOP   RDBUFF  F1,BUFFER,LENGTH
        RDBUFF  04,BUF2,LEN2
        RSUB    . return
RETADR  RESW    1
        END     FIRST
"""


def lines(text):
    return [l for l in text.splitlines() if l.strip()]


def test_definition_removed_and_call_expanded():
    out = expand_source(SAMPLE)
    assert "MACRO" not in out and "MEND" not in out
    assert "=X'F1'" in out and "=X'04'" in out
    assert "&INDEV" not in out


def test_local_labels_unique_per_call():
    out = expand_source(SAMPLE)
    assert "$AALOOP" in out and "$ABLOOP" in out
    assert "$AAEXIT" in out and "$ABEXIT" in out


def test_label_on_call_moves_to_first_line():
    out = expand_source(SAMPLE)
    assert any(l.startswith("CLOOP") and "CLEAR" in l for l in out.splitlines())


def test_comment_after_no_operand_instruction():
    out = expand_source(SAMPLE)
    assert any("RSUB" in l and ". return" in l for l in out.splitlines())


def test_nested_call_and_keyword_default():
    src = """\
INNER   MACRO   &A
        LDA     &A
        MEND
OUTER   MACRO   &X,&Y=ZERO
        INNER   &X
        STA     &Y
        MEND
        OUTER   FIVE
        OUTER   FIVE,Y=SUM
"""
    out = expand_source(src, annotate=False)
    assert lines(out) == [
        "        LDA     FIVE", "        STA     ZERO",
        "        LDA     FIVE", "        STA     SUM"]


def test_errors():
    for bad in ["X MACRO &A\n LDA &A\n",            # no MEND
                " MEND\n",                          # stray MEND
                "X MACRO &A\n LDA &A\n MEND\n X 1,2\n"]:  # too many args
        try:
            expand_source(bad)
        except MacroError:
            continue
        raise AssertionError("expected MacroError for: " + bad)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok  ", name)
    print()
    print(expand_source(SAMPLE))