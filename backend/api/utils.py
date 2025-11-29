import os
import mimetypes
import base64
from docx import Document
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from PIL import Image
import io
import mammoth
from weasyprint import HTML, CSS
from weasyprint.text.fonts import FontConfiguration


# Allowed MIME types
ALLOWED_MIME_TYPES = {
    '.docx': ['application/vnd.openxmlformats-officedocument.wordprocessingml.document'],
    '.doc': ['application/msword'],
    '.txt': ['text/plain'],
    '.jpg': ['image/jpeg'],
    '.jpeg': ['image/jpeg'],
    '.png': ['image/png'],
    '.gif': ['image/gif'],
    '.bmp': ['image/bmp'],
}

# Allowed file extensions
ALLOWED_EXTENSIONS = ['.docx', '.doc', '.txt', '.jpg', '.jpeg', '.png', '.gif', '.bmp']


def validate_file(uploaded_file, file_extension):
    """
    Validate file type and MIME type
    """
    # Check file extension
    if file_extension not in ALLOWED_EXTENSIONS:
        return f'Invalid file type. Supported formats: DOCX, DOC, TXT, JPG, JPEG, PNG, GIF, BMP'
    
    # Check MIME type (basic validation)
    file_mime_type = uploaded_file.content_type
    if file_extension in ALLOWED_MIME_TYPES:
        allowed_mimes = ALLOWED_MIME_TYPES[file_extension]
        # Only validate if MIME type is provided and doesn't match
        if file_mime_type and file_mime_type not in allowed_mimes:
            # Try to detect MIME type from file content (optional, if python-magic is available)
            try:
                import magic
                # Note: python-magic requires libmagic system library
                # If not available, we'll skip this check
                if hasattr(uploaded_file, 'temporary_file_path'):
                    file_path = uploaded_file.temporary_file_path()
                    detected_mime = magic.from_file(file_path, mime=True)
                    if detected_mime not in allowed_mimes:
                        return f'Invalid file type. Expected {file_extension} file, but detected {detected_mime}'
            except (ImportError, AttributeError, Exception):
                # If magic library is not available or fails, rely on extension check only
                pass
    
    return None


def convert_document_to_pdf(input_path, file_extension):
    """
    Convert various document formats to PDF
    """
    output_path = os.path.splitext(input_path)[0] + '.pdf'

    if file_extension == '.docx':
        return convert_docx_to_pdf(input_path, output_path)
    elif file_extension == '.doc':
        return convert_doc_to_pdf(input_path, output_path)
    elif file_extension in ['.jpg', '.jpeg', '.png', '.gif', '.bmp']:
        return convert_image_to_pdf(input_path, output_path)
    elif file_extension == '.txt':
        return convert_text_to_pdf(input_path, output_path)
    else:
        raise ValueError(f'Unsupported file format: {file_extension}')


def convert_doc_to_pdf(doc_path, pdf_path):
    """
    Convert .doc file to PDF by extracting text
    Note: This is a basic implementation. For better results, convert .doc to .docx first.
    """
    try:
        # Try to read as text (basic approach)
        # For better .doc support, you would need libraries like textract or antiword
        with open(doc_path, 'rb') as f:
            content = f.read()
        
        # Try to extract text from .doc file
        # This is a simplified approach - for production, use textract or similar
        text = extract_text_from_doc(content)
        
        if not text.strip():
            raise ValueError('Could not extract text from .doc file. Please convert to .docx format for better results.')
        
        # Convert extracted text to PDF
        return convert_text_content_to_pdf(text, pdf_path)
    except Exception as e:
        raise ValueError(f'Failed to convert .doc file: {str(e)}. Please convert to .docx format for better results.')


