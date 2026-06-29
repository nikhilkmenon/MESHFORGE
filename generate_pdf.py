import markdown
from fpdf import FPDF
import re

# Read the markdown file
with open('MeshForge_Whitepaper.md', 'r', encoding='utf-8') as f:
    text = f.read()

# Replace unicode characters that break Helvetica
text = text.replace('—', '-')
text = text.replace('"', '"')
text = text.replace('"', '"')
text = text.replace(''', "'")
text = text.replace(''', "'")
text = text.replace('…', '...')
text = text.replace('🟢', '[BEST]')
text = text.replace('🟡', '[OK]')
text = text.replace('🔴', '[POOR]')

# Convert to HTML
html = markdown.markdown(text, extensions=['tables'])

# We need to wrap it in basic HTML tags for FPDF
html = f"""
<html>
<body>
{html}
</body>
</html>
"""

class MyFPDF(FPDF):
    pass

pdf = MyFPDF()
pdf.add_page()
pdf.set_auto_page_break(auto=True, margin=15)
pdf.set_font("Helvetica", size=11)

try:
    pdf.write_html(html)
    pdf.output("MeshForge_Whitepaper.pdf")
    print("PDF Generated Successfully")
except Exception as e:
    print(f"Failed to generate PDF: {e}")
