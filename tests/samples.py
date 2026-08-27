"""Real field HTML, copied verbatim from docs/proposal_responses.md.

These are the acceptance fixtures for the parser: every structural rule in
docs/field-html.md is justified by one of them. Do not tidy them up — the
`&nbsp;`, the breaks inside inline tags and the nested divs are the point.
"""

# --- front/back cards with bolding and/or underlining -----------------------

DENSITY_FRONT = (
    "The density parameter of an <u>overdensity</u>&nbsp;is generally chosen to be "
    "<b>this value<br></b><br>which arises from the spherical collapse model in the "
    "EdS model"
)
DENSITY_BACK = (
    "~200 (times the critical density)<br>specifically 178 "
    "(<anki-mathjax>18\\pi^2</anki-mathjax>) or 180"
)

ZEEMAN_FRONT = (
    "<b>These devices</b> were first built by Harold Metcalf and "
    "<u>William Phillips</u> in 1982<br><br>were used to cool a beam of sodium"
)
ZEEMAN_BACK = "<u>Zeeman slower</u>s"

WHITNEY_FRONT = (
    "<b>This theorem</b> states that two connected graphs are isomorphic<br><br>"
    "iff their line graph is isomorphic<br><br>except in exactly one case"
)
WHITNEY_BACK = "<u>Whitney</u> graph isomorphism theorem"

MATTHEWS_FRONT = (
    "<b>This scientist</b> reinvented the Yule phi coefficient describing "
    "<u>correlation between binary variables</u><br><br>for use in machine learning, "
    "where it is computed from the confusion matrix"
)
MATTHEWS_BACK = "Brian Matthews<br>Matthews correlation coefficient"

# --- front/back cards with multiple blocks on the back ----------------------

BRANGWYN_BACK = (
    "British Empire Panels (1928-1934)<br>Frank Brangwyn<br><br>in the Brangwyn Hall, "
    "Swansea after being rejected by the House of Lords"
)

ONEILL_BACK = (
    "<i>Bucky O'Neill Monument</i> (1907)<br>Solon Borglum<br><br>half-brother of "
    "Gutzon, uncle of Lincoln<br>his mother was the polygamous sister of Gutzon's"
)

SCHNEEMANN_BACK = (
    "Carolee Schneemann (1964)<br><br>silent film of her having sex with composer "
    "<u>James Tenney</u>&nbsp;<br><br>from the perspective of Kitch the cat<br><br>"
    "inspired by&nbsp;<i>Window Water Baby Moving</i>&nbsp;(and others) by Stan "
    "Brakhage"
)

CHELSEA_BACK = (
    "<i>Chelsea Pensioners reading the Waterloo Dispatch</i>&nbsp;(1816)<br>"
    "David Wilkie<br>-so popular that a rail had to be installed at the Royal Academy "
    "exhibition<br><br>-a Chelsea Pensioner is a resident of the Royal Hospital in "
    "Chelsea"
)

# --- cloze cards ------------------------------------------------------------

IAIA_TEXT = (
    "{{c4::Iaia}} was a Greek female&nbsp;painter from the time of Terence known for "
    "painting woman's portraits<br><br>is mentioned in "
    "{{c1::<i>Natural History</i>}}&nbsp;by {{c2::Pliny the Elder}} and&nbsp;"
    "{{c5::<i>De mulieribus claris</i>}} by {{c3::Boccaccio}}<br><br>has a frequently "
    "miswritten name"
)

FISHER_TEXT = (
    "{{c3::<i>The Design of Experiments</i>}} (1935):<br>-was written by&nbsp;"
    "{{c2::Ronald Fisher}}<br><br>-introduced the concept of the "
    "{{c4::null hypothesis}} as part of the&nbsp;{{c1::lady tasting tea}} experiment, "
    "which examined phycologist&nbsp;{{c5::Muriel Bristol}}<br><br>-the results were "
    "examined with {{c2::Fisher}}'s&nbsp;{{c6::exact}} test, which models the "
    "probability as a&nbsp;{{c7::hypergeometric}} distribution<br><br>-dedicated a "
    "chapter to the&nbsp;{{c8::Latin square}}, which inspired a stained-glass window "
    "in&nbsp;{{c2::Fisher}}'s honor (which was removed in 2020)"
)

GAMETOPHYTIC_TEXT = (
    "{{c3::Gametophytic}}&nbsp;{{c2::self-incompatibility::this property}}:<br><br>"
    "<div>-relies on the haploid genotype</div><div><br><div>-can use "
    "{{c1::RNase::this enzyme}} to arrest&nbsp;"
    "{{c4::pollen tube elongation::this process}} based on recognition of&nbsp;"
    "{{c5::the F-box::this domain}}</div></div><div><br></div><div>-can use "
    "as-of-yet-unknown determinants to trigger influx of&nbsp;{{c6::calcium}} and "
    "inhibition of the&nbsp;{{c7::pyrophosphatase::protein type}}&nbsp;{{c8::p26}}"
    "</div>"
)

ALL_SAMPLES = {
    "density_front": DENSITY_FRONT,
    "density_back": DENSITY_BACK,
    "zeeman_front": ZEEMAN_FRONT,
    "zeeman_back": ZEEMAN_BACK,
    "whitney_front": WHITNEY_FRONT,
    "whitney_back": WHITNEY_BACK,
    "matthews_front": MATTHEWS_FRONT,
    "matthews_back": MATTHEWS_BACK,
    "brangwyn_back": BRANGWYN_BACK,
    "oneill_back": ONEILL_BACK,
    "schneemann_back": SCHNEEMANN_BACK,
    "chelsea_back": CHELSEA_BACK,
    "iaia_text": IAIA_TEXT,
    "fisher_text": FISHER_TEXT,
    "gametophytic_text": GAMETOPHYTIC_TEXT,
}