def extract_text_from_doc(content):
    """
    Basic text extraction from .doc file
    This is a simplified implementation. For production, use textract or similar.
    """
    text = ''
    try:
        # Try to decode as UTF-8 first
        try:
            decoded = content.decode('utf-8', errors='ignore')
            # Extract readable text (basic approach)
            import re
            # Look for readable text patterns
            text_patterns = re.findall(r'[a-zA-Z0-9\s]{10,}', decoded)
            text = ' '.join(text_patterns)
        except:
            # Try other encodings
            for encoding in ['latin-1', 'cp1252', 'iso-8859-1']:
                try:
                    decoded = content.decode(encoding, errors='ignore')
                    import re
                    text_patterns = re.findall(r'[a-zA-Z0-9\s]{10,}', decoded)
                    text = ' '.join(text_patterns)
                    if text:
                        break
                except:
                    continue
        
        if not text or len(text) < 10:
            # If no readable text found, return a message
            text = 'Note: This .doc file could not be fully converted. Please convert to .docx format for better results.'
    except:
        text = 'Note: This .doc file could not be fully converted. Please convert to .docx format for better results.'
    
    return text


def convert_text_content_to_pdf(text, pdf_path):
    """
    Convert text content to PDF
    """
    c = canvas.Canvas(pdf_path, pagesize=letter)
    width, height = letter
    y_position = height - 50
    line_height = 20
    margin = 50
    
    lines = text.split('\n')
    for line in lines:
        if y_position < margin:
            c.showPage()
            y_position = height - 50
        
        # Handle long lines
        words = line.split()
        current_line = []
        current_width = 0
        
        for word in words:
            word_width = c.stringWidth(word + ' ', 'Helvetica', 12)
            if current_width + word_width > width - 2 * margin:
                if current_line:
                    c.setFont('Helvetica', 12)
                    c.drawString(margin, y_position, ' '.join(current_line))
                    y_position -= line_height
                    if y_position < margin:
                        c.showPage()
                        y_position = height - 50
                current_line = [word]
                current_width = word_width
            else:
                current_line.append(word)
                current_width += word_width
        
        if current_line:
            c.setFont('Helvetica', 12)
            c.drawString(margin, y_position, ' '.join(current_line))
            y_position -= line_height
    
    c.save()
    return pdf_path


def convert_docx_to_pdf(docx_path, pdf_path):
    """
    Convert DOCX file to PDF with pixel-perfect formatting preservation
    Tries multiple methods in order of quality
    """
    # Method 1: Try LibreOffice (BEST QUALITY - pixel perfect)
    # This preserves ALL formatting: fonts, sizes, colors, spacing, tables, images
    try:
        import subprocess
        import shutil
        
        # Ensure output directory exists
        output_dir = os.path.dirname(pdf_path)
        os.makedirs(output_dir, exist_ok=True)
        
        # Use LibreOffice headless mode to convert
        # --headless: Run without GUI
        # --nodefault: Don't start the default document
        # --nolockcheck: Don't check for file locks
        # --invisible: Don't show splash screen
        result = subprocess.run(
            [
                'libreoffice',
                '--headless',
                '--nodefault',
                '--nolockcheck',
                '--invisible',
                '--convert-to', 'pdf',
                '--outdir', output_dir,
                docx_path
            ],
            capture_output=True,
            text=True,
            timeout=60,  # Increased timeout for large files
            check=False  # Don't raise exception on non-zero exit
        )
        
        # LibreOffice creates PDF with same name but .pdf extension in the output directory
        base_name = os.path.splitext(os.path.basename(docx_path))[0]
        libreoffice_pdf = os.path.join(output_dir, base_name + '.pdf')
        
        # Check if conversion was successful
        if os.path.exists(libreoffice_pdf) and os.path.getsize(libreoffice_pdf) > 0:
            # Move to desired location if different
            if libreoffice_pdf != pdf_path:
                shutil.move(libreoffice_pdf, pdf_path)
            print(f"Successfully converted using LibreOffice: {docx_path} -> {pdf_path}")
            return pdf_path
        else:
            # Check stderr for errors
            if result.stderr:
                print(f"LibreOffice stderr: {result.stderr}")
            if result.stdout:
                print(f"LibreOffice stdout: {result.stdout}")
            raise Exception("LibreOffice conversion failed - no output file created")
            
    except FileNotFoundError:
        print("LibreOffice not found. Please install LibreOffice for pixel-perfect conversion.")
        print("Install with: sudo apt-get install libreoffice")
        pass  # Fall back to next method
    except subprocess.TimeoutExpired:
        print("LibreOffice conversion timed out")
        pass  # Fall back to next method
    except Exception as e:
        print(f"LibreOffice method failed: {str(e)}")
        pass  # Fall back to next method
    
    # Method 2: Try mammoth + weasyprint (good quality, preserves basic formatting)
    try:
        result = convert_docx_to_pdf_mammoth(docx_path, pdf_path)
        if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
            return result
    except Exception as e:
        print(f"mammoth/weasyprint method failed: {str(e)}")
        import traceback
        traceback.print_exc()
        pass  # Fall back to next method
    
    # Method 3: Use python-docx with detailed formatting (fallback)
    try:
        result = convert_docx_to_pdf_detailed(docx_path, pdf_path)
        if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 0:
            return result
    except Exception as e:
        print(f"Detailed conversion method failed: {str(e)}")
        import traceback
        traceback.print_exc()
        # Final fallback to basic conversion
        return convert_docx_to_pdf_basic(docx_path, pdf_path)


