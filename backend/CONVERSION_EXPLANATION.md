# Why Formatting is Lost During DOCX to PDF Conversion

## The Problem

The current implementation uses **mammoth** to convert DOCX → HTML, then **weasyprint** to convert HTML → PDF. This approach has limitations:

### What Mammoth Loses:
1. **Specific font names** - Only preserves structure, not actual font families
2. **Font sizes** - Only preserves heading sizes, not paragraph/run sizes
3. **Colors** - Text colors are lost
4. **Spacing** - Line spacing, paragraph spacing, margins are lost
5. **Alignment** - Paragraph alignment may not be preserved
6. **Table formatting** - Cell borders, colors, specific widths are simplified
7. **Complex formatting** - Text effects, shadows, etc. are lost

### What the CSS Does:
The CSS applies **generic styles** (Times New Roman, 12pt) which **overrides** any formatting that mammoth might have preserved. This is why you see plain text.

## The Solution: Use LibreOffice

For **pixel-perfect** conversion, we need to use **LibreOffice's command-line tool**, which can convert DOCX to PDF while preserving ALL formatting.

## Implementation Options

1. **Best Quality (Recommended)**: Use LibreOffice command-line
   - Preserves fonts, sizes, colors, spacing, tables, images - everything
   - Requires LibreOffice to be installed

2. **Better Quality**: Improve mammoth conversion
   - Extract more formatting details from python-docx
   - Apply inline styles in HTML
   - Better CSS matching

3. **Current (Basic)**: Mammoth + WeasyPrint
   - Only preserves structure (headings, bold, italic)
   - Loses most formatting details

