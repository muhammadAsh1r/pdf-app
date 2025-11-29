# PDF Converter App

A fullstack web application built with Next.js (frontend) and Django (backend) that allows users to convert documents to PDF format with JWT authentication.

## Features

- 🔐 JWT-based authentication and authorization
- 📄 Document to PDF conversion (DOCX, TXT, Images)
- 🎨 Modern and responsive UI
- 🔒 Secure API endpoints
- 📱 User-friendly interface

## Tech Stack

### Backend
- Django 4.2.7
- Django REST Framework
- JWT Authentication (djangorestframework-simplejwt)
- SQLite Database
- CORS support

### Frontend
- Next.js 14
- TypeScript
- Tailwind CSS
- Axios for API calls
- JWT token management

## Project Structure

```
pdf-app/
├── backend/           # Django backend
│   ├── api/          # API app
│   ├── pdfapp/       # Django project settings
│   ├── manage.py
│   └── requirements.txt
├── frontend/         # Next.js frontend
│   ├── pages/        # Next.js pages
│   ├── lib/          # API and auth utilities
│   ├── styles/       # Global styles
│   └── package.json
└── README.md
```

## Setup Instructions

### Backend Setup

1. Navigate to the backend directory:
```bash
cd backend
```

2. Create a virtual environment (recommended):
```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. **⚠️ IMPORTANT: Install LibreOffice for Pixel-Perfect Conversion:**
   
   **LibreOffice is REQUIRED for preserving exact formatting** (fonts, sizes, colors, spacing, tables, images).
   
   Without LibreOffice, the conversion will use fallback methods that **only preserve basic structure** (headings, bold, italic) and **lose most formatting details**.
   
   **Ubuntu/Debian:**
   ```bash
   sudo apt-get update
   sudo apt-get install libreoffice
   ```
   
   **macOS:**
   ```bash
   brew install --cask libreoffice
   ```
   
   **Windows:**
   Download and install from [LibreOffice website](https://www.libreoffice.org/download/)
   
   **Verify installation:**
   ```bash
   libreoffice --version
   ```
   
   After installing LibreOffice, restart your Django server. The conversion will automatically use LibreOffice for pixel-perfect results.

4. Run migrations:
```bash
python manage.py migrate
```

5. Create a superuser (optional):
```bash
python manage.py createsuperuser
```

6. Start the Django development server:
```bash
python manage.py runserver
```

The backend will be running at `http://localhost:8000`

### Frontend Setup

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Start the development server:
```bash
npm run dev
```

The frontend will be running at `http://localhost:3000`

## API Endpoints

### Authentication
- `POST /api/auth/register/` - User registration
- `POST /api/auth/login/` - User login (returns JWT tokens)
- `POST /api/auth/refresh/` - Refresh access token
- `GET /api/auth/me/` - Get current user profile (requires authentication)

### Conversion
- `POST /api/convert/` - Convert document to PDF (requires authentication)

## Usage

1. Start both backend and frontend servers
2. Navigate to `http://localhost:3000`
3. Register a new account or login
4. Upload a document (DOCX, TXT, or image file)
5. Click "Convert to PDF" to download the converted file

## Supported File Formats

- **Documents**: DOCX, TXT
- **Images**: JPG, JPEG, PNG, GIF, BMP

## Development Notes

- The backend uses SQLite as the database (default Django database)
- JWT tokens are stored in cookies on the frontend
- CORS is configured to allow requests from `localhost:3000`
- Media files are stored in the `backend/media/` directory (temporary files are cleaned up after conversion)

## Security Considerations

- Change the `SECRET_KEY` in `backend/pdfapp/settings.py` for production
- Set `DEBUG = False` in production
- Configure proper `ALLOWED_HOSTS` for production
- Use environment variables for sensitive configuration
- Consider using a more secure database in production

## License

This project is open source and available under the MIT License.

