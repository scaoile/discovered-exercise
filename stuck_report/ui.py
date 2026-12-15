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
BUTTON_PRIMARY = TEAL
BUTTON_PRIMARY_HOVER = TEAL_DARK


BODY_STYLE = (
    "margin: 0; background-color: #F4F7F6; color: #17252F; "
    "font-family: 'Segoe UI', 'Avenir Next', 'Helvetica Neue', Arial, sans-serif; "
    "font-size: 16px; line-height: 1.5;"
)
PAGE_SHELL_STYLE = "max-width: 1120px; margin: 0 auto; padding: 0 24px 48px;"
HEADER_STRIP_STYLE = (
    "background-color: #E3EEEC; border-bottom: 2px solid #17252F; "
    "margin: 0 -24px 24px; padding: 12px 24px;"
)
UTILITY_ROW_STYLE = (
    "display: flex; flex-wrap: wrap; justify-content: space-between; "
    "align-items: baseline; gap: 4px 24px;"
)
BRAND_STYLE = (
    "font-family: 'Trebuchet MS', 'Avenir Next', 'Segoe UI', sans-serif; "
    "font-size: 20px; font-weight: 700; color: #17252F;"
)
PRIVACY_STYLE = "font-size: 14px; color: #465761;"
H1_STYLE = (
    "font-family: 'Trebuchet MS', 'Avenir Next', 'Segoe UI', sans-serif; "
    "font-size: 32px; font-weight: 700; line-height: 1.2; color: #17252F; "
    "margin: 16px 0 8px;"
)
PARAGRAPH_STYLE = "margin: 0 0 16px; max-width: 70ch;"
MUTED_PARAGRAPH_STYLE = (
    "margin: 0 0 16px; max-width: 70ch; color: #465761; font-size: 14px;"
)
GROUP_HEADING_STYLE = (
    "font-family: 'Trebuchet MS', 'Avenir Next', 'Segoe UI', sans-serif; "
    "font-size: 24px; font-weight: 700; line-height: 1.25; color: #17252F; "
    "margin: 32px 0 12px; padding-bottom: 6px; border-bottom: 2px solid #9E2F3C;"
)
COPY_HINT_STYLE = (
    "margin: 8px 0 0; max-width: 70ch; color: #465761; font-size: 14px;"
)
FIELD_STYLE = (
    "border: 1px solid #C7D6D3; border-left: 4px solid #0E5A6B; "
    "background-color: #FFFFFF; border-radius: 2px; "
    "margin: 0 0 16px; padding: 16px 20px 20px;"
)
INPUT_STYLE = (
    "width: 100%; max-width: 100%; min-height: 44px; padding: 8px 12px; "
    "border: 1px solid #465761; border-radius: 2px; "
    "background-color: #FFFFFF; color: #17252F; font: inherit;"
)
BUTTON_PRIMARY_STYLE = (
    "display: inline-flex; align-items: center; justify-content: center; "
    "min-height: 44px; padding: 10px 20px; "
    "background-color: #0E5A6B; color: #FFFFFF; "
    "border: 2px solid #0E5A6B; border-radius: 2px; "
    "font: inherit; font-weight: 700; text-decoration: none; cursor: pointer;"
)
BUTTON_SECONDARY_STYLE = (
    "display: inline-flex; align-items: center; justify-content: center; "
    "min-height: 44px; padding: 10px 16px; "
    "background-color: #FFFFFF; color: #0E5A6B; "
    "border: 2px solid #0E5A6B; border-radius: 2px; "
    "font: inherit; font-weight: 600; text-decoration: none;"
)
ALERT_STYLE = (
    "margin: 0 0 24px; padding: 16px 20px; "
    "background-color: #F8E8EA; color: #17252F; "
    "border: 1px solid #9E2F3C; border-left: 6px solid #9E2F3C; "
    "border-radius: 2px;"
)
RESULTS_BAND_STYLE = (
    "background-color: #E3EEEC; border: 1px solid #C7D6D3; "
    "border-top: 4px solid #0E5A6B; border-radius: 2px; "
    "padding: 20px 24px; margin: 0 0 24px;"
)
TABLE_SCROLL_STYLE = (
    "overflow-x: auto; max-width: 100%; border: 1px solid #C7D6D3; "
    "border-radius: 2px; background-color: #FFFFFF;"
)
TABLE_STYLE = (
    "width: 100%; border-collapse: collapse; font-size: 14px; "
    "background-color: #FFFFFF;"
)
SUMMARY_TABLE_STYLE = (
    "width: 100%; border-collapse: collapse; font-size: 14px; "
    "background-color: #FFFFFF;"
)
SUMMARY_LABEL_STYLE = (
    "border: 1px solid #C7D6D3; padding: 8px 12px; text-align: left; "
    "vertical-align: top; background-color: #E3EEEC; font-weight: 600; "
    "color: #465761; width: 62%;"
)
SUMMARY_VALUE_STYLE = (
    "border: 1px solid #C7D6D3; padding: 8px 12px; text-align: left; "
    "vertical-align: top; font-variant-numeric: tabular-nums; font-weight: 700; "
    "color: #17252F;"
)
CELL_STYLE = (
    "border: 1px solid #C7D6D3; padding: 10px 12px; text-align: left; "
    "vertical-align: top;"
)
HEADER_CELL_STYLE = (
    CELL_STYLE
    + " background-color: #E3EEEC; font-weight: 700; color: #17252F;"
)
CAPTION_STYLE = (
    "caption-side: top; text-align: left; padding: 10px 12px; "
    "background-color: #E3EEEC; color: #17252F; font-size: 14px; "
    "border-bottom: 1px solid #C7D6D3;"
)
DAYS_HEADER_STYLE = (
    HEADER_CELL_STYLE
    + " border-top: 4px solid #F4B942; text-align: right; "
    "font-variant-numeric: tabular-nums;"
)
DAYS_CELL_STYLE = (
    CELL_STYLE
    + " background-color: #FBF0D2; border-left: 4px solid #F4B942; "
    "font-weight: 700; text-align: right; font-variant-numeric: tabular-nums;"
)


