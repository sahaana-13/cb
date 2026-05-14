from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from api.routers import oauth, admin, user, form, forms_admin
from api.database import engine, Base, get_db
from api.crud import user as user_crud
from api.logger import logger
import os
from contextlib import asynccontextmanager
import time
import traceback

# Import models to ensure they are registered with Base
from api.models.user import User
from api.models.form import UserProfile, Form, FormField, FormResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info("🚀 Starting Campus Life Backend API...")
    logger.info(f"Environment: {'Production' if not enable_docs else 'Development'}")
    yield
    # Shutdown
    logger.info("🛑 Shutting down Campus Life Backend API...")
    pass

# Check if docs should be enabled (default to False for production safety)
enable_docs = os.getenv("ENABLE_DOCS", "false").lower() == "true"

app = FastAPI(
    title="Campus Life Backend API",
    description="Backend API for Campus Life Management System",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if enable_docs else None,
    redoc_url="/redoc" if enable_docs else None,
    openapi_url="/openapi.json" if enable_docs else None
)
FRONTEND_URL = os.getenv("FRONTEND_URL")
CL_ADMIN_URL = os.getenv("CL_ADMIN_URL")

# Global exception handler for HTTPException - logs all 4xx and 5xx errors with details
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.warning(
        f"⚠️  HTTPException | {request.method} {request.url.path} | "
        f"Status: {exc.status_code} | Detail: {exc.detail}"
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )

# Global exception handler for validation errors (422)
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    logger.warning(
        f"⚠️  ValidationError | {request.method} {request.url.path} | "
        f"Errors: {errors}"
    )
    return JSONResponse(
        status_code=422,
        content={"detail": errors},
    )

# Global exception handler for unhandled exceptions (500)
@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(
        f"❌ UnhandledException | {request.method} {request.url.path} | "
        f"Error: {str(exc)} | Traceback:\n{traceback.format_exc()}"
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )

# Parse multiple URLs from FRONTEND_URL (comma-separated)

# Configure CORS with enhanced settings for better device compatibility
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL, CL_ADMIN_URL],  # Support multiple frontend URLs
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Accept",
        "Accept-Language", 
        "Content-Language",
        "Content-Type",
        "Authorization",
        "X-Requested-With",
        "Origin",
        "Cache-Control",
    ],
    expose_headers=[
        "Content-Length",
        "Content-Type", 
        "Content-Disposition",
        "Date",
    ],
    max_age=3600,  # Cache preflight requests for 1 hour (more reasonable)
)
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],       # allow multiple URLs
#     allow_credentials=False,
#     allow_methods=["*"],               # allow all HTTP methods
#     allow_headers=["*"],               # allow all headers
#     expose_headers=["Content-Length", "Content-Type", "Date"],
#     max_age=3600
# )

# Maintenance mode middleware
MAINTENANCE_MODE = os.getenv("MAINTENANCE_MODE", "False").lower() == "true"

@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    start_time = time.time()
    
    # Log incoming request
    logger.info(f"➡️  {request.method} {request.url.path} | Client: {request.client.host}")
    
    try:
        response = await call_next(request)
        process_time = time.time() - start_time
        
        # Log with warning level for client errors (4xx)
        if 400 <= response.status_code < 500:
            logger.warning(
                f"⚠️  {request.method} {request.url.path} | "
                f"Status: {response.status_code} | "
                f"Time: {process_time:.3f}s"
            )
        elif response.status_code >= 500:
            logger.error(
                f"❌ {request.method} {request.url.path} | "
                f"Status: {response.status_code} | "
                f"Time: {process_time:.3f}s"
            )
        else:
            logger.info(
                f"⬅️  {request.method} {request.url.path} | "
                f"Status: {response.status_code} | "
                f"Time: {process_time:.3f}s"
            )
        
        response.headers["X-Process-Time"] = str(process_time)
        return response
    except Exception as e:
        process_time = time.time() - start_time
        logger.error(
            f"❌ {request.method} {request.url.path} | "
            f"Error: {str(e)} | "
            f"Time: {process_time:.3f}s",
            exc_info=True
        )
        raise

@app.middleware("http")
async def maintenance_middleware(request: Request, call_next):
    # Allow CORS preflight requests to pass through during maintenance
    if MAINTENANCE_MODE and request.method != "OPTIONS":
        logger.warning(f"🚧 Maintenance mode: Blocked request to {request.url.path}")
        FRONTEND_URL = os.getenv("FRONTEND_URL")
        CL_ADMIN_URL = os.getenv("CL_ADMIN_URL")
        return JSONResponse(
            {"message": "Server under maintenance. Please check back soon."}, 
            status_code=503,
            headers={
                "Access-Control-Allow-Origin": f"{FRONTEND_URL}, {CL_ADMIN_URL}",
                "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
                "Access-Control-Allow-Headers": "Accept, Accept-Language, Content-Language, Content-Type, Authorization, X-Requested-With, Origin, Cache-Control",
                "Access-Control-Allow-Credentials": "true",
            }
        )
    return await call_next(request)

# Include routers
app.include_router(oauth.router)
app.include_router(admin.router)
app.include_router(user.router)
app.include_router(form.router)
app.include_router(forms_admin.router)

@app.get("/")
async def root():
    logger.info("📍 Root endpoint accessed")
    return {"message": "Campus Life Backend API is running!"}