def convert_docx_to_pdf_mammoth(docx_path, pdf_path):
    """
    Convert DOCX to PDF using mammoth (HTML) + weasyprint
    """
    # Convert DOCX to HTML using mammoth (preserves formatting, images, tables)
    def convert_image(image):
        """Convert embedded images to base64 data URIs"""
        with image.open() as image_bytes:
            image_data = image_bytes.read()
            # Detect image type using PIL
            try:
                img = Image.open(io.BytesIO(image_data))
                image_type = img.format.lower() if img.format else 'png'
            except:
                # Fallback: detect by magic bytes
                if image_data.startswith(b'\xff\xd8\xff'):
                    image_type = 'jpeg'
                elif image_data.startswith(b'\x89PNG'):
                    image_type = 'png'
                elif image_data.startswith(b'GIF'):
                    image_type = 'gif'
                elif image_data.startswith(b'BM'):
                    image_type = 'bmp'
                else:
                    image_type = 'png'  # Default fallback
            
            base64_data = base64.b64encode(image_data).decode('utf-8')
            return {"src": f"data:image/{image_type};base64,{base64_data}"}
    
    # Style map as a string (mammoth expects a string, not a list)
    style_map_text = """
        p[style-name='Heading 1'] => h1:fresh
        p[style-name='Heading 2'] => h2:fresh
        p[style-name='Heading 3'] => h3:fresh
        p[style-name='Heading 4'] => h4:fresh
        p[style-name='Heading 5'] => h5:fresh
        p[style-name='Heading 6'] => h6:fresh
        r[style-name='Strong'] => strong
        p[style-name='Quote'] => blockquote:fresh
        p[style-name='Code'] => pre:fresh
    """
    
    with open(docx_path, "rb") as docx_file:
        result = mammoth.convert_to_html(
            docx_file,
            convert_image=mammoth.images.img_element(convert_image),
            style_map=style_map_text
        )
        html_content = result.value
        
        # Check for conversion warnings
        if result.messages:
            print(f"Mammoth conversion messages: {result.messages}")
    
    # Create a complete HTML document with proper styling
    html_document = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <style>
            @page {{
                size: letter;
                margin: 1in;
            }}
            body {{
                font-family: 'Times New Roman', Times, serif;
                font-size: 12pt;
                line-height: 1.5;
                color: #000;
                margin: 0;
                padding: 0;
            }}
            p {{
                margin: 0.5em 0;
            }}
            h1, h2, h3, h4, h5, h6 {{
                margin: 1em 0 0.5em 0;
                font-weight: bold;
            }}
            h1 {{ font-size: 24pt; }}
            h2 {{ font-size: 18pt; }}
            h3 {{ font-size: 14pt; }}
            h4 {{ font-size: 12pt; }}
            table {{
                border-collapse: collapse;
                width: 100%;
                margin: 1em 0;
            }}
            table td, table th {{
                border: 1px solid #000;
                padding: 8px;
                text-align: left;
            }}
            table th {{
                background-color: #f0f0f0;
                font-weight: bold;
            }}
            img {{
                max-width: 100%;
                height: auto;
            }}
            ul, ol {{
                margin: 0.5em 0;
                padding-left: 2em;
            }}
            li {{
                margin: 0.25em 0;
            }}
            strong, b {{
                font-weight: bold;
            }}
            em, i {{
                font-style: italic;
            }}
            u {{
                text-decoration: underline;
            }}
            blockquote {{
                margin: 1em 2em;
                padding: 0.5em 1em;
                border-left: 4px solid #ccc;
            }}
            code {{
                font-family: 'Courier New', monospace;
                background-color: #f5f5f5;
                padding: 2px 4px;
            }}
            pre {{
                font-family: 'Courier New', monospace;
                background-color: #f5f5f5;
                padding: 1em;
                overflow-x: auto;
            }}
        </style>
    </head>
    <body>
        {html_content}
    </body>
    </html>
    """
    
    # Convert HTML to PDF using weasyprint
    font_config = FontConfiguration()
    HTML(
        string=html_document,
        base_url=os.path.dirname(docx_path)
    ).write_pdf(
        pdf_path,
        font_config=font_config
    )
    
    return pdf_path


def convert_docx_to_pdf_detailed(docx_path, pdf_path):
    """
    Convert DOCX to PDF using python-docx with detailed formatting extraction
    Preserves fonts, sizes, colors, bold, italic, underline, alignment
    """
    from reportlab.lib.colors import HexColor
    from reportlab.lib.units import inch
    from reportlab.platypus import Table, TableStyle, Paragraph, Spacer, Image as RLImage
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
    
    doc = Document(docx_path)
    
    c = canvas.Canvas(pdf_path, pagesize=letter)
    width, height = letter
    y_position = height - 72  # 1 inch margin from top
    margin = 72  # 1 inch margin
    line_height = 14
    current_font = 'Helvetica'
    current_size = 12
    current_bold = False
    current_italic = False
    
    styles = getSampleStyleSheet()
    
    # Process each paragraph
    for paragraph in doc.paragraphs:
        if y_position < margin + 50:
            c.showPage()
            y_position = height - 72
        
        # Check if it's a heading
        is_heading = False
        heading_level = 0
        if paragraph.style.name.startswith('Heading'):
            is_heading = True
            try:
                heading_level = int(paragraph.style.name.replace('Heading ', ''))
            except:
                heading_level = 1
        
        # Get paragraph alignment
        alignment = TA_LEFT
        if paragraph.alignment:
            if paragraph.alignment == 1:  # CENTER
                alignment = TA_CENTER
            elif paragraph.alignment == 2:  # RIGHT
                alignment = TA_RIGHT
            elif paragraph.alignment == 3:  # JUSTIFY
                alignment = TA_JUSTIFY
        
        # Process runs in paragraph to preserve formatting
        if paragraph.runs:
            x_start = margin
            current_x = margin
            max_width = width - 2 * margin
            
            for run in paragraph.runs:
                text = run.text
                if not text:
                    continue
                
                # Get run formatting
                run_bold = run.bold if run.bold is not None else False
                run_italic = run.italic if run.italic is not None else False
                run_underline = run.underline if run.underline is not None else False
                run_font_size = run.font.size.pt if run.font.size else 12
                
                # Determine font
                if run_bold and run_italic:
                    font_name = 'Helvetica-BoldOblique'
                elif run_bold:
                    font_name = 'Helvetica-Bold'
                elif run_italic:
                    font_name = 'Helvetica-Oblique'
                else:
                    font_name = 'Helvetica'
                
                # Get color
                text_color = (0, 0, 0)  # Default black
                if run.font.color and run.font.color.rgb:
                    rgb = run.font.color.rgb
                    text_color = (rgb.r / 255.0, rgb.g / 255.0, rgb.b / 255.0)
                
                c.setFont(font_name, run_font_size)
                c.setFillColorRGB(*text_color)
                
                # Handle text wrapping
                words = text.split()
                for word in words:
                    word_width = c.stringWidth(word + ' ', font_name, run_font_size)
                    
                    if current_x + word_width > width - margin:
                        y_position -= line_height
                        current_x = margin
                        if y_position < margin + 50:
                            c.showPage()
                            y_position = height - 72
                    
                    # Draw text
                    c.drawString(current_x, y_position, word + ' ')
                    current_x += word_width
                    
                    # Draw underline if needed
                    if run_underline:
                        c.line(current_x - word_width, y_position - 2, current_x, y_position - 2)
            
            y_position -= line_height * 1.5  # Space after paragraph
        else:
            # Empty paragraph
            y_position -= line_height
    
    # Handle tables
    for table in doc.tables:
        if y_position < margin + 100:
            c.showPage()
            y_position = height - 72
        
        # Simple table rendering (basic implementation)
        row_height = 20
        for row in table.rows:
            if y_position < margin + row_height:
                c.showPage()
                y_position = height - 72
            
            x_pos = margin
            col_width = (width - 2 * margin) / len(row.cells)
            
            for cell in row.cells:
                cell_text = cell.text[:50]  # Limit text length
                c.setFont('Helvetica', 10)
                c.drawString(x_pos + 5, y_position, cell_text)
                # Draw cell border
                c.rect(x_pos, y_position - row_height, col_width, row_height)
                x_pos += col_width
            
            y_position -= row_height
    
    c.save()
    return pdf_path


def convert_docx_to_pdf_basic(docx_path, pdf_path):
    """
    Basic DOCX to PDF conversion (fallback method)
    """
    doc = Document(docx_path)
    
    c = canvas.Canvas(pdf_path, pagesize=letter)
    width, height = letter
    y_position = height - 50
    line_height = 20
    margin = 50
    
    for paragraph in doc.paragraphs:
        text = paragraph.text
        if not text.strip():
            y_position -= line_height
            continue
        
        # Check for bold/italic formatting
        is_bold = False
        is_italic = False
        for run in paragraph.runs:
            if run.bold:
                is_bold = True
            if run.italic:
                is_italic = True
        
        # Set font based on formatting
        if is_bold and is_italic:
            c.setFont('Helvetica-BoldOblique', 12)
        elif is_bold:
            c.setFont('Helvetica-Bold', 12)
        elif is_italic:
            c.setFont('Helvetica-Oblique', 12)
        else:
            c.setFont('Helvetica', 12)
        
        # Handle text wrapping
        words = text.split()
        lines = []
        current_line = []
        current_width = 0
        
        for word in words:
            word_width = c.stringWidth(word + ' ', 'Helvetica', 12)
            if current_width + word_width > width - 2 * margin:
                if current_line:
                    lines.append(' '.join(current_line))
                    current_line = [word]
                    current_width = word_width
                else:
                    lines.append(word)
                    current_width = 0
            else:
                current_line.append(word)
                current_width += word_width
        
        if current_line:
            lines.append(' '.join(current_line))
        
        # Draw lines
        for line in lines:
            if y_position < margin:
                c.showPage()
                y_position = height - 50
            
            c.drawString(margin, y_position, line)
            y_position -= line_height
    
    c.save()
    return pdf_path


def convert_text_to_pdf(txt_path, pdf_path):
    """
    Convert text file to PDF
    """
    with open(txt_path, 'r', encoding='utf-8') as f:
        text = f.read()
    
    return convert_text_content_to_pdf(text, pdf_path)


def convert_image_to_pdf(image_path, pdf_path):
    """
    Convert image file to PDF
    """
    img = Image.open(image_path)
    img_width, img_height = img.size
    
    # Calculate dimensions to fit on letter size page
    page_width, page_height = letter
    margin = 50
    available_width = page_width - 2 * margin
    available_height = page_height - 2 * margin
    
    # Calculate scaling
    scale_w = available_width / img_width
    scale_h = available_height / img_height
    scale = min(scale_w, scale_h)
    
    new_width = img_width * scale
    new_height = img_height * scale
    
    # Center the image
    x = (page_width - new_width) / 2
    y = (page_height - new_height) / 2
    
    c = canvas.Canvas(pdf_path, pagesize=letter)
    c.drawImage(ImageReader(img), x, y, width=new_width, height=new_height)
    c.save()
    
    return pdf_path
