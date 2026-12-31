# Regular expressions for the layout of consolidated SFS text from riksdagen.
# Every pattern is written in verbose mode with each part commented, because the
# difference between a real marker and a wrapped cross-reference often comes down
# to one character. Literal spaces are written as '[ ]' so verbose mode keeps them.

import re

# A chapter heading such as '5 kap. Trygghet och studiero'. Chapters can carry a
# letter, as in '6 a kap.', and ignoring the letter folds that chapter's paragraphs
# into the one before. The pattern also matches a wrapped cross-reference such as
# '27 kap. 13 §, eller', which the parser rejects on structure.
CHAPTER = re.compile(
    r"""
    ^(\d+(?:[ ][a-z])?)     # designation: '5', or '6 a' for a lettered chapter
    [ ][Kk]ap\.             # 'kap.', or 'Kap.' as in upphovsrättslagen
    \s*(.*)$                # heading text, possibly empty
    """,
    re.VERBOSE,
)

# A paragraph marker such as '13 § ' or '13 a § '.
PARAGRAPH = re.compile(
    r"""
    ^(\d+(?:[ ][a-z])?)     # designation: '13', or '13 a'
    [ ]§                    # the section sign
    (?:\s|/|$)              # whitespace, a marker or end of line; rejects '5 d §.' and '12 i §§)'
    """,
    re.VERBOSE,
)

# A paragraph marker printed with its validity marker before the section sign:
# '16 a /Träder i kraft I:2028-07-02/' and then '§ Betyg ska ...' on the next line.
# The parser moves the sign up to its number, which gives the usual form.
SPLIT_PARAGRAPH = re.compile(
    r"""
    ^(\d+(?:[ ][a-z])?)     # designation: '12', or '16 a'
    [ ](/[^/\n]+/)          # the validity marker
    [ ]*\n§[ ]              # the section sign opens the next line
    """,
    re.VERBOSE | re.MULTILINE,
)

# A paragraph marker that opens a block inside a provision's text, however it is
# spaced or broken over lines. Looser than PARAGRAPH on purpose: the invariant that
# uses it must catch printings the parser does not know.
PARAGRAPH_IN_TEXT = re.compile(
    r"""
    \n\s*\n                 # a blank line opens a new block
    (\d+\s*[a-z]?)\s*       # a number, with or without a letter
    §(?!§)                  # one section sign; '§§' is a reference to several
    """,
    re.VERBOSE,
)

# A validity marker such as '/Upphör att gälla U:2028-07-01/'. A 'Rubriken' marker
# dates the section heading, not the provision. Requiring a date also rejects the
# fractions '/100/' and '/1 050/' that occur in the text of fee provisions.
VALIDITY = re.compile(
    r"""
    /
    (Rubriken[ ])?                                  # set when the marker dates the heading
    (Upphör[ ]att[ ]gälla|upphör[ ]att[ ]gälla      # the wording stops applying
    |Träder[ ]i[ ]kraft|träder[ ]i[ ]kraft)         # the wording enters into force
    (?:\s+([UI]))?                                  # U or I; one printing leaves it out
    [: ](\d{4}-\d{2}-\d{2})                         # separator, then the ISO date
    (?:[ ]genom[ ]lag[ ]\((\d{4}:\d+)\)\.)?         # optional ' genom lag (2026:1242).'
    /
    """,
    re.VERBOSE,
)

# The validity markers that open a paragraph, directly after its designation. Only
# these date the paragraph: a marker further down dates one item of a list, as in
# inkomstskattelagen 2 kap. 1 §.
OPENING_MARKERS = re.compile(
    r"""
    ^\d+(?:[ ][a-z])?[ ]§  # the paragraph designation
    (?:\s*/[^/]+/)*        # any number of markers
    """,
    re.VERBOSE,
)

# Any validity marker, however it is worded. Looser than the patterns that read
# them on purpose: the invariant that uses it must catch the ones left in the text.
MARKER_IN_TEXT = re.compile(
    r"""
    /(?=[^\W\d])[^/]{0,80}                           # a slash and a word; not '2018/19'
    \b(?:gälla|kraft|beteckning|bestämmer|omtryck)\b  # one word of a marker
    [^/]{0,80}/                                      # up to the closing slash
    """,
    re.VERBOSE | re.IGNORECASE,
)

