# Campus Life Backend API

A FastAPI-based backend service for campus management system providing authentication, event management, and proshow attendance tracking.

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- PostgreSQL 12+
- Virtual Environment

### Setup
```bash
# Clone the repository
git clone https://github.com/Campus-Life-EEC/CL-Main-Backend.git
cd CL-Main-Backend

# Create virtual environment
python -m venv env
env\Scripts\activate  # Windows
# source env/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Set up environment variables
cp .env.example .env  # Create and configure your .env file

# Run database migrations
alembic upgrade head

# Start the server
uvicorn api.main:app --reload
```

## 📁 Project Structure

```
CL-Main-Backend/
├── api/                     # Main application package
│   ├── __init__.py
│   ├── main.py             # FastAPI app initialization
│   ├── database.py         # Database configuration
│   ├── models/             # SQLAlchemy database models
│   │   ├── user.py         # User model
│   │   ├── master.py       # Master authorization table
│   │   ├── events.py       # Events model
│   │   └── proshow.py      # Proshow QR attendance
│   ├── routers/            # API route handlers
│   │   ├── oauth.py        # Authentication endpoints
│   │   ├── events.py       # Event management
│   │   └── proshow.py      # Proshow attendance
│   ├── schemas/            # Pydantic models for validation
│     ├── user.py           # User schemas
│     ├── events.py         # Event schemas
│     └── proshow.py        # Proshow schemas
│  
├── alembic/                # Database migrations
│   ├── env.py             # Alembic configuration
│   └── versions/          # Migration files
├── requirements.txt        # Python dependencies
├── alembic.ini           # Alembic settings
└── README.md             # This file
```

## 🛠️ Core Technologies

- **FastAPI**: Modern, fast web framework for APIs
- **SQLAlchemy**: Async ORM for database operations
- **Alembic**: Database migration management
- **PostgreSQL**: Primary database with asyncpg driver
- **Pydantic**: Data validation and serialization
- **OAuth2 + JWT**: Authentication system with Google OAuth
- **QRCode**: QR code generation for attendance

## 📊 Database Models

### Users
- **Primary Key**: `reg_no` (Integer)
- **Fields**: name, email, year, department, section, profile_picture
- **Purpose**: Student/user information storage

### Master
- **Primary Key**: `reg_no` (Integer)
- **Purpose**: Authorization control - only users in this table can access the system

### Events
- **Primary Key**: `event_id` (Integer)
- **Fields**: name, description, rules, location, timing, poster
- **Purpose**: Campus event management

### ProshowAttendance
- **Primary Key**: `proshow_attendance_id` (Integer)
- **Foreign Key**: `reg_no` → Users
- **Fields**: qr_token, qr_image_base64, attended, attended_at
- **Purpose**: QR-based attendance tracking for proshow

## 🔐 Authentication Flow

### Google OAuth Integration
1. User clicks login → Redirects to Google OAuth
2. Google callback → Validates user email against Master table
3. JWT token generation → Returns access token to frontend
4. Protected routes → Validates JWT token on each request

### Key Endpoints
- `GET /auth/login` - Initiate Google OAuth flow
- `GET /auth/callback` - Handle OAuth callback
- `GET /auth/profile` - Get current user profile
- `POST /auth/logout` - Logout user (clear tokens)

## 📝 API Endpoints

### Authentication (`/auth`)
```
GET  /login                 # Start OAuth flow
GET  /callback             # OAuth callback
GET  /profile              # Get user profile
POST /logout               # Logout user
GET  /test                 # Test authentication
```

### Events (`/events`)
```
POST /                    # Create event
GET  /                    # List all events
GET  /{event_id}          # Get specific event
PUT  /{event_id}          # Update event
DELETE /{event_id}        # Delete event
```

### Proshow (`/proshow`)
```
GET /attend-proshow       # Register/get QR for proshow
GET /proshow-status       # Check registration status
```

## 🗄️ Database Operations

### Async Pattern
All database operations use async/await pattern:

```python
# Correct async usage
async def get_user(db: AsyncSession, user_id: int):
    result = await db.execute(select(User).where(User.reg_no == user_id))
    return result.scalar_one_or_none()

# Relationship queries
async def get_user_with_attendance(db: AsyncSession, user_id: int):
    result = await db.execute(
        select(User)
        .options(selectinload(User.proshow_attendance))
        .where(User.reg_no == user_id)
    )
    return result.scalar_one_or_none()
```

### Migration Management
```bash
# Create new migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1

# Check current version
alembic current
```

## 🔧 Configuration

### Environment Variables (.env)
```
DATABASE_URL=postgresql+asyncpg://user:password@localhost/dbname
SECRET_KEY=your-secret-key-here
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret
REDIRECT_URI=http://localhost:8000/auth/callback
```

### Database URLs
- **Async App**: `postgresql+asyncpg://` (for FastAPI operations)
- **Alembic**: `postgresql://` (for migrations - auto-converted)

## 🎯 Key Features

### QR Code Attendance System
- Secure token generation using `secrets.token_urlsafe(32)`
- QR code image stored as base64 in database
- One-time registration per user for proshow
- Fast lookup using database indexes

### Authentication Security
- JWT tokens with email-based identification
- Master table authorization (whitelist approach)
- Google OAuth integration with profile picture sync
- Token validation on all protected routes

### Performance Optimizations
- Database indexes on frequently queried columns
- Async operations throughout the stack
- Relationship eager loading where needed
- Efficient QR code generation and storage

## 🚦 Development Guidelines

### Adding New Endpoints
1. Create Pydantic schemas in `api/schemas/`
2. Add database models in `api/models/`
3. Create router in `api/routers/`
4. Include router in `api/main.py`
5. Create migration with `alembic revision --autogenerate`

### Code Style
- Use async/await for all database operations
- Follow FastAPI dependency injection patterns
- Include proper error handling with HTTPException
- Add type hints to all functions
- Use Pydantic models for request/response validation

### Testing Endpoints
Use the built-in FastAPI docs at `http://localhost:8000/docs` for API testing.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes following the guidelines above
4. Test your changes thoroughly
5. Create migration if database changes are involved
6. Commit your changes (`git commit -m 'Add amazing feature'`)
7. Push to the branch (`git push origin feature/amazing-feature`)
8. Open a Pull Request

### Before Submitting PR
- [ ] All tests pass
- [ ] Database migrations created if needed
- [ ] Code follows project style guidelines
- [ ] API documentation is updated
- [ ] No hardcoded values (use environment variables)

## 📋 Common Tasks

### Adding a New Model
```python
# 1. Create model in api/models/
class NewModel(Base):
    __tablename__ = "new_model"
    id = Column(Integer, primary_key=True)
    # ... other fields

# 2. Add import to alembic/env.py
from api.models.new_model import NewModel

# 3. Create migration
alembic revision --autogenerate -m "Add new_model table"

# 4. Apply migration
alembic upgrade head
```

### Adding Authentication to Endpoint
```python
from api.dependencies.auth import get_current_user

@router.get("/protected-endpoint")
async def protected_route(current_user: User = Depends(get_current_user)):
    return {"message": f"Hello {current_user.name}"}
```

## 🐛 Troubleshooting

### Common Issues
- **Migration conflicts**: Check `alembic history` and resolve manually
- **Auth failures**: Verify Google OAuth credentials in .env
- **Database connection**: Ensure PostgreSQL is running and credentials are correct
- **Import errors**: Check if all models are imported in `alembic/env.py`

### Useful Commands
```bash
# Check server logs
uvicorn api.main:app --reload --log-level debug

# Database shell access
psql -U username -d database_name

# Check migration status
alembic current
alembic history --verbose
```

## 📞 Support

For questions or issues:
- Create an issue on GitHub
- Contact the development team
- Check the FastAPI documentation: https://fastapi.tiangolo.com/

---

**Happy Coding! 🎉**