SHARED_CSS = """
*, *::before, *::after { box-sizing: border-box; }
html { background-color: #F4F7F6; }
fieldset { min-width: 0; }
body {
  margin: 0;
  background-color: #F4F7F6;
  color: #17252F;
  font-family: 'Segoe UI', 'Avenir Next', 'Helvetica Neue', Arial, sans-serif;
  font-size: 16px;
  line-height: 1.5;
  -webkit-text-size-adjust: 100%;
}
h1, h2, h3 {
  font-family: 'Trebuchet MS', 'Avenir Next', 'Segoe UI', sans-serif;
  color: #17252F;
  line-height: 1.25;
  letter-spacing: 0;
  margin: 32px 0 12px;
}
h1 { font-size: 32px; margin-top: 16px; margin-bottom: 8px; }
h2 {
  font-size: 24px;
  padding-bottom: 6px;
  border-bottom: 1px solid #C7D6D3;
}
h3 { font-size: 20px; margin-top: 24px; }
p { margin: 0 0 16px; max-width: 70ch; }
a { color: #0E5A6B; text-underline-offset: 3px; }
a:hover { color: #0A4350; }
ul { margin: 0 0 16px; padding-left: 22px; }
li { margin: 4px 0; }
:focus-visible {
  outline: 3px solid #F4B942;
  outline-offset: 3px;
  box-shadow: 0 0 0 2px #17252F;
}
.utility-row {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: baseline;
  gap: 4px 24px;
}
.button-primary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  padding: 10px 20px;
  background-color: #0E5A6B;
  color: #FFFFFF;
  border: 2px solid #0E5A6B;
  border-radius: 2px;
  font: inherit;
  font-weight: 700;
  text-decoration: none;
  cursor: pointer;
}
.button-primary:hover {
  background-color: #0A4350;
  border-color: #0A4350;
  color: #FFFFFF;
}
.button-secondary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  padding: 10px 16px;
  background-color: #FFFFFF;
  color: #0E5A6B;
  border: 2px solid #0E5A6B;
  border-radius: 2px;
  font: inherit;
  font-weight: 600;
  text-decoration: none;
}
.button-secondary:hover { background-color: #E3EEEC; color: #0A4350; }
.field {
  border: 1px solid #C7D6D3;
  border-left: 4px solid #0E5A6B;
  background-color: #FFFFFF;
  border-radius: 2px;
  margin: 0 0 16px;
  padding: 16px 20px 20px;
}
.field legend {
  font-family: 'Trebuchet MS', 'Avenir Next', 'Segoe UI', sans-serif;
  font-size: 20px;
  font-weight: 700;
  color: #17252F;
  padding: 0 6px;
}
label { display: inline-block; font-weight: 700; margin-bottom: 6px; }
input[type="file"], input[type="text"] {
  width: 100%;
  max-width: 100%;
  min-height: 44px;
  padding: 8px 12px;
  border: 1px solid #465761;
  border-radius: 2px;
  background-color: #FFFFFF;
  color: #17252F;
  font: inherit;
}
input[type="file"] { padding: 6px; }
.help { color: #465761; font-size: 14px; margin: 8px 0 0; max-width: 70ch; }
.ledger-list {
  list-style: none;
  margin: 0 0 24px;
  padding: 0;
  border-top: 1px solid #C7D6D3;
}
.ledger-list li { border-bottom: 1px solid #C7D6D3; margin: 0; }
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
.ledger-list a:hover { background-color: #E3EEEC; }
.table-scroll {
  overflow-x: auto;
  max-width: 100%;
  border: 1px solid #C7D6D3;
  border-radius: 2px;
  background-color: #FFFFFF;
}
.table-scroll:focus-visible { outline-offset: -3px; }
.work-order { width: 100%; min-width: 920px; border-collapse: collapse; font-size: 14px; }
.work-order caption {
  caption-side: top;
  text-align: left;
  padding: 10px 12px;
  background-color: #E3EEEC;
  color: #17252F;
  font-size: 14px;
  border-bottom: 1px solid #C7D6D3;
}
.work-order th, .work-order td { vertical-align: top; text-align: left; }
@media (max-width: 640px) {
  .page-shell { padding: 0 16px 32px !important; }
  .site-header { margin: 0 -16px 20px !important; padding: 12px 16px !important; }
  .utility-row { display: block !important; }
  .utility-row span { display: block; margin: 2px 0; }
  h1 { font-size: 28px; }
  h2 { font-size: 21px; }
  p { max-width: none; }
  .field { padding: 14px 16px 16px; }
  .results-band { padding: 16px !important; }
  .form-actions .button-primary { width: 100%; }
}
@media (prefers-reduced-motion: reduce) {
  * { scroll-behavior: auto !important; }
}
"""

PRINT_CSS = """
@media print {
  @page { margin: 12mm; }
  html, body { background-color: #FFFFFF !important; }
  body { margin: 0 !important; }
  .no-print { display: none !important; }
  .page-shell { max-width: none !important; margin: 0 !important; padding: 0 !important; }
  .site-header {
    margin: 0 0 12px !important;
    padding: 0 0 8px !important;
    background-color: #FFFFFF !important;
    border-bottom: 2px solid #17252F;
  }
  .table-scroll {
    overflow: visible !important;
    border: 1px solid #465761 !important;
  }
  .work-order {
    min-width: 0 !important;
    width: 100% !important;
    font-size: 11px !important;
  }
  .work-order caption { background-color: #FFFFFF !important; padding: 6px 8px !important; }
  thead { display: table-header-group; }
  tr { break-inside: avoid; page-break-inside: avoid; }
  th, td { padding: 5px 6px !important; }
  a { color: #17252F !important; text-decoration: none !important; }
}
"""


def embedded_css(include_print: bool = False) -> str:
    return SHARED_CSS + (PRINT_CSS if include_print else "")