# A renumbering marker such as '/Ny beteckning 12 kap. 7 c § U:2027-01-01/'. The old
# address stops being valid on the date even though the text lives on.
RENUMBER = re.compile(
    r"""
    /Ny[ ]beteckning[ ]
    ([^/\n]+?)              # the new address, e.g. '12 kap. 7 c §'
    [ ]U[: ]                # separator before the date
    (\d{4}-\d{2}-\d{2})     # the date the old address stops being valid
    /
    """,
    re.VERBOSE,
)

# A change whose date the government has yet to set. Treating it as in force now
# would state as current law something that has not begun to apply.
UNDETERMINED = re.compile(
    r"""
    /(Upphör[ ]att[ ]gälla|Träder[ ]i[ ]kraft)         # which way the change goes
    \s+([UI])                                          # U for upphör, I for ikraftträdande
    [: ]den[ ]dag[ ](?:som[ ])?regeringen[ ]bestämmer  # no date yet
    (?:[ ]genom[ ]lag[ ]\(\d{4}:\d+\)\.)?              # optional ' genom lag (2026:1654).'
    /
    """,
    re.VERBOSE,
)

# A marker on its own line that dates a whole chapter, such as
# '/Kapitlet träder i kraft I:2027-01-02/'. None of that chapter's paragraphs carry
# a marker of their own.
CHAPTER_VALIDITY = re.compile(
    r"""
    ^/Kapitlet[ ]
    (träder[ ]i[ ]kraft|upphör[ ]att[ ]gälla)   # which way the change goes
    (?:\s+([UI]))?                              # U or I; one printing leaves it out
    [: ](\d{4}-\d{2}-\d{2})                     # separator, then the ISO date
    /\s*$                                       # nothing else on the line
    """,
    re.VERBOSE,
)

# A section heading's own validity marker, on the line directly above the heading.
# It carries no blank line between itself and the heading, so it has to count as
# the opener of the heading's block.
HEADING_VALIDITY = re.compile(
    r"""
    ^/Rubriken[ ]
    (träder[ ]i[ ]kraft|upphör[ ]att[ ]gälla)   # which way the change goes
    (?:\s+([UI]))?                              # U or I; one printing leaves it out
    [: ](\d{4}-\d{2}-\d{2})                     # separator, then the ISO date
    /\s*$                                       # nothing else on the line
    """,
    re.VERBOSE,
)

# The same two markers for a change that waits for a date, as in brottsbalken:
# '/Kapitlet träder i kraft I:den dag som regeringen bestämmer/'.
UNDETERMINED_HEADING = re.compile(
    r"""
    ^/(?:Rubriken|Kapitlet)[ ]
    (träder[ ]i[ ]kraft|upphör[ ]att[ ]gälla)          # which way the change goes
    \s+([UI])                                          # U for upphör, I for ikraftträdande
    [: ]den[ ]dag[ ](?:som[ ])?regeringen[ ]bestämmer  # no date yet
    (?:[ ]genom[ ]lag[ ]\(\d{4}:\d+\)\.)?              # optional ' genom lag (2026:1654).'
    /\s*$                                              # nothing else on the line
    """,
    re.VERBOSE,
)

# Any chapter or section heading marker line, however it is worded. Looser than
# the patterns above on purpose: the invariant that uses it must catch marker
# lines the parser does not know.
HEADING_MARKER_LINE = re.compile(
    r"""
    ^/(?:Rubriken|Kapitlet)[ ]  # a heading-level marker opens the line
    """,
    re.VERBOSE,
)

# An address as a user writes it: '5 kap. 12 §', '26 a kap. 1 §', or '49 §' in a
# statute without chapters. Used by the command line, never on statute text.
ADDRESS = re.compile(
    r"""
    ^\s*
    (?:(\d+(?:[ ][a-z])?)[ ]kap\.[ ]+)?  # optional chapter, e.g. '5' or '26 a'
    (\d+(?:[ ][a-z])?)[ ]?§              # paragraph, e.g. '12' or '11 a'
    \s*$
    """,
    re.VERBOSE,
)

