from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from fastapi.responses import StreamingResponse, HTMLResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date, datetime, timedelta
import io
import csv
import jwt

import crud
import models
import schemas
from database import SessionLocal, engine
import user_database
from user_database import User as UserModel

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Financial Records Backend")

# Auth Configuration
SECRET_KEY = "supersecretkey_for_evaluation_extended_to_32_bytes_long"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_user_db():
    db = user_database.SessionLocal()
    try:
        yield db
    finally:
        db.close()

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

# JWT Dependencies
def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_user_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception
        
    user = crud.get_user_by_username(db, username=username)
    if user is None:
        raise credentials_exception
    return user

def require_admin(current_user: UserModel = Depends(get_current_user)):
    if current_user.role != "Admin":
        raise HTTPException(status_code=403, detail="Not enough permissions: Admin required")
    return current_user

def require_analyst(current_user: UserModel = Depends(get_current_user)):
    if current_user.role not in ["Admin", "Analyst"]:
        raise HTTPException(status_code=403, detail="Not enough permissions: Analyst required")
    return current_user

@app.on_event("startup")
def bootstrap_dummy_user():
    db = user_database.SessionLocal()
    user = crud.get_user_by_username(db, "rahul")
    if not user:
        crud.create_user(db, schemas.UserCreate(username="rahul", role="Admin", password="1234"))
    db.close()

@app.post("/token")
def login_for_access_token(request: schemas.TokenRequest, db: Session = Depends(get_user_db)):
    user = crud.get_user_by_username(db, username=request.username)
    if not user or user.hashed_password != request.password:
        raise HTTPException(status_code=400, detail="Incorrect username or password")
    
    # Increment login count
    crud.increment_login_count(db, user)
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "role": user.role}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/", response_class=HTMLResponse)
def read_root():
    return """
    <html>
        <head>
            <title>Financial Records API</title>
            <style>
                body { font-family: Arial, sans-serif; text-align: center; margin-top: 50px; }
                a { text-decoration: none; padding: 10px 20px; background-color: #007BFF; color: white; border-radius: 5px; }
            </style>
        </head>
        <body>
            <h1>Welcome to the Financial Records API</h1>
            <p>Your backend system is running beautifully!</p>
            <a href="/docs">Open API Dashboard (Swagger)</a>
        </body>
    </html>
    """

# Users endpoints
@app.post("/users/", response_model=schemas.User)
def create_user(user: schemas.UserCreate, db: Session = Depends(get_user_db)):
    if crud.get_user_by_username(db, username=user.username):
        raise HTTPException(status_code=400, detail="Username already registered")
    return crud.create_user(db=db, user=user)

@app.get("/users/me", response_model=schemas.User)
def get_my_user(current_user: UserModel = Depends(get_current_user)):
    return current_user

# CSV Export Endpoint
@app.get("/entries/export")
def export_entries_csv(
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(require_analyst)
):
    entries = crud.get_entries(db)
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Amount", "Type", "Category", "Date", "Notes"])
    for e in entries:
        writer.writerow([e.id, e.amount, e.type, e.category, e.date, e.notes or ""])
    
    output.seek(0)
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=financial_export.csv"})

# Entries endpoints
@app.post("/entries/", response_model=schemas.Entry)
def create_entry(
    entry: schemas.EntryCreate, 
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(require_admin)
):
    return crud.create_entry(db=db, entry=entry)

@app.get("/entries/", response_model=List[schemas.Entry])
def read_entries(
    skip: int = 0, 
    limit: int = 100, 
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    category: Optional[str] = None,
    type: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    filters_applied = any([start_date, end_date, category, type])
    if current_user.role == "Viewer" and filters_applied:
        raise HTTPException(status_code=403, detail="Viewers cannot apply filters")

    entries = crud.get_entries(
        db, skip=skip, limit=limit, 
        start_date=start_date, end_date=end_date, 
        category=category, type=type
    )
    return entries

@app.get("/entries/{entry_id}", response_model=schemas.Entry)
def read_entry(entry_id: int, db: Session = Depends(get_db), current_user: UserModel = Depends(get_current_user)):
    db_entry = crud.get_entry(db, entry_id=entry_id)
    if db_entry is None:
        raise HTTPException(status_code=404, detail="Entry not found")
    return db_entry

@app.put("/entries/{entry_id}", response_model=schemas.Entry)
def update_entry(
    entry_id: int, 
    entry: schemas.EntryUpdate, 
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(require_admin)
):
    db_entry = crud.get_entry(db, entry_id=entry_id)
    if db_entry is None:
        raise HTTPException(status_code=404, detail="Entry not found")
    
    update_data = entry.model_dump(exclude_unset=True)
    return crud.update_entry(db, db_entry=db_entry, entry=update_data)

@app.delete("/entries/{entry_id}")
def delete_entry(
    entry_id: int, 
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(require_admin)
):
    db_entry = crud.get_entry(db, entry_id=entry_id)
    if db_entry is None:
        raise HTTPException(status_code=404, detail="Entry not found")
    crud.delete_entry(db, entry_id)
    return {"detail": "Entry deleted"}

@app.get("/analytics/", response_model=schemas.AnalyticsSummary)
def get_analytics(
    limit_recent: int = 5, 
    db: Session = Depends(get_db),
    current_user: UserModel = Depends(get_current_user)
):
    return crud.get_analytics_summary(db, limit_recent=limit_recent)
