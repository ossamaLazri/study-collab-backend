# GitHub Deployment Guide - Study Collaboration Backend

## Project Overview
A Django REST API backend for a study collaboration platform with real-time chat, project management, and file sharing capabilities.

## Prerequisites
- Python 3.8+
- Git
- GitHub account

## Quick Setup Commands

### 1. Environment Setup
```bash
# Clone the repository
git clone https://github.com/yourusername/study-collab-backend.git
cd study-collab-backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Configuration
Create `.env` file in the backend directory:
```env
SECRET_KEY=your-secret-key-here
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# Database (SQLite for development, PostgreSQL for production)
DATABASE_URL=sqlite:///db.sqlite3

# Email Configuration
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password

# CORS Settings
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

# JWT Settings
ACCESS_TOKEN_LIFETIME_MINUTES=60
REFRESH_TOKEN_LIFETIME_DAYS=7
```

### 3. Database Setup
```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
```

### 4. Run Development Server
```bash
# HTTP Server
python manage.py runserver

# WebSocket Server (for chat functionality)
daphne -b 0.0.0.0 -p 8001 studycollab.asgi:application
```

## Production Deployment

### Environment Variables for Production
```env
SECRET_KEY=your-production-secret-key
DEBUG=False
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com

# PostgreSQL Database
DATABASE_URL=postgresql://username:password@localhost/dbname

# Redis (for WebSocket channels)
REDIS_URL=redis://localhost:6379/0

# Email Configuration
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-production-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password

# Static Files
STATIC_URL=/static/
STATIC_ROOT=/path/to/static/files/
```

### Deployment Commands
```bash
# Collect static files
python manage.py collectstatic --noinput

# Apply migrations
python manage.py migrate

# Run with Gunicorn
gunicorn studycollab.wsgi:application --bind 0.0.0.0:8000

# Run ASGI server for WebSockets
daphne -b 0.0.0.0 -p 8001 studycollab.asgi:application
```

## API Endpoints

### Authentication
- `POST /api/auth/register/` - User registration
- `POST /api/auth/login/` - User login
- `POST /api/auth/refresh/` - Token refresh
- `POST /api/auth/logout/` - User logout

### Projects
- `GET /api/projects/` - List projects
- `POST /api/projects/` - Create project
- `GET /api/projects/{id}/` - Project details
- `PUT /api/projects/{id}/` - Update project
- `DELETE /api/projects/{id}/` - Delete project

### Tasks
- `GET /api/projects/{project_id}/tasks/` - List tasks
- `POST /api/projects/{project_id}/tasks/` - Create task
- `PUT /api/tasks/{id}/` - Update task
- `DELETE /api/tasks/{id}/` - Delete task

### Chat
- WebSocket: `/ws/chat/{project_id}/` - Real-time chat

### Files
- `POST /api/projects/{project_id}/files/` - Upload file
- `GET /api/files/{id}/` - Download file

## Git Commands for Initial Push

### 1. Initialize Repository
```bash
# Navigate to backend directory
cd backend

# Initialize git repository
git init

# Add all files
git add .

# Initial commit
git commit -m "Initial commit: Django backend for study collaboration platform"
```

### 2. Connect to GitHub
```bash
# Add remote repository (replace with your GitHub URL)
git remote add origin https://github.com/yourusername/study-collab-backend.git

# Push to GitHub
git push -u origin main
```

### 3. Future Updates
```bash
# Add changes
git add .

# Commit changes
git commit -m "Add new feature: [description]"

# Push to GitHub
git push origin main
```

## Project Structure
```
backend/
├── accounts/              # User authentication & management
├── calendar_events/       # Calendar integration
├── chat/                  # Real-time messaging
├── files/                 # File upload & management
├── projects/              # Project management
├── tasks/                 # Task management
├── templates/             # Email templates
├── utils/                 # Utility functions
├── studycollab/          # Main Django settings
├── manage.py             # Django management script
├── requirements.txt      # Python dependencies
├── .gitignore           # Git ignore rules
├── .env.example         # Environment variables template
├── Procfile             # Deployment configuration
└── runtime.txt          # Python version specification
```

## Key Features
- JWT Authentication
- Real-time WebSocket chat
- Project & task management
- File upload & sharing
- Email notifications
- Calendar integration
- RESTful API design
- CORS enabled for frontend integration

## Security Notes
- Never commit `.env` files to Git
- Use strong secret keys in production
- Enable HTTPS in production
- Configure proper CORS settings
- Use environment variables for sensitive data

## Support
For issues and questions, please open an issue on the GitHub repository.