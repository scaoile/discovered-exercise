import html

INK = "#17252F"
PAPER = "#F4F7F6"
WHITE = "#FFFFFF"
TEAL = "#0E5A6B"
TEAL_DARK = "#0A4350"
AMBER = "#F4B942"
BERRY = "#9E2F3C"
PALE_TEAL = "#E3EEEC"
LINE = "#C7D6D3"
MUTED = "#465761"
AMBER_PALE = "#FBF0D2"
BERRY_PALE = "#F8E8EA"
ROW_ALT = "#F8FAF9"

PRIVACY_TEXT = "Local only — candidate data stays on this computer"


def _escape(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


BODY_STYLE = (
    f"margin: 0; background-color: {PAPER}; color: {INK}; "
    "font-family: 'Segoe UI', 'Avenir Next', 'Helvetica Neue', Arial, sans-serif; "
    "font-size: 16px; line-height: 1.5;"
)
PAGE_SHELL_STYLE = "max-width: 1120px; margin: 0 auto; padding: 0 24px 32px;"
HEADER_STRIP_STYLE = (
    f"background-color: {PALE_TEAL}; border-bottom: 2px solid {INK}; "
    "margin: 0 -24px 24px; padding: 12px 24px;"
)
UTILITY_ROW_STYLE = (
    "display: flex; flex-wrap: wrap; justify-content: space-between; "
    "align-items: baseline; gap: 4px 24px;"
)
UTILITY_META_STYLE = (
    "display: flex; flex-wrap: wrap; justify-content: flex-end; "
    "align-items: baseline; gap: 4px 24px;"
)
BRAND_STYLE = (
    "font-family: 'Trebuchet MS', 'Avenir Next', 'Segoe UI', sans-serif; "
    f"font-size: 20px; font-weight: 700; color: {INK};"
)
PRIVACY_STYLE = f"font-size: 14px; color: {MUTED};"
AS_OF_STRIP_STYLE = f"font-size: 14px; font-weight: 600; color: {INK};"
H1_STYLE = (
    "font-family: 'Trebuchet MS', 'Avenir Next', 'Segoe UI', sans-serif; "
    f"font-size: 32px; font-weight: 700; line-height: 1.2; color: {INK}; "
    "margin: 16px 0 8px;"
)
PARAGRAPH_STYLE = "margin: 0 0 16px; max-width: 70ch;"
MUTED_PARAGRAPH_STYLE = (
    f"margin: 0 0 16px; max-width: 70ch; color: {MUTED}; font-size: 14px;"
)
GROUP_HEADING_STYLE = (
    "font-family: 'Trebuchet MS', 'Avenir Next', 'Segoe UI', sans-serif; "
    f"font-size: 24px; font-weight: 700; line-height: 1.25; color: {INK}; "
    f"margin: 32px 0 12px; padding-bottom: 8px; border-bottom: 2px solid {BERRY};"
)
COPY_HINT_STYLE = (
    f"margin: 8px 0 0; max-width: 70ch; color: {MUTED}; font-size: 14px;"
)
COPY_BUTTON_STYLE = (
    "display: inline-flex; align-items: center; justify-content: center; "
    f"min-height: 44px; padding: 12px 16px; background-color: {WHITE}; "
    f"color: {TEAL}; border: 2px solid {TEAL}; border-radius: 2px; "
    "font: inherit; font-weight: 700; cursor: pointer;"
)
COPY_STATUS_STYLE = f"margin-left: 12px; color: {MUTED}; font-size: 14px;"
FIELD_STYLE = (
    f"border: 1px solid {LINE}; border-left: 4px solid {TEAL}; "
    f"background-color: {WHITE}; border-radius: 2px; "
    "margin: 0 0 16px; padding: 16px 24px 24px;"
)
INPUT_STYLE = (
    f"width: 100%; max-width: 100%; min-height: 44px; padding: 8px 12px; "
    f"border: 1px solid {MUTED}; border-radius: 2px; "
    f"background-color: {WHITE}; color: {INK}; font: inherit;"
)
BUTTON_PRIMARY_STYLE = (
    "display: inline-flex; align-items: center; justify-content: center; "
    f"min-height: 44px; padding: 12px 24px; background-color: {TEAL}; "
    f"color: {WHITE}; border: 2px solid {TEAL}; border-radius: 2px; "
    "font: inherit; font-weight: 700; text-decoration: none; cursor: pointer;"
)
BUTTON_SECONDARY_STYLE = (
    "display: inline-flex; align-items: center; justify-content: center; "
    f"min-height: 44px; padding: 12px 16px; background-color: {WHITE}; "
    f"color: {TEAL}; border: 2px solid {TEAL}; border-radius: 2px; "
    "font: inherit; font-weight: 600; text-decoration: none;"
)
ALERT_STYLE = (
    f"margin: 0 0 24px; padding: 16px 24px; background-color: {BERRY_PALE}; "
    f"color: {INK}; border: 1px solid {BERRY}; border-left: 4px solid {BERRY}; "
    "border-radius: 2px;"
)
RESULTS_BAND_STYLE = (
    f"background-color: {PALE_TEAL}; border: 1px solid {LINE}; "
    f"border-top: 4px solid {TEAL}; border-radius: 2px; "
    "padding: 24px; margin: 0 0 24px;"
)
TABLE_SCROLL_STYLE = (
    f"overflow-x: auto; max-width: 100%; border: 1px solid {LINE}; "
    f"border-radius: 2px; background-color: {WHITE};"
)
TABLE_STYLE = (
    f"width: 100%; border-collapse: collapse; font-size: 14px; "
    f"background-color: {WHITE};"
)
SUMMARY_TABLE_STYLE = (
    f"width: 100%; border-collapse: collapse; font-size: 14px; "
    f"background-color: {WHITE};"
)
SUMMARY_LABEL_STYLE = (
    f"border: 1px solid {LINE}; padding: 8px 12px; text-align: left; "
    f"vertical-align: top; background-color: {PALE_TEAL}; font-weight: 600; "
    f"color: {MUTED}; width: 62%;"
)
SUMMARY_VALUE_STYLE = (
    f"border: 1px solid {LINE}; padding: 8px 12px; text-align: left; "
    f"vertical-align: top; font-variant-numeric: tabular-nums; font-weight: 700; "
    f"color: {INK};"
)
CELL_STYLE = (
    f"border: 1px solid {LINE}; padding: 8px 12px; text-align: left; "
    "vertical-align: top;"
)
HEADER_CELL_STYLE = (
    CELL_STYLE + f" background-color: {PALE_TEAL}; font-weight: 700; color: {INK};"
)
CAPTION_STYLE = (
    f"caption-side: top; text-align: left; padding: 8px 12px; "
    f"background-color: {PALE_TEAL}; color: {INK}; font-size: 14px; "
    f"border-bottom: 1px solid {LINE};"
)
DAYS_HEADER_STYLE = (
    HEADER_CELL_STYLE
    + f" border-top: 4px solid {AMBER}; text-align: right; "
    "font-variant-numeric: tabular-nums;"
)
DAYS_CELL_STYLE = (
    CELL_STYLE
    + f" background-color: {AMBER_PALE}; border-left: 4px solid {AMBER}; "
    "font-weight: 700; text-align: right; font-variant-numeric: tabular-nums;"
)

_CSS_TOKENS = {
    "$INK": INK,
    "$PAPER": PAPER,
    "$WHITE": WHITE,
    "$TEAL": TEAL,
    "$TEAL_DARK": TEAL_DARK,
    "$AMBER": AMBER,
    "$BERRY": BERRY,
    "$PALE_TEAL": PALE_TEAL,
    "$LINE": LINE,
    "$MUTED": MUTED,
    "$AMBER_PALE": AMBER_PALE,
    "$BERRY_PALE": BERRY_PALE,
}


def _css(template: str) -> str:
    css = template
    for token, value in _CSS_TOKENS.items():
        css = css.replace(token, value)
    return css


BASE_CSS = _css(
    """
*, *::before, *::after { box-sizing: border-box; }
html { background-color: $PAPER; }
fieldset { min-width: 0; }
body {
  margin: 0;
  background-color: $PAPER;
  color: $INK;
  font-family: 'Segoe UI', 'Avenir Next', 'Helvetica Neue', Arial, sans-serif;
  font-size: 16px;
  line-height: 1.5;
  -webkit-text-size-adjust: 100%;
}
h1, h2, h3 {
  font-family: 'Trebuchet MS', 'Avenir Next', 'Segoe UI', sans-serif;
  color: $INK;
  line-height: 1.25;
  letter-spacing: 0;
  margin: 32px 0 12px;
}
h1 { font-size: 32px; margin-top: 16px; margin-bottom: 8px; }
h2 { font-size: 24px; padding-bottom: 8px; border-bottom: 1px solid $LINE; }
h3 { font-size: 20px; margin-top: 24px; }
p { margin: 0 0 16px; max-width: 70ch; }
a { color: $TEAL; text-underline-offset: 3px; }
a:hover { color: $TEAL_DARK; }
ul { margin: 0 0 16px; padding-left: 24px; }
li { margin: 4px 0; }
ul li a {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  padding: 8px 0;
}
.copy-button:hover { background-color: $PALE_TEAL; color: $TEAL_DARK; }
:focus-visible {
  outline: 3px solid $AMBER;
  outline-offset: 3px;
  box-shadow: 0 0 0 2px $INK;
}
.utility-row {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: baseline;
  gap: 4px 24px;
}
.utility-meta {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  align-items: baseline;
  gap: 4px 24px;
}
.table-scroll {
  overflow-x: auto;
  max-width: 100%;
  border: 1px solid $LINE;
  border-radius: 2px;
  background-color: $WHITE;
}
.table-scroll:focus-visible { outline-offset: -3px; }
.work-order { width: 100%; min-width: 920px; border-collapse: collapse; font-size: 14px; }
.data-table { width: 100%; min-width: 720px; border-collapse: collapse; font-size: 14px; }
.work-order caption {
  caption-side: top;
  text-align: left;
  padding: 8px 12px;
  background-color: $PALE_TEAL;
  color: $INK;
  font-size: 14px;
  border-bottom: 1px solid $LINE;
}
.work-order th, .work-order td { vertical-align: top; text-align: left; }
@media (max-width: 640px) {
  .page-shell { padding: 0 16px 32px !important; }
  .site-header { margin: 0 -16px 16px !important; padding: 12px 16px !important; }
  .utility-row { display: block !important; }
  .utility-meta { display: block !important; }
  .utility-meta span { display: block; margin: 4px 0; }
  h1 { font-size: 24px; }
  h2 { font-size: 20px; }
  p { max-width: none; }
}
"""
)

WEB_CSS = _css(
    """
.button-primary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  padding: 12px 24px;
  background-color: $TEAL;
  color: $WHITE;
  border: 2px solid $TEAL;
  border-radius: 2px;
  font: inherit;
  font-weight: 700;
  text-decoration: none;
  cursor: pointer;
}
.button-primary:hover {
  background-color: $TEAL_DARK;
  border-color: $TEAL_DARK;
  color: $WHITE;
}
.button-secondary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  padding: 12px 16px;
  background-color: $WHITE;
  color: $TEAL;
  border: 2px solid $TEAL;
  border-radius: 2px;
  font: inherit;
  font-weight: 600;
  text-decoration: none;
}
.button-secondary:hover { background-color: $PALE_TEAL; color: $TEAL_DARK; }
.field {
  border: 1px solid $LINE;
  border-left: 4px solid $TEAL;
  background-color: $WHITE;
  border-radius: 2px;
  margin: 0 0 16px;
  padding: 16px 24px 24px;
}
.field legend {
  font-family: 'Trebuchet MS', 'Avenir Next', 'Segoe UI', sans-serif;
  font-size: 20px;
  font-weight: 700;
  color: $INK;
  padding: 0 8px;
}
label { display: inline-block; font-weight: 700; margin-bottom: 8px; }
input[type="file"], input[type="text"] {
  width: 100%;
  max-width: 100%;
  min-height: 44px;
  padding: 8px 12px;
  border: 1px solid $MUTED;
  border-radius: 2px;
  background-color: $WHITE;
  color: $INK;
  font: inherit;
}
input[type="file"] { padding: 8px; }
.help { color: $MUTED; font-size: 14px; margin: 8px 0 0; max-width: 70ch; }
.ledger-list {
  list-style: none;
  margin: 0 0 24px;
  padding: 0;
  border-top: 1px solid $LINE;
}
.ledger-list li { border-bottom: 1px solid $LINE; margin: 0; }
.ledger-list a {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 16px;
  min-height: 44px;
  padding: 12px 8px;
  font-weight: 600;
  text-decoration: none;
}
.ledger-list a:hover { background-color: $PALE_TEAL; }
@media (max-width: 640px) {
  .field { padding: 16px; }
  .results-band { padding: 16px !important; }
  .form-actions .button-primary { width: 100%; }
}
"""
)

PRINT_CSS = _css(
    """
@media print {
  @page { margin: 12mm; }
  html, body { background-color: $WHITE !important; }
  body { margin: 0 !important; }
  .no-print { display: none !important; }
  .page-shell { max-width: none !important; margin: 0 !important; padding: 0 !important; }
  .site-header {
    margin: 0 0 12px !important;
    padding: 0 0 8px !important;
    background-color: $WHITE !important;
    border-bottom: 2px solid $INK;
  }
  .table-scroll {
    overflow: visible !important;
    border: 1px solid $MUTED !important;
  }
  .work-order {
    min-width: 0 !important;
    width: 100% !important;
    font-size: 11px !important;
  }
  .work-order caption { background-color: $WHITE !important; padding: 8px !important; }
  thead { display: table-header-group; }
  tr { break-inside: avoid; page-break-inside: avoid; }
  th, td { padding: 4px 8px !important; }
  a { color: $INK !important; text-decoration: none !important; }
}
"""
)


def utility_row_html(
    as_of_text=None,
    as_of_label="As-of Date",
    privacy_class="",
):
    meta_html = []
    privacy_attribute = f' class="{privacy_class}"' if privacy_class else ""
    meta_html.append(
        f'<span{privacy_attribute} style="{PRIVACY_STYLE}">'
        f"{_escape(PRIVACY_TEXT)}</span>"
    )
    if as_of_text is not None:
        meta_html.append(
            f'<span style="{AS_OF_STRIP_STYLE}">'
            f"{_escape(as_of_label)}: {_escape(as_of_text)}</span>"
        )
    return (
        f'<div class="utility-row" style="{UTILITY_ROW_STYLE}">\n'
        f'<span style="{BRAND_STYLE}">Stuck Lists</span>\n'
        f'<span class="utility-meta" style="{UTILITY_META_STYLE}">\n'
        f"{chr(10).join(meta_html)}\n"
        "</span>\n"
        "</div>"
    )


def render_summary_table(summary_rows, caption):
    rows_html = "".join(
        "<tr>"
        f'<th scope="row" style="{SUMMARY_LABEL_STYLE}">{_escape(label)}</th>'
        f'<td style="{SUMMARY_VALUE_STYLE}">{_escape(value)}</td>'
        "</tr>"
        for label, value in summary_rows
    )
    return (
        f'<div class="table-scroll" style="{TABLE_SCROLL_STYLE}">\n'
        f'<table style="{SUMMARY_TABLE_STYLE}">\n'
        f'<caption style="{CAPTION_STYLE}">{_escape(caption)}</caption>\n'
        f"<tbody>{rows_html}</tbody>\n"
        "</table>\n"
        "</div>"
    )


def embedded_css(include_print: bool = False, include_web: bool = False) -> str:
    css = BASE_CSS
    if include_web:
        css += WEB_CSS
    if include_print:
        css += PRINT_CSS
    return css