# An SFS number such as '2010:800', as a user passes it on the command line.
SFS_ARGUMENT = re.compile(
    r"""
    ^\d{4}:\d+$  # four-digit year, colon, running number
    """,
    re.VERBOSE,
)

# A repealed paragraph keeps its number and carries only this sentence, with no
# validity marker. Most print 'Har upphävts genom lag (2015:73).', but skollagen
# 7 kap. 11 a § leaves out the parentheses and arbetsmiljölagen 7 kap. 9 § opens
# with a lower-case letter. Other statutes print 'upphört att gälla', 'förordning'
# and misspellings such as 'uppävts'. Anchoring to the paragraph's opening keeps a
# sentence elsewhere in the text from repealing that paragraph.
REPEALED = re.compile(
    r"""
    ^\d+(?:[ ][a-z])?[ ]§\s+                    # the paragraph designation
    har\s+
    (?:up\w*vts?|upphört(?:\s+att\s+gälla)?)\s+  # 'repealed' or 'ceased to apply'
    (?:genom|enligt)\s+(?:lag|förordning)\s+    # by an act
    \(?(\d{4}:\d+)\)?                          # with or without parentheses
    """,
    re.VERBOSE | re.IGNORECASE,
)

# A paragraph that has already moved keeps its old number and carries only this
# sentence: '4 e § Har betecknats 5 kap. 4 d § enligt lag (2026:1198).' The date of
# the move is not given. A move still to come has a marker instead, see RENUMBER.
RENUMBERED = re.compile(
    r"""
    ^\d+(?:[ ][a-z])?[ ]§\s+                    # the paragraph designation
    (?:har\s+betecknats|ny\s+beteckning)\s+
    ((?:\d+(?:\s[a-z])?\s+kap\.\s+)?           # new address; no chapter means the same one
    \d+(?:\s[a-z])?\s+§)\s+
    (?:genom|enligt)\s+(?:lag|förordning)\s+    # by an act
    \((\d{4}:\d+)\)
    """,
    re.VERBOSE | re.IGNORECASE,
)

# The opening of any paragraph whose one sentence says that it has been repealed or
# renumbered and names an act. Looser than the two patterns above on purpose: the
# invariant that uses it must catch forms the parser does not know.
VACATED_SENTENCE = re.compile(
    r"""
    ^\d+(?:[ ][a-z])?[ ]§\s+    # the paragraph designation
    (?:har|ny)\s+
    (?:up+h?[äö]\w+|beteck\w+)  # any form or misspelling of the two verbs
    [^.]*(?:\bkap\.[^.]*)?      # the rest of one sentence, with at most one 'kap.'
    \d{4}:\d+                   # the act it names
    """,
    re.VERBOSE | re.IGNORECASE,
)

# The heading that ends the body of a statute: everything after it is
# övergångsbestämmelser, numbered by amending act rather than by paragraph.
TRANSITIONAL_HEADING = re.compile(
    r"""
    ^Övergångsbestämmelser  # the heading word
    \s*$                    # alone on its line
    """,
    re.VERBOSE,
)

# The act a group of transitional provisions belongs to, alone on its line, e.g.
# '2025:729'.
TRANSITIONAL_ACT = re.compile(
    r"""
    ^\s*\d{4}:\d+  # the SFS number
    \s*$            # nothing else on the line
    """,
    re.VERBOSE,
)

# An annex heading such as 'Bilaga 1' or 'Bilaga 2 /Upphör att gälla U:2028-07-02/'.
# Annexes follow the övergångsbestämmelser in skollagen, but a statute may have
# annexes and no transitional provisions.
ANNEX_HEADING = re.compile(
    r"""
    ^Bilaga[ ]\d+           # 'Bilaga' and the annex number
    (?:[ ]/[^/]*/)?         # an optional validity marker
    \s*$                    # nothing else on the line
    """,
    re.VERBOSE,
)

