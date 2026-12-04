
from pydoc import plain
from fastapi import FastAPI, HTTPException, status, Path, Depends
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import create_engine, Column, Integer, String, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from typing import Optional, List
from pydantic import BaseModel 
from passlib.context import CryptContext
import jwt
from datetime import datetime, timedelta
from dotenv import load_dotenv
import os

load_dotenv()
SECRET_KEY = os.environ.get("SECRET_KEY")
ALGORITHM = os.environ.get("ALGORITHM")
TOKEN_EXPIRES = 30
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

app = FastAPI(title="Integration with sql")

engine = create_engine("sqlite:///users.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine) 
Base = declarative_base()

# Base pydantic models 

class User(Base):
    __tablename__= "users"

    id = Column(Integer, primary_key= True, index= True)
    name = Column(String(100), nullable= False)
    email = Column(String(100), nullable= False, unique= True)
    role = Column(String(100), nullable= False)
    hashed_pwd = Column(String, nullable= False)
    is_active = Column(Boolean, default= True)

Base.metadata.create_all(engine)


class UserCreate(BaseModel):
    name: str
    email: str
    role: str
    password: str


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str
    is_active: bool

    class ConfigDict:
        from_attribiutes = True


class UserLogin(BaseModel):
    email: str
    password: str


class Token(BaseModel):
    access_token : str
    token_type: str


class TokenData(BaseModel):
    email: Optional[str] = None


# Security Functions
def verify_pwd(plain_pwd: str, hashed_pwd: str) -> bool:
    return pwd_context.verify(plain_pwd, hashed_pwd)


def get_pwd_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta]= None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(datetime.timezone.utc) + expires_delta
    else:
        expire = datetime.now(datetime.timezone.utc) + timedelta(minutes= 15)

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algotithm= ALGORITHM)
    return encoded_jwt
    


def verify_token(token: str) -> TokenData:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithm=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(status_code= status.HTTP_401_UNAUTHORIZED, detail= "Could not verify credentials", headers={"WWW-Authenticate": "Bearer"})
        return TokenData(email= email)
    except jwt.PyJWTError:
        raise HTTPException(status_code= status.HTTP_401_UNAUTHORIZED, detail= "Could not verify credentials", headers={"WWW-Authenticate": "Bearer"})




def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.get("/")
def  root():
    return {"message": "welcome"}


@app.get("/users/{user_id}", response_model= UserResponse)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code= status.HTTP_404_NOT_FOUND, detail= "User not found")


@app.post("/users/", response_model= UserResponse)
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == user.email).first():
        raise HTTPException(status_code= status.HTTP_404_NOT_FOUND, detail= "User already exists")
    new_user = User(**user.model_dump())
    db.add(new_user)
    db.commit()
    db.refresh()
    return new_user
    

@app.put("/user/{user_id}", response_model= UserResponse)
def update_user(user_id: int, user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code= status.HTTP_404_NOT_FOUND, detail= "User not found")
    for field, value in user.model_dump().items():
        setattr(db_user, field, value)
    db.commit()
    db.refresh(db_user)
    return db_user




@app.delete("/users/{user_id}", response_model= UserResponse)
def delete_user(user_id: int, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code= status.HTTP_404_NOT_FOUND, detail= "User not found")
    db.delete(db_user)
    db.commit()
    return {"message": "User deleted"}



@app.get("/users/", response_model= List[UserResponse])
def get_all_users(db: Session = Depends(get_db)):
    return db.query(User).all()



get_db()
# for simplicity
# users = {
#     1: {
#         "name" : "josh",
#         "website" : "www.hello.com",
#         "age" : 32,
#         "role" : "developer"
#     }
# }



# #update a user
# @app.put("/users/{user_id}")
# def update_user(user_id: int, user: UpdateUser):
#     if user_id not in users:
#         raise HTTPException(status_code= status.HTTP_404_NOT_FOUND, detail= "User not found")
    
#     current_user = users[user_id]

#     if user.name is not None:
#         current_user["name"] = user.name
#     if user.website is not None:
#         current_user["website"] = user.webiste
#     if user.age is not None:
#         current_user["age"] = user.age
#     if user.role is not None:
#         current_user["role"] = user.role

#     return current_user
    
# #delete a user
# @app.delete("/users/{user_id}")
# def delete_user(user_id: int):
#     if user_id not in users:
#         raise HTTPException(status_code= status.HTTP_404_NOT_FOUND, detail= "User not found")
#     deleted_user = users.pop(user_id)
#     return {"message" : "User has been deleted" , "deleted user" : deleted_user}


# #search for a user
# @app.get("/users/search/")
# def search_by_name(name: Optional[str] = None):
#     if not name:
#         return {"message": "Name parameter is required"}

#     for user in users.values():
#         if user["name"] == name:
#             return user
#     raise HTTPException(status_code= status.HTTP_404_NOT_FOUND, detail= "User not found")