# The header field that opens every document, e.g. 'SFS nr:     2010:800'.
HEADER_FIELD = re.compile(
    r"""
    ^SFS[ ]nr:  # the first field of the header block
    """,
    re.VERBOSE,
)

# Any line that opens back matter, however it is written. Looser than the two
# headings above on purpose: the invariant that uses it must catch layouts the
# parser does not know.
BACK_MATTER_LINE = re.compile(
    r"""
    ^\s*(?:Övergångsbestämmelser|Bilaga[ ]\d+)  # either kind of back matter
    """,
    re.VERBOSE | re.MULTILINE,
)

# The amending act printed at the end of a provision, such as 'Lag (2026:1198).'.
# Requiring the capitalised word avoids matching a cited statute such as
# 'socialtjänstlagen (2025:400)'. The act may break over a line, hold a space, as in
# arbetsmiljölagen 3 kap. 10 § 'Lag ( 1991:677).', or lack its full stop.
AMENDMENT = re.compile(
    r"""
    (?:^|[\s.])                   # start of text, whitespace or a full stop
    (Lag|Förordning)\s*           # the capitalised kind of act
    \(\s*(\d{4}:\d+)\s*\)         # its SFS number in parentheses
    (?:\.|(?=\s*(?:\n\s*\n|\Z)))  # a full stop, or the end of the stycke
    """,
    re.VERBOSE,
)

# An amending act that closes a block, with or without its last full stop.
CLOSING_ACT = re.compile(
    r"""
    (?:^|\s)(?:Lag|Förordning)\s*  # the capitalised kind of act
    \(\s*\d{4}:\d+\s*\)\.?$       # its SFS number, last in the block
    """,
    re.VERBOSE,
)

# An abbreviation that can end a heading, as in 'Varor, tjänster och bostäder m.m.'
# Its full stop does not end a sentence.
CLOSING_ABBREVIATION = re.compile(
    r"""
    \bm\.\s?(?:m|fl)\.$  # 'm.m.' or 'm.fl.', with or without a space
    """,
    re.VERBOSE | re.IGNORECASE,
)

# A sentence that ends inside a block, which a heading never has.
SENTENCE_BREAK = re.compile(
    r"""
    [a-zåäö0-9)]\.\s+[A-ZÅÄÖ]  # a full stop, then a new sentence
    """,
    re.VERBOSE,
)

# An act printed last in a provision, however it is written. Looser than AMENDMENT on
# purpose: the invariant that uses it must catch printings the parser does not know.
ACT_LAST_IN_TEXT = re.compile(
    r"""
    \b(?:Lag|Förordning)\b  # the capitalised kind of act
    \D{0,6}                 # any punctuation and spacing
    (\d{4}:\d+)             # its SFS number
    \D{0,6}\Z               # at most punctuation after it
    """,
    re.VERBOSE,
)

# A paragraph designation left alone on its line once a marker has been stripped.
DANGLING_DESIGNATION = re.compile(
    r"""
    ^\d+(?:[ ][a-z])?       # designation: '12' or '12 a'
    [ ]§\s*$                # the section sign and nothing else
    """,
    re.VERBOSE,
)

# The 'SFS nr:' header line, e.g. 'SFS nr:     2010:800'.
SFS_NUMBER = re.compile(
    r"""
    ^SFS[ ]nr:\s*
    (\S+)                   # the statute's own SFS number
    """,
    re.VERBOSE | re.MULTILINE,
)

# The 'Ändrad:' header line, e.g. 'Ändrad:     t.o.m. SFS 2026:1621'.
AMENDED_THROUGH = re.compile(
    r"""
    ^Ändrad:\s*t\.o\.m\.[ ]SFS[ ]
    (\S+)                   # the last amending act included in the consolidation
    """,
    re.VERBOSE | re.MULTILINE,
)

# A blank line, possibly holding whitespace, which separates stycken.
STYCKE_BREAK = re.compile(
    r"""
    \n\s*\n                 # a line break, optional whitespace, another line break
    """,
    re.VERBOSE,
)
